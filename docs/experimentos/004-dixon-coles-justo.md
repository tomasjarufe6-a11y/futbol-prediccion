# 004 — Baseline justo: Dixon-Coles ajustado y con encogimiento

- Escrita: 2026-12-10 17:21 (hora de Chile), antes de escribir el código. El commit de esta ficha,
  subido al remoto antes del código, es la prueba.
- Fase: A4 (cierre de la ficha 003)
- Estado: cerrada

## Contexto
La ficha 003 dejó dos dudas:
- H1 ajusta 7 hiperparámetros sobre la métrica, mientras que el Dixon-Coles de referencia tiene ξ,
  ventana y `min_matches` fijados a priori;
- el 93 % de la ganancia de H1 está en los partidos con un recién ascendido, a los que Dixon-Coles
  estima sin encogimiento.

Si la ventaja de H1 se debe solo a eso, H1 no aporta nada frente a un baseline bien hecho.

## Hipótesis
H1-tiros (ficha 003, predicciones ya guardadas, sin tocar) le sigue ganando a un Dixon-Coles con el
mismo trato: hiperparámetros ajustados en 2014/15–2018/19 y encogimiento hacia un prior.

## Diseño del baseline (fijado antes de escribir el código)
- **DC-justo:** Dixon-Coles propio (Poisson con corrección τ de Dixon-Coles, ρ estimado, ventaja de
  local por liga), con pesos de decaimiento `exp(−ξ·días)` y ventana de 3 temporadas, reajustado en
  cada (liga, fecha de decisión) con los partidos de fecha anterior al día de la decisión, igual que
  el baseline actual.
- **Encogimiento:** penalización `λ · Σ_i [(a_i − a*_i)² + (d_i − d*_i)²]` sobre ataque y defensa.
  El prior es `(a*, d*) = (o, o)` para los equipos que no jugaron en esa liga la temporada anterior
  a la de la decisión (recién ascendidos) y `(0, 0)` para el resto. Cada equipo de la temporada
  tiene sus propios parámetros, aunque no tenga partidos en la ventana (queda en su prior). Se
  elimina el pseudo-equipo.
- **Hiperparámetros** `ξ`, `λ`, `o`: grilla declarada ahora, ξ ∈ {0,0009; 0,0018; 0,0036} ×
  λ ∈ {0,5; 2; 8} × o ∈ {0; −0,15; −0,30} (27 combinaciones). Se elige la de menor log-loss 1X2 un
  paso adelante en **2014/15–2018/19**, y se congela. Si la elegida queda en un borde de la grilla
  lo reporto, pero no amplío la grilla: ampliarla sería otro experimento.
- La lista de equipos de cada temporada se toma del fixture, igual que en H1.

## Qué espero
DC-justo mejora a Dixon-Coles (≈ −0,002) sobre todo en los ascendidos, y H1-tiros le gana a DC-justo
por menos que antes: Δ ≈ −0,0015.

## Datos y período
Top 5. Ajuste de la grilla: 2014/15–2018/19. **Validación: 2019/20–2023/24**, misma muestra que la
ficha 003 (n = 8.954). Nunca la prueba final.

## Métrica principal y comparación
- **Principal (una sola prueba, sin Holm):** Δ log-loss por partido = H1-tiros − DC-justo, con
  IC 95 % y p unilateral por bootstrap de bloques de fecha de decisión (2.000 réplicas,
  p = (k + 1)/(B + 1)).
- **Robustez declarada:** el mismo Δ con bloques liga × temporada y la t sobre los 5 Δ por temporada.
- **Secundarias:**
  - Δ RPS;
  - DC-justo − Dixon-Coles;
  - Δ separado con y sin recién ascendido (misma definición que `make h1-explore`).

## Criterio de éxito
H1 sostiene su ventaja si Δ log-loss (H1-tiros − DC-justo) < 0 con p unilateral < 0,05 en el
análisis principal **y** Δ RPS ≤ 0.

## Decisión según el resultado
- **Si se cumple:** la frase pública de la ficha 003 se mantiene, citando a DC-justo como
  referencia. DC-justo reemplaza a Dixon-Coles como baseline estadístico en las comparaciones
  futuras (A5, A6).
- **Si no se cumple:** la frase pública cambia a "H1 empata con un Dixon-Coles bien ajustado; la
  ventaja venía del tratamiento de los ascendidos". DC-justo pasa a ser el baseline y H1 queda solo
  como feature candidata. La ficha 003 no se reescribe; se le agrega una nota que apunta aquí.
- **En ambos casos:** DC-justo es la nueva vara del nivel Bronce de A.9.

---

## Resultado
(2026-12-10. `make dc-justo` → `make dc-justo-eval` → `reports/dc_justo_validacion.md`. Auditado
por `auditor-leakage`: regeneró el informe byte a byte, reprodujo la grilla y las predicciones y no
encontró fuga.)

**Grilla** (2014/15–2018/19): la elegida es ξ = 0,0018, λ = 2, o = −0,15, con log-loss de ajuste
0,97685. Es interior en las tres dimensiones.

