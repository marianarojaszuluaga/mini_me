"""
POST /auth/register, POST /auth/login, POST /auth/google, GET /auth/me —
multi-usuario (2026-09-09). See app/services/auth_service.py for the
password/JWT/Google logic and app/schemas/user.py for the models.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import Settings, get_settings
from app.core.storage import Storage, get_storage
from app.schemas.user import (
    GoogleLoginRequest,
    InvitationTokenRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    User,
    UserPublic,
)
from app.core.errors import ApiError
from app.services import auth_service, invitations
from app.services.auth_service import AuthError, get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_response(user: User, settings: Settings) -> TokenResponse:
    token = auth_service.create_access_token(user, settings)
    return TokenResponse(access_token=token, user=UserPublic.from_user(user))


def _accept_if_invited(user: User, token: str | None, storage: Storage) -> User:
    if not token:
        return user
    invitations.accept(token, user.id, user.email)
    return User(**auth_service.get_user_by_id(storage, user.id))


@router.post("/register", response_model=TokenResponse)
async def register(
    body: RegisterRequest,
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    invitation = auth_service.registration_check(storage, body.email, body.invitation_token, settings)
    try:
        user = auth_service.create_user(
            storage, email=body.email, password=body.password, name=body.name
        )
    except AuthError as exc:
        if invitation is not None:
            # Quien tiene el enlace ya tiene cuenta con ese email: que entre y acepte.
            raise ApiError(409, "invitation_use_login", "You already have an account: sign in to accept") from exc
        raise HTTPException(exc.status_code, exc.detail) from exc
    if invitation is not None:
        invitations.accept(body.invitation_token, user.id, user.email)
        user = User(**auth_service.get_user_by_id(storage, user.id))
    return _token_response(user, settings)


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    try:
        user = auth_service.authenticate_with_password(storage, body.email, body.password)
    except AuthError as exc:
        raise HTTPException(exc.status_code, exc.detail) from exc
    return _token_response(_accept_if_invited(user, body.invitation_token, storage), settings)


@router.post("/google", response_model=TokenResponse)
async def google_login(
    body: GoogleLoginRequest,
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    try:
        claims = auth_service.verify_google_id_token(body.id_token, settings)
        is_new = auth_service.get_user_by_email(storage, claims.get("email") or "") is None
        user = auth_service.login_or_create_google_user(storage, claims, body.invitation_token, settings)
    except AuthError as exc:
        raise HTTPException(exc.status_code, exc.detail) from exc
    if not is_new:
        user = _accept_if_invited(user, body.invitation_token, storage)
    return _token_response(user, settings)


@router.get("/me", response_model=UserPublic)
async def me(current_user: User = Depends(get_current_user)) -> UserPublic:
    return UserPublic.from_user(current_user)


@router.post("/invitation")
async def lookup_invitation(body: InvitationTokenRequest) -> dict:
    """Pública: lo que la pantalla de bienvenida muestra a quien abre el enlace.
    El token va en el cuerpo (no en la URL de la API) para que no quede en logs."""
    item = invitations.require_open(body.token)
    project_name = None
    if item.get("projectId"):
        project = next((p for p in get_storage().read_projects() if p.get("id") == item["projectId"]), None)
        project_name = project.get("name") if project else None
    return {"email": item["email"], "role": item["role"], "projectName": project_name, "expiresAt": item["expiresAt"]}


@router.post("/invitation/accept")
async def accept_invitation(body: InvitationTokenRequest, current_user: User = Depends(get_current_user)) -> dict:
    """Para quien ya tenía cuenta: inicia sesión y acepta con el mismo enlace."""
    return invitations.accept(body.token, current_user.id, current_user.email)
