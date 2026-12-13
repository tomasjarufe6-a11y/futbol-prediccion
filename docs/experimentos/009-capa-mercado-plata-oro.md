# 009 — Capa de mercado (H3 + H5): mezcla con el mercado, apuesta de papel, Plata y Oro

- Escrita: 2026-12-13 (hora de Chile), antes del código. La primera versión del diseño fue
  rechazada por `revisor-estadistico`: la mezcla no identificaba w. Esta versión incorpora sus
  cambios. El commit y el push son la prueba.
- Fase: A6 (capa de edge)
- Estado: cerrada (prueba final mirada una vez: sin Plata ni Oro). **Enmendada el 2026-12-13 (condición 2c) después de ver la validación
  descriptiva y antes de la prueba final; ver `744d97b`.**

## Contexto
La ficha 001 no encontró en validación ningún nicho con CLV positivo después de Holm. Mi modelo puro
queda ≈ 1,8 % por debajo del cierre en log-loss. **Lo esperado es que no haya edge.** Esta ficha
fija, antes de la prueba final, cómo se miden la mezcla con el mercado y la apuesta de papel, para
que el veredicto de Plata y de Oro salga de la misma mirada que Bronce (fase B de la ficha 008).

## Instantes y fuentes
- **Modelo puro:** el que declara la ficha 008. Decide a las 12:00 UTC del día de la decisión.
- **Mercado pre:** cuotas "pre" de Football-Data, disponibles desde `decision_mkt_utc` (18:00 UTC
  del mismo día, hallazgo H2 de la auditoría de A2). Esta capa decide ahí, y solo para los partidos
  con `pre_odds_usable` que además tienen promedio pre.
  - En 2017/18–2018/19 no hay `kickoff_utc`, así que todo partido cuenta como "usable", y el promedio
    viene de BetBrain.
- **Probabilidad de mercado pre:** promedio de mercado pre con Shin (`p_avg_pre_shin_*`). Es una vara
  **más baja** que Pinnacle pre, pero es la única que existe en todas las temporadas (Pinnacle pre
  falta en 2025/26). Pinnacle pre en 2024/25 se informa como descriptivo.
- **Cuota tomada:** el promedio pre crudo de cada resultado, reconstruido como
  `1 / (p_mult · (1 + margen))` desde `p_avg_pre_multiplicative_*` y `margin_avg_pre`. **No** uso
  `Max`, que va solo como cota superior.
- **Cierre justo de referencia:** `p_ref_close_*`, con la jerarquía de A.7. En validación es siempre
  Pinnacle; en 2025/26, Betfair Exchange (94 %) o el promedio.
  - **Betfair va con la cuota cruda, sin ajuste por comisión.** Lo correcto para un cierre de
    referencia es la probabilidad justa: no apuesto en el exchange. Así lo hace el código desde la
    sesión 1. Corrijo A.7 (regla 6), que decía "ajustado por comisión".
- **Cambio de régimen:** el margen medio del promedio pre sube a ≈ 6,4 % en 2025/26 (4,4–4,8 % antes).
  Eso implica menos apuestas y peor CLV en esa temporada. Lo informo en el desglose.

## H3: mezcla con el mercado (Plata)
- **Dos modelos de log-odds**, con softmax sobre k ∈ {H, D, A} y b_H = 0:
  - **M0 (mercado recalibrado):** `log p ∝ a·log p_mkt_pre + b_k`
  - **M1 (mezcla):** `log p ∝ a·log p_mkt_pre + w·log p_puro + b_k`
- M1 − M0 aísla el aporte de mi modelo: sin w, M1 solo podría ganarle al mercado recalibrándolo
  (la 001 dejó sesgo favorito-longshot en el promedio con Shin). w > 0 significa que mi modelo agrega
  información.
