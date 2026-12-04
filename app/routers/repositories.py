"""
Repository connections + Auth Profiles — SPEC_JARVIS.md §6.1/§6.2,
ARCHITECTURE_JARVIS.md §1.

# TODO: calibrar en implementacion — the parallel "repositories" phase left
# only services/repositories/base.py + __init__.py (the adapter Protocol and
# registry) on disk, no router. This is the integration agent's fill-in: CRUD
# for repositories nested under a project, plus the Auth Profile endpoints
# that auth_profiles.py's service already implemented but nothing exposed.
"""

from __future__ import annotations

import time
from typing import Any

import httpx
from fastapi import APIRouter, Body, Depends, HTTPException

from app.core.security import authenticate_api_key_or_user
from app.core.storage import get_storage
from app.cron.sync_scheduler import sync_one_repository
from app.schemas.auth_profile import AuthProfileCreateRequest
from app.schemas.project import Repository
from app.schemas.user import User
from app.services import auth_profiles
from app.services.auth_service import get_current_user_optional
from app.services.repositories import get_adapter
from app.services.access import project_guard, require_admin_user

router = APIRouter(dependencies=[Depends(authenticate_api_key_or_user)])


def _new_repo_id(provider: str, repo: str) -> str:
    return f"{provider}_{repo}_{int(time.time() * 1000)}"


def _find_project(projects: list[dict[str, Any]], project_id: str) -> dict[str, Any]:
    project = next((p for p in projects if p.get("id") == project_id), None)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


# -- Auth Profiles ------------------------------------------------------------


@router.get("/auth-profiles")
async def list_auth_profiles(
    current_user: User | None = Depends(get_current_user_optional),
) -> list[dict[str, Any]]:
    # to_public_dict() strips access_token/refresh_token — real OAuth tokens
    # (app/routers/oauth.py) must never leave the server (SPEC_JARVIS.md §11).
    # Multi-usuario (2026-09-09): a logged-in user only sees their own
    # profiles; a pre-migration profile with no user_id stays hidden from
    # per-user views (same convention as Project.owner_user_id filtering).
    profiles = auth_profiles.list_auth_profiles()
    if current_user is not None:
        profiles = [p for p in profiles if p.user_id == current_user.id]
    return [p.to_public_dict() for p in profiles]


