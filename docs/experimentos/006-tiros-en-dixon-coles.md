# 006 — Tiros en Dixon-Coles (DC-tiros)

- Escrita: 2026-12-12 (hora de Chile), antes del código. El diseño pasó por `revisor-estadistico`
  antes del commit (acepta con reservas; sus cambios están incorporados). El commit y el push de esta
  ficha son la prueba.
- Fase: A4 (extensión) → candidato a "modelo puro" para A6/A7
- Estado: abierta

## Contexto y advertencia
En la ficha 003, dentro de H1, la señal de tiros aportó −0,0014 a −0,0019 de log-loss con
hiperparámetros iguales (análisis 4, **exploratorio**, en esta misma validación). En la 005,
H1-tiros − DC-005 = −0,0002 [−0,0017; +0,0014]: lo propio de H1, salvo los tiros, ya lo cubre un
Dixon-Coles con historia larga y encogimiento fuerte de ascendidos. Esta ficha pregunta si los tiros
le agregan algo a **DC-005**, que es el baseline congelado.

**No es ciega en validación.** La hipótesis salió de un análisis exploratorio sobre 2019/20–2023/24,
y DC-005 se eligió mirando diagnósticos de esa misma muestra. Un resultado a favor aquí es evidencia
débil; la confirmación queda para la prueba final.

## Hipótesis
Si a la verosimilitud de DC-005 le sumo una cuasi-verosimilitud de Poisson de los tiros (ponderados
como goles esperados) sobre las mismas log-tasas, las fuerzas de ataque y defensa se estiman con
menos ruido y el log-loss 1X2 baja frente a DC-005.

## Qué espero
- En ajuste (2014/15–2018/19): gana algún `w_x` > 0, con mejora de 0,0005 a 0,0015 frente a
  `w_x` = 0. Es menor que lo esperado en validación porque en ajuste no hay temporadas sin público
  ni el mismo peso de ascendidos, que es donde los tiros ayudaron en la 003; y porque el rango de
  validación viene de una muestra ya mirada (sesgo a favor).
- En validación: Δ log-loss DC-tiros − DC-005 entre −0,0014 y −0,0019 (lo exploratorio de la 003).
  Con un IC de ±0,0015, **"no se distingue" es un desenlace probable**.

## Diseño (anidado en DC-005; extiende `src/futbol/models/dc_fair.py` sin cambiar lo existente)
- **Log-tasas** (iguales a DC-005): `η_h = μ + hfa + a_h − d_v`, `η_v = μ + a_v − d_h`.
- **Objetivo** de cada ajuste (liga, fecha de decisión), a minimizar:

  −Σ_t w_t·[ℓ_DC(g_h, g_v; η_h, η_v, ρ)]
  − w_x·Σ_{t ∈ T_x} w_t·[x_h·(η_h + o_h) − e^{η_h + o_h} + x_v·(η_v + o_v) − e^{η_v + o_v}]
  + Σ λ_i·(θ_i − prior_i)²

  - `ℓ_DC`, `w_t = exp(−ξ·días)`, prior, λ y λ de ascendidos: **idénticos a DC-005**
    (`reports/dc005_params.json`: ξ 0,0018, ventana toda, λ 0,5, m 16, o −0,15).
  - `x = c₁·tiros_al_arco + c₂·tiros_fuera`, con tiros fuera = max(hs − hst, 0), igual que en
    `h1.prepare`. La señal es la de la ficha 003 **congelada**: `dc006-grid` llama una sola vez a
    `h1.shot_coefficients` (2005/06–2018/19). Control: deben redondear a c₁ = 0,275 y c₂ = 0,0037;
    si no, me detengo. El valor exacto va al JSON de parámetros; `dc006-predict` y los tests lo
    leen de ahí y **nunca lo recalculan** (si no, el mutante de tiros movería c₁ y c₂). Que c₁ y c₂
    usen 2005/06–2018/19 es una mirada adelante de 2 parámetros dentro del ajuste, común a todo
    `w_x` > 0 y despreciable frente a 0,0003; no toca validación.
  - `o_h`, `o_v`: desplazamientos de la señal de local y de visita, **dos escalares libres por
    ajuste** (cada ajuste es de una liga). Así la razón local/visita de los tiros no arrastra a
    `hfa`, que queda determinado por los goles; los tiros solo informan a, d. Arranque en 0 (x ya
    está en escala de goles). Decidido antes de correr; un `o_x` compartido sería otra ficha.
  - λ, m y ξ **no se reescalan**: son óptimos para `w_x` = 0 y, al agregar información, el
    encogimiento efectivo baja. Es conservador contra la hipótesis.
  - `T_x`: partidos de la ventana con tiros **disponibles** (ver regla 1) y sin faltantes en
    `hs`, `hst`, `as_`, `ast`. Los partidos sin tiros aportan solo el término de goles.
  - Con `w_x = 0` el término desaparece y `o_h`, `o_v` no entran al optimizador: debe reproducir
    DC-005. Si `T_x` está vacío en un ajuste, `o_h` = `o_v` = 0 y no entran.