- **Ajuste:**
  - máxima verosimilitud, walk-forward por temporada, igual que en la ficha 008;
  - para predecir la temporada s, ajusto con 2017/18 a s − 1, usando las predicciones fuera de
    muestra del puro, **sea cual sea el declarado**;
  - en la prueba final, ajusto con 2017/18–2023/24 para 2024/25, y sumo 2024/25 para 2025/26;
  - probabilidades recortadas a [1e-12, 1];
  - L-BFGS sin regularización, con arranque en a = 1, w = 0, b = 0; w sin restricción de signo; si
    no converge, es un error;
  - la fase A de la ficha 008 genera las predicciones de M0 y de M1.
- **Informe en validación (descriptivo):**
  - a, w y b por temporada;
  - Δ log-loss de M1 − mercado pre y de M1 − M0, con IC de bloques de fecha.
- **Plata** (A.9), en la prueba final. Cumple si se dan las dos condiciones:
  1. **Muestra de Bronce** (≈ 3.504): log-loss del puro / log-loss del cierre de referencia − 1
     < 0,01, como estimación puntual agrupada. Informo además el IC con `ratio_ci` (bloques de fecha)
     y el desglose por temporada, porque el cierre es Pinnacle en 2024/25 y Betfair en 2025/26.
  2. **Muestra usable** (`pre_odds_usable`, promedio pre presente y predicción finita del puro;
     esto último lo exige el código y se declara aquí), en dos partes:
     - 2a: IC 95 % de Δ log-loss (M1 − mercado pre) entero bajo cero;
     - 2b: IC 95 % de Δ log-loss (M1 − M0) entero bajo cero, que es la lectura operativa de
       "w > 0 significativo".

     Bloques de fecha, B = 2.000, semilla 0, con los parámetros congelados de M0 y M1.
  3. **2c (agregada el 2026-12-13, después de ver la validación descriptiva y antes de la prueba
     final; hace el criterio más estricto):** el w de M1 ajustado para cada temporada de la prueba
     (2024/25 y 2025/26) es > 0.
     - Motivo: en validación w salió negativo en todas las temporadas (−0,10 a −0,18). Así, la 2b
       podría cumplirse con w < 0, es decir, con mi modelo usado como señal **inversa**. Eso no es
       "w > 0 significativo" de A.9.
     - Con w < 0, una mejora de M1 sobre M0 se informa como hallazgo descriptivo ("el mercado
       corrige mis desvíos"), no como Plata.

## H5: regla de apuesta de papel (Oro)
- **Probabilidad para decidir:** p de M1.
- **Apuesta de papel** en el resultado k si se cumplen las tres condiciones:
  - `p_M1_k · cuota_k − 1 > τ`, con τ = 0,03 fijado ahora;
  - `cuota_k ≤ 6`;
  - el partido está en la muestra usable.
- Como máximo una apuesta por partido: la de mayor valor esperado. Si empatan, la de menor cuota.
- **Tamaño, solo para el ROI:** stake plano de 1 unidad. Además, ¼ Kelly sobre un banco inicial de
  100:
  - stake = banco × ¼ × (p·c − 1)/(c − 1);
  - el banco se actualiza al cierre de cada bloque de decisión, en orden cronológico;
  - todas las apuestas de un bloque usan el banco del inicio del bloque.
- **CLV** = cuota_tomada × p_ref_close_k − 1, sin ponderar por stake.
  - Promedio = suma de CLV / N, con N el número de apuestas observado.
  - IC por bootstrap de bloques de fecha sobre las apuestas, como razón de sumas, con B = 2.000 y
    semilla 0.
- **Nicho de Oro, declarado ahora:** "1X2 de las cinco grandes ligas, cuota promedio pre,
  regla H5". Es uno solo, así que no hay multiplicidad.
- **Oro** (A.9), en la prueba final: N ≥ 500 **y** CLV promedio > 0 con IC 95 % entero sobre cero.
- **Prueba contra el azar:**
  - 2.000 estrategias, cada una con N apuestas;
  - cada estrategia sortea, sin reemplazo, N partidos de la muestra usable que tengan al menos un
    resultado con cuota ≤ 6; en cada uno elige al azar uno de esos resultados;
  - semilla 0;
  - informo en qué percentil quedan mi CLV y mi ROI plano.
- **Acompañan el informe:**
  - ROI plano y con ¼ Kelly, drawdown máximo y N;
  - ROI con `Max` como cota superior;
  - desglose 2024/25 / 2025/26.
- **Queda fuera:** la regla pesimista con el percentil 20 de la probabilidad. El modelo puro no
  entrega una distribución posterior; requiere una ficha futura.

## Validación (descriptiva, para entender; no elige nada)
- τ, la cota de cuota y el método de mercado quedan fijos arriba. En validación solo **informo**
  N, CLV, ROI y la prueba contra el azar con esa regla.
- La regla se aplica tal cual en la prueba final aunque en validación dé pocas apuestas o un CLV con
  IC bajo cero. **No se ajusta τ mirando validación.**

## Qué espero
- En validación, w ≈ 0,05–0,20 con a ≈ 0,9–1,0.
- Plata: la condición 1 falla (el puro queda ≈ 1,5–2 % peor que el cierre). La 2b es dudosa.
- CLV de la regla entre −1 % y 0 %. **No hay Oro.**

## Redacción escrita de antemano (prueba final)
- **Plata:** "El modelo puro queda a X % del log-loss del cierre de referencia [IC]. La mezcla con el
  mercado pre [mejora / no mejora] al mercado pre (Δ [IC]) y [agrega / no agrega] información sobre
  el mercado recalibrado (Δ M1 − M0 [IC]); w = [w de 2024/25] y [w de 2025/26]. [Plata / No
  alcanza Plata: falla la condición …]."
- **Oro:**
  - N ≥ 500: "Con la regla H5 hubo N apuestas de papel; CLV promedio = X % [IC]. [Oro / No alcanza
    Oro]. Contra 2.000 estrategias al azar queda en el percentil P."
  - 0 < N < 500: "Hubo N apuestas, menos de 500: no se reclama Oro. El CLV de X % [IC] es solo
    descriptivo."
  - N = 0: "La regla no hizo ninguna apuesta."
