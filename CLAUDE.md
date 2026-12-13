# CLAUDE.md

1. Lee `PLAN.md` completo: es la fuente de verdad (este repo es el Proyecto A, fútbol).
2. Lee `docs/BITACORA.md` para saber en qué fase voy y continúa desde ahí.
3. Reglas (sección 1 del plan): cero leakage (`disponible_desde` + `tests/test_no_leakage.py`),
   validación walk-forward, prueba final (2024/25 y 2025/26) mirada una sola vez el 2026-12-13: no se vuelve a mirar,
   baselines primero, una ficha en `docs/experimentos/` antes de cada experimento, significancia
   por bootstrap, datos crudos fuera del repo.
4. Código en inglés; documentación, bitácora e interfaz en español y en primera persona.
5. Todo paso es un comando del `Makefile` (`make help`). Dependencias con `uv`.
6. Si algo del plan resulta falso al verificarlo, corrige el plan y anótalo en la bitácora.
7. Ningún número llega a la web, la bitácora o LinkedIn sin pasar por `auditor-leakage`.
8. En Windows: `uv`, `git` y `make` están instalados; si la shell no los ve, refresca el PATH.
9. Pie de páginas: "Hecho por Tomás Jarufe · tjarufe@usm.cl".
10. Al cerrar la sesión: `/bitacora`.
