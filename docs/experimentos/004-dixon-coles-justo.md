# 004 — Baseline justo: Dixon-Coles ajustado y con encogimiento

- Escrita: 2026-12-10 17:21 (hora de Chile), antes de escribir el código. El commit de esta ficha,
  subido al remoto antes del código, es la prueba.
- Fase: A4 (cierre de la ficha 003)
- Estado: abierta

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

## Decisión

## Revisión estadística