- **Criterio de "no hay edge"** (A.9): si no hay Oro, lo publico tal cual. No busco nichos después
  de ver la prueba final.

---

## Resultado
**Validación** (2026-12-13, `make mercado` → `reports/mercado_validacion.json`; descriptivo). Puro
= S-log; muestra usable n = 8.800.
- **Log-loss:** mercado pre (promedio, Shin) 0,97310 · M0 0,97298 · M1 0,97271.
  - M1 − mercado pre: −0,00039 [−0,00097; +0,00017].
  - M1 − M0: −0,00027 [−0,00064; +0,00009].
- **w de M1 por temporada: −0,10 a −0,18, con a ≈ 1,12–1,22.** Contra lo esperado
  (w ≈ +0,05 a +0,20): **la expectativa falló**. No reescribo "Qué espero". Donde mi modelo se aparta
  del mercado, el mercado se mueve todavía más en la dirección opuesta.
- **H5:** N = 24 apuestas en 8.800 partidos, con CLV −13,6 % [−16,3; −10,2] y percentil 0 contra el
  azar. Casi todas son partidos de fin de temporada donde el mercado pre se aleja mucho del puro; el
  cierre retrocede en 22 de 24. El revisor reconstruyó las 24 y descartó errores de datos o de
  alineación.
- **Nota interpretativa antes de mirar** (no cambia la regla):
  - con w < 0, la regla H5 apuesta **en contra** de mi modelo puro, así que un CLV positivo en la
    prueba no sería evidencia de edge del puro;
  - al ritmo de validación (24 en 8.800) se esperan ≈ 10 apuestas en la prueba: **N ≥ 500 es
    inalcanzable y Oro queda decidido por diseño**. Lo declaro ahora.
