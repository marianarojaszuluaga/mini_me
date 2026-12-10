# Velocidad semanal: evidencia (2026-12-07)

Capturas de la sección "Velocidad semanal" del Dashboard con datos de prueba
(4 semanas, la última sin reportado). Sin scroll horizontal en ningún ancho.

| Archivo | Qué muestra |
| :--- | :--- |
| `velocidad-light-1440.png`, `-1024.png`, `-768.png`, `-375.png` | Tema claro, acento verde, en los cuatro anchos. A 375 px la tabla se desplaza dentro de su caja (enfocable con teclado) y el formulario pasa a una columna. |
| `velocidad-dark-1280.png` | Tema oscuro con el error junto al campo ("Planeado" = -2). |

Pruebas: `tests/test_velocity.py` (9) y el bloque "velocidad" de `dashboard/scripts/smoke.mjs`
(error junto al campo, botón de 44 px, viewer sin formulario, 375 px, contraste claro/naranja y oscuro/verde).
