# 001 — Eficiencia del mercado 1X2 (fase A3)

- Escrita: 2026-12-10 (antes de correr nada; el commit de esta ficha es la prueba)
- Fase: A3
- Estado: cerrada (auditada en la sesión 1; ver la bitácora del 2026-12-10)

## Hipótesis
H-a. **Sesgo favorito-longshot (FLB):** en el 1X2, las cuotas altas (longshots) pagan menos de lo
justo y los favoritos pagan relativamente mejor, en la cuota promedio de mercado y en Bet365; en
Pinnacle de cierre el sesgo es menor o no existe.
H-b. **El cierre es más preciso que el pre-cierre:** el log-loss del cierre de Pinnacle es menor que
el de las cuotas del viernes/martes.
H-c. **Método para quitar el margen:** Shin (o potencia) calibra mejor que el multiplicativo en
casas con más margen; en Pinnacle de cierre la diferencia es pequeña.
H-d. **Pre→cierre:** el movimiento entre pre y cierre va en la dirección correcta (las cuotas que
bajan corresponden a resultados más probables de lo que decía el pre).

## Qué espero
FLB visible en promedio de mercado: ROI de apostar a cuotas > 5 peor que a cuotas < 2 por varios
puntos. Cierre de Pinnacle con log-loss ~0,5–1 % menor que el pre.

## Datos y período
Top 5 ligas, **2012/13–2023/24** (Pinnacle de cierre existe desde 2012/13; cierres de otras casas
y AH de cierre desde 2019/20). **No uso 2024/25 ni 2025/26** (prueba final; se reportan una sola vez
con el modelo congelado como confirmación).

## Métricas y comparación
- FLB: frecuencia observada vs. probabilidad implícita por rango de cuota; ROI de apuesta plana por
  rango (pre y cierre; Pinnacle, promedio, Bet365); regresión logística del resultado sobre
  logit(p implícita): pendiente > 1 ⇔ FLB.
- Pre vs. cierre: diferencia de log-loss con IC por bootstrap de jornadas.
- Métodos: log-loss y ECE por método y casa.
- Movimiento: correlación entre cambio de probabilidad pre→cierre y resultado.

## Criterio de éxito
Es un estudio descriptivo: cada hipótesis se acepta si su IC 95 % excluye el cero en la dirección
indicada; si no, se reporta "no detectado".

## Decisión según el resultado
- Método de margen por defecto: el de menor log-loss en Pinnacle de cierre (desempate: Shin, como
  dice el plan).
- Si hay FLB en casas blandas y no en Pinnacle → los rangos de cuota entran como variable de H3 y
  los nichos de la fase de edge se definen por rango de cuota (declarados en la ficha 002).
- Si el pre es tan preciso como el cierre → CLV será difícil; lo anoto.

---

## Resultado
(2026-12-10, `reports/a3_mercado.md`; auditado después por `auditor-leakage`, ver la bitácora)
- H-a, tal como la ficha la declaró (probabilidad **multiplicativa**): **detectado**. Pendiente
  Pinnacle cierre 1,050 [1,021; 1,081]; promedio pre 1,087 [1,055; 1,119]; Bet365 pre 1,069
  [1,037; 1,101]. ROI plano en promedio pre: −0,7 % en cuotas < 1,5 vs. −12 % en 5–10 y −19 % en ≥ 10.
- **Corrección tras la auditoría (hallazgo H4):** la magnitud depende del método. Con **Shin** (el
  método por defecto) Pinnacle cierre queda en 1,025 [0,995; 1,054] → **no significativo**;
  Bet365 pre 1,018 [0,988; 1,048] → no significativo; solo el promedio pre conserva FLB, 1,037
  [1,006; 1,068]. Lectura correcta: el FLB del 1X2 es en buena parte el margen cargado sobre los
  longshots, y Shin lo corrige casi entero en Pinnacle. IC con 500 réplicas de bootstrap.
- H-b **detectado**: log-loss pre − cierre (Pinnacle) = +0,00266 [+0,00167; +0,00367].
- H-c: potencia ≈ Shin < multiplicativo en todas las casas; en Pinnacle de cierre 0,96279 (potencia)
  vs. 0,96281 (Shin) vs. 0,96293 (multiplicativo).
- H-d **detectado** (débil): correlación entre movimiento pre→cierre y residuo del pre ≈ 0,055.

## Decisión
Shin queda por defecto (empate práctico con potencia). El rango de cuota entra como variable de H3.
El cierre incorpora información que el pre no tiene: el CLV es alcanzable solo si mi modelo anticipa
esa información (bajas, H2 + noticias).

## Revisión estadística
Pendiente (`revisor-estadistico`).
