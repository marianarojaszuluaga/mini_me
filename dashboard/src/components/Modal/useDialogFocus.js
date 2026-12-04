import { useEffect, useRef } from "react";

/**
 * Comportamiento de teclado común a Modal y DrillDown:
 * - al abrir, el foco pasa al diálogo (lectores de pantalla y teclado entran en él);
 * - Escape cierra aunque el foco no esté dentro;
 * - al cerrar, el foco vuelve al elemento que abrió el diálogo.
 */
export default function useDialogFocus(open, onClose) {
  const dialogRef = useRef(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!open) return undefined;
    const previouslyFocused = document.activeElement;
    // Si un campo ya tomó el foco con autoFocus (p. ej. la confirmación destructiva), se respeta.
    if (dialogRef.current && !dialogRef.current.contains(document.activeElement)) dialogRef.current.focus();
    const onKey = (event) => {
      if (event.key === "Escape") onCloseRef.current?.();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      if (previouslyFocused && typeof previouslyFocused.focus === "function") previouslyFocused.focus();
    };
  }, [open]);

  return dialogRef;
}
