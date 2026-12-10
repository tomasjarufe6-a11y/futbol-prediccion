---
name: auditar
description: Auditoría independiente de fuga de datos de un resultado antes de aceptarlo. Úsala siempre que aparezca una métrica nueva o un resultado bueno.
argument-hint: [resultado o módulo]
context: fork
agent: auditor-leakage
---
Audita $ARGUMENTS. Lista de verificación:
1. `disponible_desde` de cada feature ≤ instante de decisión; corre `uv run pytest tests/test_no_leakage.py`.
2. Particiones temporales: entrenamiento < validación < prueba; nada de split aleatorio.
3. Instante de decisión en fútbol: cuotas pre-cierre (viernes/martes en la tarde); cuotas de
   cierre fuera del modelo T−24 h.
4. Ratings y estados actualizados solo con partidos anteriores (cuidado con partidos el mismo día).
5. Calibración, stacking e hiperparámetros ajustados solo en validación.
6. ¿Se miró la prueba final (2024/25, 2025/26) para elegir algo? Revisa `docs/BITACORA.md`.
7. Cuota usada para apostar: real (una casa o el promedio), no `max`.
Devuelve hallazgos con archivo:línea y una prueba concreta para confirmar cada uno.