- **Predicción:** plug-in, igual que DC-005: λ = exp(η) sin `o_h`, `o_v`, grilla de Dixon-Coles con el ρ
  estimado. Los tiros solo afectan a la estimación de a, d, μ, hfa y ρ.
- **Constantes** (iguales a la 005): cotas de ρ ±0,3; L-BFGS-B con tolerancias por defecto de
  scipy; arranque en el prior + (log 1,35; 0,25; −0,05) y `o_h` = `o_v` = 0, sin arranque en caliente;
  `MAXG` = 11.
- **No convergencia:** la regla de la 005 (un reintento desde el último ajuste convergido de la
  liga, incluidos sus `o_h`, `o_v`; en la grilla, la combinación sale y lo reporto, y si es `w_x` = 0 me detengo; con DC-tiros
  congelado, respaldo con el último ajuste convergido y conteo en el informe).

## Regla 1: `disponible_desde` de los tiros (fijado antes de correr)
- Los goles siguen como en DC-005: entra todo partido con día < día de la decisión.
- Los tiros de un partido del día D están disponibles desde **D + 3 días, 00:00 UTC**. Entran al
  ajuste de una decisión si D + 3 ≤ día de la decisión. Con las decisiones de viernes y martes a las
  12:00 UTC: el viernes usa tiros hasta el martes; el martes, hasta el sábado.
- Motivo: Football-Data actualiza ~2 veces por semana y no hay otra fuente de tiros en el repo. Es
  **razonable, no demostrado como conservador**: los casos justos (sábado → martes 12:00 y martes
  en la noche → viernes 12:00) dejan ≈ 2,6 días. En la 003, retrasar los tiros hasta 7 días cambió
  Δ en +0,0001.
- **Sensibilidad pre-declarada, solo en ajuste y descriptiva:** log-loss de la elegida con rezago de
  7 días. También reporto la cobertura de `T_x` por liga y temporada.
- **(verificar) en vivo:** el ingestor semanal registra cuándo aparece cada partido con tiros. Si el
  rezago real supera 3 días, en vivo uso el observado y lo reporto; el backtest no se rehace.
- **Test de fuga** (solo temporadas ≤ 2018/19, con `w_x` > 0 y c₁, c₂ fijos del JSON o de prueba):
  - mutante: altero (valores distintos y NaN) los tiros de todos los partidos con D + 3 > día de la
    decisión y compruebo que las predicciones de esa fecha no cambian (bit a bit). Exige que exista
    al menos un partido jugado con día en [decisión − 2, decisión − 1]; si no hay, el test falla;
  - frontera: alterar un partido con D + 3 = día de la decisión **cambia** la predicción; uno con
    D + 2 = día de la decisión **no**;
  - se corre en una decisión de martes y en una de viernes;
  - en `tests/`, junto a los de `test_no_leakage_strict.py`.

## Selección (solo 2014/15–2018/19, mismos 9.130 partidos que DC-005)
- **Se ajusta solo `w_x`**, en la grilla {0; 0,125; 0,25; 0,5; 1; 2}. Los cinco hiperparámetros de
  DC-005 quedan fijos.
- **Control antes de ver el resto:** `w_x` = 0 debe dar 0,975229 ± 1e-5 en el agregado **y** una
  diferencia absoluta máxima ≤ 1e-9 por partido frente a `preds_dc005.parquet` en 2014/15–2018/19.
  Si no, hay un error y me detengo.
- Gana la de menor log-loss 1X2 de ajuste, agrupado sobre las cinco ligas. **Desempate:** entre las
  que queden a menos de 1e-5 del mínimo gana el `w_x` menor (si entra `w_x` = 0, gana `w_x` = 0).
- **Bordes, una sola ronda:** si gana `w_x` = 2, agrego 4 y repito la selección sobre la unión. Si
  gana 0,125 no amplío hacia abajo (ya está 0). No hay segunda ronda; si queda en borde, lo reporto.