**Análisis principal (pre-registrado)**, validación 2019/20–2023/24, n = 8.954, 299 bloques:

| Comparación | Δ [IC 95 %] | p unilateral |
|---|---|---|
| **log-loss H1-tiros − DC-justo** | **−0,00245 [−0,00392; −0,00083]** | **0,002** |
| RPS H1-tiros − DC-justo | −0,00084 [−0,00128; −0,00037] | 0,001 |
| Robustez: bloques liga × temporada (25) | −0,00245 [−0,00407; −0,00082] | 0,002 |
| Robustez: t sobre 5 temporadas | t = −2,20 | 0,046 |

Log-loss: H1-tiros 0,9882 · DC-justo 0,9906 · CatBoost + pi 0,9906 · Dixon-Coles 0,9918 · cierre 0,9706.

**Secundarias** (sin corrección; dos de ellas, "con ascendido" de DC-justo − DC y DC-justo −
CatBoost, no estaban declaradas en la ficha):
- DC-justo − Dixon-Coles: −0,00118 [−0,00213; −0,00028] (con ascendido, −0,0046). Parte de esta
  mejora puede venir del optimizador: según el auditor, en 20 fechas la verosimilitud propia es
  igual o mejor que la de `penaltyblog`.
- H1-tiros − DC-justo con ascendido: −0,0082 [−0,0119; −0,0044].
- H1-tiros − DC-justo sin ascendido: −0,0004 [−0,0020; +0,0013].
- DC-justo − CatBoost + pi: −0,00003, empate.

El 88 % de la ganancia de H1 sigue en los partidos con ascendido. La robustez por temporada pasa por
poco: en 2020/21 el Δ es +0,0015.

**Hallazgo de la auditoría que cambia la lectura** (post hoc, exploratorio, gastó miradas a
validación): DC-justo conserva dos desventajas frente a H1 que la grilla no cubría. Su ventana es
fija de 3 años, mientras que H1 usa toda la historia desde 2005, y tiene un solo λ para ascendidos y
establecidos, mientras que H1 da a los equipos nuevos una varianza propia. El auditor eligió
variantes solo por su log-loss de ajuste en 2014/15–2018/19 y después las miró en validación:

| Baseline | Ajuste | Validación | H1-tiros − baseline [IC 95 %] | p |
|---|---|---|---|---|
| DC-justo (pre-registrado) | 0,97685 | 0,99061 | −0,00245 [−0,00392; −0,00083] | 0,002 |
| ventana 8 años | 0,97595 | 0,98950 | −0,00135 [−0,00284; +0,00019] | 0,044 |
| λ ascendidos = 8 | 0,97608 | 0,98908 | −0,00092 [−0,00240; +0,00063] | 0,12 |
| ventana 8 años + λ ascendidos = 8 | 0,97543 | 0,98838 | −0,00023 [−0,00172; +0,00134] | 0,39 |

Con las dos mejoras, **un Dixon-Coles bien ajustado empata con H1-tiros**. Además H1-goles −
DC-justo = +0,00085 [−0,0014; +0,0031]: el motor de H1 sin tiros no le gana ni a DC-justo.

**Correcciones de código tras la auditoría:**
- `fit_dc` lanza un error si L-BFGS no converge; en esta corrida nunca falló, pero el riesgo existía
  con otros arranques;
- `predict` acepta la lista de equipos de la temporada desde fuera;
- test de fuga con fechas que tienen partido el mismo día de la decisión y control de poder con un
  mutante.

Constantes no declaradas en la ficha: cotas de ρ ±0,3, arranque y tolerancias de L-BFGS-B,
`MAXG` = 11.

## Decisión
- El criterio pre-registrado **se cumple formalmente**: Δ < 0 con p = 0,002 y Δ RPS < 0.
- Pero el resultado **no permite decir "H1 le gana a un Dixon-Coles bien ajustado"**, porque una
  variante de Dixon-Coles elegida solo con datos de ajuste empata. La frase pública de la ficha 003
  cambia a: *"En validación, un modelo bayesiano que acumula goles y tiros al arco le gana a mi
  Dixon-Coles de referencia, pero la ventaja está casi toda en los recién ascendidos y desaparece
  frente a un Dixon-Coles con ventana larga y encogimiento propio para ascendidos. Lo que sí aporta
  de forma consistente es la señal de tiros (≈ −0,0015 a −0,0019 de log-loss dentro del mismo
  modelo)."*
- **DC-justo no pasa a ser la vara de Bronce.** Abro la ficha 005: un Dixon-Coles con la ventana y
  el λ de ascendidos dentro de la grilla, elegido en 2014/15–2018/19. Como el auditor ya miró esas
  variantes en validación, su comparación con H1 **no es ciega**: sirve para fijar un baseline más
  fuerte y conservador, no como confirmación. La confirmación de cualquier ventaja de H1 solo puede
  venir de la prueba final (una vez, en A6) o del vivo.
- **Siguiente paso de modelado:** llevar la señal de tiros también a Dixon-Coles (por ejemplo, goles
  y tiros como observaciones ponderadas). Va con su propia ficha, después de la 005.

## Revisión estadística
