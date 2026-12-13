# 002 — H4: coherencia entre mercados (1X2 desde hándicap asiático + over/under)

- Escrita: 2026-12-10 (antes de correr nada)
- Fase: A3
- Estado: cerrada (auditada en la sesión 1; ver la bitácora del 2026-12-10)

## Hipótesis
El hándicap asiático (AH) y el over/under (O/U) de Pinnacle son más eficientes que el 1X2.
Si despejo los goles esperados (λ_local, λ_visita) que hacen calzar la línea AH y el O/U 2,5
(Poisson independiente con corrección de Dixon-Coles ρ fija), la grilla de marcadores entrega
un 1X2 "limpio" que:
H4-a. tiene log-loss igual o menor que el 1X2 de Pinnacle sin margen (mismo instante);
H4-b. cuando la cuota 1X2 de una casa (promedio de mercado o Bet365, momento pre) supera el valor
justo del AH en más de un umbral, apostar ahí da **CLV > 0** contra el cierre de Pinnacle.

## Qué espero
H4-a: diferencia de log-loss pequeña (|Δ| < 0,002). H4-b: CLV positivo solo con umbrales altos y
pocas apuestas; probablemente concentrado en el empate o en longshots.

## Datos y período
Top 5, **2019/20–2023/24** (líneas AH de cierre y O/U de Pinnacle de cierre existen desde 2019/20;
pre también). Sin prueba final.

## Métricas y comparación
- H4-a: log-loss del 1X2 derivado vs. 1X2 Pinnacle Shin, en pre y en cierre; IC por bootstrap de
  jornadas.
- H4-b: **nichos declarados de antemano** (no se agregan otros después de ver los datos):
  casa ∈ {avg, b365} (momento pre) × resultado ∈ {H, D, A} × umbral de valor ∈ {2 %, 5 %}.
  Total 12 nichos. Métrica: CLV medio contra el cierre de Pinnacle sin margen (Shin), con IC 95 %
  por bootstrap de jornadas; ROI plano como acompañamiento; comparación contra 2.000 estrategias
  aleatorias con el mismo número de apuestas.
- Corrección por comparaciones múltiples: Holm sobre los 12 nichos.

## Criterio de éxito
H4-b se considera prometedor si algún nicho tiene CLV con IC que excluye el cero **tras Holm** y
≥ 200 apuestas. Eso NO es el oro de A.9 (necesita ≥ 500 apuestas en vivo o en prueba final): solo
habilita el nicho para la evaluación hacia adelante.

## Decisión según el resultado
- Si H4-a se cumple → el 1X2 derivado del AH pasa a ser feature y ancla del meta-modelo H3.
- Si H4-b pasa → el nicho se declara para el registro en vivo y para la prueba final (una vez).
- Si no pasa → se publica como resultado negativo y H4 queda solo como feature.

---

## Resultado
(2026-12-10, `reports/a3_mercado.md`; ρ = −0,10 elegido en 2012/13–2018/19)
- H4-a: pre: Δ log-loss (AH − 1X2 Pinnacle) = +0,00003 [−0,00062; +0,00068] → **empate**.
  Cierre: +0,00060 [+0,00004; +0,00116] → el derivado es **levemente peor**.
- H4-b: **ningún nicho pasa**. Los nichos de empate tienen CLV negativo significativo (promedio,
  2 %: −6,4 %; Bet365, 2 %: −2,2 %), señal de que la grilla Poisson-DC sobreestima el empate frente
  al mercado. Bet365 local 2 %: CLV +2,8 % [−1,3 %; +7,3 %], n = 38, p de Holm = 1,0.
  (Corrección tras la auditoría, hallazgo H3: Holm ahora usa m = 12 nichos declarados; antes
  usaba 7. Bet365 empate 5 % pasa de p_holm 0,031 a 0,069. La conclusión no cambia.)
  Bet365 visita 2 %: ROI +52 % [+0,8 %; +106 %] pero CLV +0,15 % [−2,5 %; +2,8 %] → ruido.

## Decisión
H4 como regla de apuesta: **descartada** (resultado negativo, se publica). El 1X2 derivado del AH
queda solo como feature candidata para H3, sin ventaja demostrada.

## Revisión estadística
Pendiente (`revisor-estadistico`).
