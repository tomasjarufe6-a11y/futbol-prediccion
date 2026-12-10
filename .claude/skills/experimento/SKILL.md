---
name: experimento
description: Crea una ficha de experimento en docs/experimentos/ ANTES de correr cualquier experimento (hipótesis, métrica, criterio de éxito). Úsala siempre que se vaya a probar una variable, modelo o estrategia nueva, y otra vez al terminar para completar resultado y decisión.
argument-hint: [nombre]
---
1. Busca el mayor `NNN` en `docs/experimentos/` y crea `docs/experimentos/NNN+1-$ARGUMENTS.md`
   a partir de `docs/experimentos/_plantilla.md`.
2. Antes de ejecutar nada, completa: hipótesis, qué espero, datos y período (nunca la prueba
   final), métrica principal, comparación (contra qué baseline), criterio de éxito numérico
   y qué decisión tomo en cada caso. Fecha y hora de escritura.
3. Haz commit de la ficha antes de correr el experimento (el commit es la prueba de que se
   escribió antes).
4. Al terminar: completa Resultado (con IC), Decisión y enlaza los artefactos. No cambies
   la hipótesis ni el criterio después de ver los números; si cambian, es otro experimento.
5. Pide revisión al subagente `revisor-estadistico`.
