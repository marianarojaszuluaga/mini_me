# Nomenclatura de cards de Basecamp: evidencia (2026-12-10)

Capturas del smoke (`dashboard/scripts/smoke.mjs`, bloque "nomenclatura"). Basecamp no está
disponible en CI: sus dos lecturas (Card Tables y auditoría) se simulan en el navegador; las
reglas de rango se guardan en el backend real.

| Archivo | Qué muestra |
| :--- | :--- |
| `nomenclature-owner-1280.png` | Dueño: revisión con números repetidos y un título sin formato, títulos sugeridos y la regla de rangos guardada. |
| `nomenclature-viewer-375.png` | Viewer a 375 px: puede revisar, no ve botones para editar rangos, sin scroll horizontal. |

Pruebas: `tests/test_basecamp_nomenclature.py` (23) y 9 chequeos del smoke.