- **Compuerta en ajuste:** si gana `w_x` = 0, o si la mejora de la elegida frente a `w_x` = 0 es
  menor que **0,0003**, **no se cruza a validación** y la ficha cierra como negativa ("en ajuste,
  los tiros no le agregan a DC-005 una mejora de al menos 0,0003").
- **Congelado:** `make dc006-grid` carga solo temporadas ≤ 2018/19 y escribe
  `reports/dc006_params.json` (w_x, c₁, c₂, rezago, parámetros de DC-005 copiados, log-loss de
  ajuste, mejora frente a `w_x` = 0) y `reports/dc006_grid.csv`. Commit y push de ambos, con su
  SHA-256 en esta ficha, **antes** de predecir validación.

## Potencia (antes de cruzar, con datos de ajuste)
- Con la elegida y `w_x` = 0 en 2014/15–2018/19: error estándar bootstrap del Δ pareado con **ambos
  esquemas** (bloques de fecha y liga × temporada; B = 10.000, semilla 0), escalado a n = 8.954.
  Uso el mayor; MDE 80 % = 2,8·SE. El sesgo de selección mueve la media de Δ, no su SE.
- El MDE es una **cota inferior**: el criterio es una conjunción (dos esquemas y RPS), la validación
  incluye temporadas sin público, y con 25 bloques de liga × temporada el percentil subcubre algo.
- El SE y el MDE se anotan aquí y van a commit y push **antes** de `make dc006-predict`. **No es
  compuerta**: se cruza igual, pero la frase se lee contra ese MDE. El revisor estimó ≈ 0,0015
  frente a −0,0014 a −0,0019 esperado.

## Validación (2019/20–2023/24, n = 8.954, un solo cruce)
- `make dc006-predict` es un comando aparte: no acepta parámetros por línea de comandos y lee solo
  `reports/dc006_params.json`. `make dc006-eval` escribe `reports/dc006_validacion.md`, compara
  contra `preds_dc005.parquet` congelado, verifica su SHA-256 (95a71cee…6442987) y no recalcula
  DC-005. El bootstrap recibe B = 10.000 de forma explícita (`block_bootstrap` trae 2.000 por
  defecto).
- **Criterio (una sola prueba, sin multiplicidad):** DC-tiros mejora a DC-005 si
  - el IC 95 % de Δ log-loss (DC-tiros − DC-005) está **entero bajo cero** con bloques de fecha de
    decisión **y** con bloques liga × temporada (bootstrap percentil, **B = 10.000**, semilla 0);
  - **y** Δ RPS ≤ 0.
- Secundario, descriptivo: Δ por temporada; Δ con y sin recién ascendido; DC-tiros − H1-tiros.
- **Redacción escrita de antemano.** El IC que va en la frase es el de bloques de fecha; el de liga
  × temporada se cita siempre al lado. Los secundarios no cambian la frase.
  - Cumple (IC bajo cero en ambos esquemas y Δ RPS ≤ 0): "En validación, agregar tiros a
    Dixon-Coles baja el log-loss (Δ [IC])."
  - IC bajo cero en ambos esquemas pero Δ RPS > 0: "En validación, agregar tiros a Dixon-Coles baja
    el log-loss (Δ [IC]) pero no el RPS (Δ RPS); no cumple el criterio."
  - IC entero sobre cero en ambos esquemas: "En validación, agregar tiros a Dixon-Coles empeora el
    log-loss (Δ [IC])."
  - IC que excluye el cero en un solo esquema: "En validación, el IC de [esquema] excluye el cero y
    el de [otro] no ([ambos IC]); no cumple el criterio y no se distingue de forma robusta."
  - En otro caso: "En validación, Dixon-Coles con tiros no se distingue del Dixon-Coles congelado
    (Δ [IC]); no es un empate demostrado."

  Todas terminan igual: "La hipótesis salió de un análisis exploratorio en esta misma
  validación."

## Contra el jardín de senderos
- Un solo cruce a validación, con la única configuración congelada.
- Comandos separados (`dc006-grid`, `dc006-predict`, `dc006-eval`); JSON versionado en `reports/`
  con commit y push antes de predecir; SHA-256 de los parámetros, la grilla y las predicciones.
- Desempate ≥ 1e-5 y todas las constantes declaradas arriba.
- Si falla, **no hay segunda versión sobre validación** (otra señal, otro rezago, `w_x` por liga,
  `o_x` compartido por localía: cada una sería una ficha nueva y no ciega).
- Si la auditoría encuentra un error de código después de cruzar, lo corrijo, repito la selección
  completa con esta ficha, sin decisiones nuevas, y reporto las dos versiones.
- Si pasa, DC-tiros es **candidato a "modelo puro"** para Bronce, no un baseline. DC-005 no cambia.
- Ni el auditor ni yo corremos variantes en validación sin ficha. La auditoría de fuga usa mutantes
  o temporadas de ajuste.

## Fuera de esta ficha (cada una con la suya)
Prior asimétrico de ataque y defensa · olvido por escalón entre temporadas · predicción
exp(η + var/2) · xG (cuando vuelva Understat).

## Decisión según el resultado
- **Compuerta cerrada:** ficha negativa en ajuste; validación sin gastar. Paso a A5 (jugadores).
- **Cumple:** DC-tiros queda como candidato a modelo puro (declarado con nombre y commit antes de
  `/prueba-final`). Su estado (a, d) pasa como feature candidata a A6.
- **No se distingue o empeora:** resultado negativo, se publica en la bitácora; DC-005 sigue como
  baseline y paso a A5.
- En cualquier caso, la `disponible_desde` de los tiros queda declarada en
  `features/build.py::feature_availability` (cierra el incumplimiento abierto de la 003).

---

## Resultado
**Congelado** (2026-12-12, `make dc006-grid`, solo temporadas ≤ 2018/19, 4 min; antes de generar
cualquier predicción de validación de DC-tiros):
- **Controles:** c₁ = 0,27506 y c₂ = 0,00369 (OK, redondean a lo de la 003). `w_x` = 0 da
  0,975229, con una diferencia máxima por partido frente a `preds_dc005` de 0 (OK).
- **Grilla** (log-loss de ajuste, n = 9.130, sin errores de convergencia):

  | `w_x` | 0 | 0,125 | **0,25** | 0,5 | 1 | 2 |
  |---|---|---|---|---|---|---|
  | log-loss | 0,975229 | 0,974888 | **0,974829** | 0,975123 | 0,976218 | 0,978247 |

- **DC-tiros = DC-005 + `w_x` 0,25**, rezago 3 días. No cae en borde, así que no hubo ampliación.
- **Compuerta:** mejora frente a `w_x` = 0 de **0,00040** ≥ 0,0003. **Abierta, por poco.** La
  mejora queda **bajo** el rango esperado en ajuste (0,0005–0,0015).
- **Sensibilidad** (rezago 7 días, descriptiva): 0,974925, es decir, conserva el 76 % de la mejora.
- **Cobertura de tiros:** completa salvo D1 2005/06 (sin tiros), I1 2005/06 (96 %) y tres
  liga × temporada al 99,7 %.
- **Potencia** (antes de cruzar): SE escalado a n = 8.954 de 0,00033 (bloques de fecha) y 0,00032
  (liga × temporada). **MDE 80 % ≈ 0,0009, cota inferior.** Si el efecto real en validación fuera
  del tamaño del de ajuste (≈ 0,0004), la potencia sería ≈ 25 %: "no se distingue" es lo más
  probable. Un efecto como el exploratorio de la 003 (0,0014–0,0019) sí sería detectable.
- **SHA-256:**
  - `dc006_params.json`: 882bc10f9bdd6e711be8c40d4a9d9152a95da1ac3b1152f27b9f93216b601dd6
  - `dc006_grid.csv`: 5ab6d753367d0dd5a14f9b4f4ed61b803b98b49555f10b6a05ac364ba55b842e

## Decisión

## Revisión estadística
Revisión del diseño (2026-12-12, antes del código): **acepta con reservas**. Bloqueantes incorporados:
- redacción completa y simétrica (cinco desenlaces);
- c₁ y c₂ congelados en el JSON, con control;
- test de fuga con frontera, sin pasar en vacío;
- comparación contra `preds_dc005` con SHA-256, control por partido y cláusula de error.

Menores incorporados:
- `o_h`, `o_v` separados por localía, decidido ahora;
- λ sin reescalar;
- c₁ y c₂ declarados;
- rezago "razonable", con sensibilidad de 7 días;
- potencia con ambos esquemas, como cota inferior;
- "Qué espero" justificado;
- reintento con `o_h`, `o_v`;
- B = 10.000 explícito.