@router.post("/auth-profiles", status_code=201, dependencies=[Depends(require_admin_user())])
async def create_auth_profile(
    body: AuthProfileCreateRequest,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    profile = auth_profiles.create_auth_profile(body)
    if current_user is not None:
        storage = get_storage()
        records = storage.read_auth_profiles()
        for record in records:
            if record.get("id") == profile.id:
                record["user_id"] = current_user.id
        storage.write_auth_profiles(records)
        profile.user_id = current_user.id
    return profile.to_public_dict()


@router.delete("/auth-profiles/{profile_id}", dependencies=[Depends(require_admin_user())])
async def delete_auth_profile(profile_id: str) -> dict[str, Any]:
    deleted = auth_profiles.delete_auth_profile(profile_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Auth profile not found")
    return {"deleted": True, "id": profile_id}


@router.get("/auth-profiles/{profile_id}/repos")
async def list_auth_profile_repos(profile_id: str) -> list[dict[str, Any]]:
    """Real repos of the connected account (Tarea 2 Gap 2, 2026-08-21) — lets
    ConnectRepoForm show a real picker instead of two free-text fields."""
    profile = auth_profiles.get_auth_profile(profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Auth profile not found")
    adapter = get_adapter(profile.provider)
    try:
        repos = await adapter.list_repos(profile)
    except httpx.HTTPStatusError as error:
        raise HTTPException(
            status_code=502,
            detail=f"No se pudo listar los repos de este Auth Profile — el proveedor respondió {error.response.status_code}. Verificá que el token siga siendo válido.",
        ) from error
    return [repo.model_dump(mode="json") for repo in repos]


# -- Repositories (nested under a project) -----------------------------------


@router.get("/projects/{project_id}/repositories", dependencies=[Depends(project_guard("view"))])
async def list_repositories(project_id: str) -> list[dict[str, Any]]:
    storage = get_storage()
    project = _find_project(storage.read_projects(), project_id)
    return project.get("repositories", [])


@router.post("/projects/{project_id}/repositories", status_code=201, dependencies=[Depends(project_guard("edit"))])
async def connect_repository(
    project_id: str,
    body: dict[str, Any] = Body(...),
) -> dict[str, Any]:
    """Connects a repo to a project. Validates access via the appropriate
    adapter before persisting, using the Auth Profile named by
    `auth_profile_id` (its provider must match `provider`)."""
    provider = body.get("provider")
    owner = body.get("owner")
    repo_name = body.get("repo")
    auth_profile_id = body.get("auth_profile_id")
    environment = body.get("environment")
    default_branch = body.get("defaultBranch", "main")
    # Real multi-branch list (2026-08-14) — falls back to [defaultBranch] so
    # a caller that only sends the old single-branch field still works.
    branches = body.get("branches") or [default_branch]

    if not provider or not owner or not repo_name:
        raise HTTPException(status_code=400, detail="provider, owner and repo are required")
    if not environment:
        raise HTTPException(status_code=400, detail="environment is required")

    storage = get_storage()
    projects = storage.read_projects()
    project = _find_project(projects, project_id)

    for existing in project.get("repositories", []):
        if (
            existing.get("provider") == provider
            and existing.get("owner") == owner
            and existing.get("repo") == repo_name
            and existing.get("environment") == environment
        ):
            raise HTTPException(
                status_code=409,
                detail="Repository already connected to this project with this environment",
            )

    auth_profile = auth_profiles.get_auth_profile(auth_profile_id) if auth_profile_id else None
    if auth_profile_id and auth_profile is None:
        raise HTTPException(status_code=404, detail="Auth profile not found")
    if auth_profile is not None and auth_profile.provider != provider:
        raise HTTPException(
            status_code=400, detail="Auth profile provider does not match repository provider"
        )

    try:
        adapter = get_adapter(provider)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    if auth_profile is not None:
        has_access = await adapter.validate_access(auth_profile, owner, repo_name)
        if not has_access:
            raise HTTPException(status_code=403, detail="Could not validate access to repository")

    new_repo = Repository(
        id=_new_repo_id(provider, repo_name),
        provider=provider,
        owner=owner,
        repo=repo_name,
        defaultBranch=default_branch,
        branches=branches,
        environment=environment,
        accessTokenRef=auth_profile.token_ref if auth_profile else None,
    )

    project.setdefault("repositories", []).append(new_repo.model_dump())
    storage.write_projects(projects)

    # HU-001-JarvisMode §2.1: "Confirmar → ... arranca el digest histórico de
    # 7 días." Real, synchronous (no background-job infra yet) — the response
    # already reflects syncStatus="synced"/"error" instead of leaving it at
    # the fabricated "Sincronizando…" the old placeholder UI showed forever.
    # A failure here must not undo the connection: the repo stays connected,
    # just marked syncStatus="error" so "Reintentar" (below) can retry it.
    try:
        updated = await sync_one_repository(project_id, new_repo.id)
        return updated
    except Exception:  # noqa: BLE001 - connection itself already succeeded
        return new_repo.model_dump()


@router.post("/projects/{project_id}/repositories/{repo_id}/sync", dependencies=[Depends(project_guard("edit"))])
async def retry_repository_sync(project_id: str, repo_id: str) -> dict[str, Any]:
    """BUG-009 'Reintentar': re-runs the same digest sync for one repo
    on-demand — same function the connect-time trigger and the 3h cron use,
    so the retry behaves identically to any other sync, not a special path."""
    try:
        return await sync_one_repository(project_id, repo_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.delete("/projects/{project_id}/repositories/{repo_id}", dependencies=[Depends(project_guard("edit"))])
async def disconnect_repository(project_id: str, repo_id: str) -> dict[str, Any]:
    storage = get_storage()
    projects = storage.read_projects()
    project = _find_project(projects, project_id)

    repos = project.get("repositories", [])
    remaining = [r for r in repos if r.get("id") != repo_id]
    if len(remaining) == len(repos):
        raise HTTPException(status_code=404, detail="Repository not connected to this project")

    project["repositories"] = remaining
    storage.write_projects(projects)
    return {"deleted": True, "id": repo_id}


@router.post("/projects/{project_id}/repositories/{repo_id}/branches", dependencies=[Depends(project_guard("edit"))])
async def add_branch(
    project_id: str,
    repo_id: str,
    body: dict[str, Any] = Body(...),
) -> dict[str, Any]:
    """Adds a branch to an already-connected repo's monitored list (2026-08-14,
    Mariana: "poder agregar... varias ramas del Repo") — idempotent, a branch
    already in the list is a no-op rather than a duplicate/error."""
    branch = body.get("branch")
    if not branch:
        raise HTTPException(status_code=400, detail="branch is required")

    storage = get_storage()
    projects = storage.read_projects()
    project = _find_project(projects, project_id)

    repo = next((r for r in project.get("repositories", []) if r.get("id") == repo_id), None)
    if repo is None:
        raise HTTPException(status_code=404, detail="Repository not connected to this project")

    branches = repo.setdefault("branches", [repo.get("defaultBranch", "main")])
    if branch not in branches:
        branches.append(branch)
        storage.write_projects(projects)

    return repo
