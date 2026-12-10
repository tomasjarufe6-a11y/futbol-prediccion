---
name: evaluar
description: Corre el protocolo estándar de evaluación (A.7 del plan) sobre un modelo y entrega siempre la misma tabla de métricas con IC.
argument-hint: [modelo]
---
1. Ejecuta `uv run python -m futbol.evaluation.run --models $ARGUMENTS` (período de
   validación 2019/20–2023/24 por defecto; nunca la prueba final sin `/prueba-final`).
2. Entrega la tabla estándar: log-loss, Brier, RPS, ECE, skill vs. mercado
   (`1 − LL_modelo/LL_mercado`) con IC 95 % por bootstrap de jornadas, contra Elo,
   Dixon-Coles, CatBoost+pi y el cierre de referencia (jerarquía A.7).
3. Desglose por liga, temporada y rango de probabilidad; curva de calibración.
4. Si el modelo supera al cierre en ligas top: detente y corre `/auditar`.