- **Ensayo general (2022/23–2023/24):**
  - Plata falla las condiciones 1 (brecha de 1,86 % [1,30; 2,43] con el cierre) y 2c (w < 0), aunque
    M1 − M0 excluye el cero. Sin la 2c, la 2b se habría cumplido con la señal inversa;
  - Oro: 9 apuestas.

**Prueba final** (la misma mirada de la ficha 008, 2026-12-13; `reports/prueba_final/informe.md`):
- **Plata: no cumple.** Fallan las condiciones 1, 2b y 2c.
  - **Condición 1:** brecha del puro con el cierre de 1,53 % [0,96; 2,07] (2024/25: 1,81 %;
    2025/26: 1,25 %), sobre el umbral de 1 %.
  - **2a, cumple:** M1 − mercado pre = −0,00146 [−0,00265; −0,00021].
  - **2b, no cumple:** M1 − M0 = −0,00050 [−0,00125; +0,00027].
  - **2c, no cumple:** w = −0,185 (2024/25) y −0,201 (2025/26).
  - **Frase:** "El modelo puro queda a 1,53 % del log-loss del cierre de referencia [0,96; 2,07] %.
    La mezcla con el mercado pre mejora al mercado pre (Δ = −0,00146 [−0,00265; −0,00021]) y no
    agrega información sobre el mercado recalibrado (Δ M1 − M0 = −0,00050 [−0,00125; +0,00027]);
    w = −0,185 (2024/25) y −0,201 (2025/26). No alcanza Plata: falla la condición 1, 2b, 2c."
- **Oro: no se reclama.** Hubo 20 apuestas, menos de 500, como se anticipó por diseño.
  - CLV −7,39 % [−11,03; −4,01] (descriptivo), percentil 11 contra el azar.
  - ROI plano +51 % en 20 apuestas: es ruido, y el CLV negativo dice que no es un edge.
- **Pinnacle pre en 2024/25** (descriptivo): log-loss 0,96247, frente a 0,96286 del promedio pre.

## Decisión
- **Plata y Oro no se alcanzan.** En la prueba final no hay evidencia de edge en el nicho
  declarado. El criterio de "no hay edge" de A.9 se evalúa en vivo, tras una temporada.
- La mezcla con el mercado le gana al promedio pre, pero lo hace recalibrándolo (M0 ya lo hace):
  no se detecta que mi modelo agregue información sobre el mercado (la 2b incluye el cero; w < 0 de
  forma consistente).
- **Siguiente:** no se buscan nichos sobre esta muestra. Las segundas divisiones (ficha 011) son una
  muestra nueva.

## Revisión estadística
Revisión del diseño (2026-12-13): **rechaza** la primera versión, porque la mezcla no identificaba
w. Incorporé:
- M0 y M1, con Plata 2b = M1 − M0;
- las muestras de cada condición de Plata, con IC y desglose de la condición 1;
- el cierre de Betfair con cuota cruda (corrijo A.7);
- la mezcla ajustada desde 2017/18 sea cual sea el declarado;
- cómo se trata 2017/18–2018/19;
- el cambio de margen en 2025/26;
- las redacciones de N < 500 y N = 0;
- el azar, Kelly, desempate y bootstrap del CLV fijados.

Relectura: **acepta con reservas**. Precisé el optimizador y el arranque de M0 y M1.

Enmienda posterior a la validación: la condición 2c (w > 0), agregada en `744d97b`.

Revisión final antes de la mirada (2026-12-13): **acepta con reservas**.
- La 2c es legítima: solo puede convertir "Plata" en "no Plata", está fechada y motivada, y coincide
  con la intención original.
- H5 sin error de código ni de datos.
- Reservas atendidas arriba: Resultado de validación escrito, expectativa fallida declarada y Oro
  inalcanzable por diseño.
