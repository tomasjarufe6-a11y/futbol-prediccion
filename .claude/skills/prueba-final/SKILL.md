---
name: prueba-final
description: Compuerta para evaluar un modelo en el conjunto de prueba final. Solo se usa cuando yo lo pido de forma explícita.
disable-model-invocation: true
argument-hint: [modelo]
---
Antes de evaluar $ARGUMENTS en la prueba final, comprueba y muéstrame:
1. Que existe una ficha en docs/experimentos/ con hipótesis y criterio de éxito escritos antes.
2. Que `/auditar` aprobó este modelo y no hay hallazgos abiertos.
3. Cuántas veces se ha mirado ya la prueba final (docs/BITACORA.md).
Si falta algo, detente y dime qué falta. Si está todo, pide mi confirmación,
ejecuta la evaluación una sola vez, y registra fecha, modelo, versión y
resultado en la bitácora. No ajustes nada del modelo después de ver el resultado.
