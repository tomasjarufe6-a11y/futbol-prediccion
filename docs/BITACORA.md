# Bitácora — Proyecto A (fútbol)

## Estado actual
- **Repos:** código público `github.com/tomasjarufe6-a11y/futbol-prediccion`; snapshots crudos en
  el privado `tomasjarufe6-a11y/futbol-datos` (deploy key de escritura solo para ese repo, secret
  `DATA_REPO_KEY`; clave de cuotas en el secret `ODDS_API_KEY`).
- **Fase:** A0–A3 hechas (post 1 de LinkedIn al final, con pruebas) · **A4 hecha con H1-tiros**
  (ficha 003; Understat en mantenimiento, ingesta y variantes xG pendientes) · fichas 004 y 005
  cerradas: **DC-005 es el baseline congelado de referencia** · ficha 006 (tiros en Dixon-Coles)
  por diseñar.
- **Prueba final (2024/25, 2025/26):** miradas = **0**.
- **Miradas a validación (2019/20–2023/24):** ficha 003 (H1-goles, H1-tiros), 004 (DC-justo y 4
  variantes post hoc del auditor) y 005 (DC-005, una sola configuración). La validación no es ciega
  para Dixon-Coles con ventana larga y λ de ascendidos, ni para la señal de tiros.
- **Siguiente (empezar aquí):** escribir la **ficha 006, tiros en Dixon-Coles**, siguiendo las
  notas de diseño de abajo. Antes del código, pasar el diseño por `revisor-estadistico`; después,
  commit y push de la ficha. Luego viene A5 (jugadores), que puede traer señal nueva de verdad: para
  Bronce hace falta ganarle a DC-005 por ≈ 0,0035, y hoy H1-tiros está a −0,0002.
  Pendientes sueltos:
  - reintentar Understat (si vuelve, correr H1-xG y H1-xG-estado tal como dice la ficha 003, más
    el control H1-tiros con calentamiento desde 2014/15);
  - comisión de Betfair desde Chile;
  - ClubElo.
- **Notas de diseño para la ficha 006** (revisor, 2026-12-10):
  - *Modelo:* anidado. DC-005 más un término de cuasi-Poisson de tiros con peso `w_x` sobre las
    mismas log-tasas y un desplazamiento por liga estimado en cada ajuste. Con `w_x = 0` debe
    reproducir DC-005 (control: 0,975229 ± 1e-5 en ajuste). La señal es la de la ficha 003,
    congelada: c₁ = 0,275, c₂ = 0,0037. Sin ingeniería nueva.
  - *Qué se ajusta:* solo `w_x`, en 2014/15–2018/19, con grilla declarada (p. ej.
    {0; 0,125; 0,25; 0,5; 1; 2}) y una ronda de bordes. Los cinco hiperparámetros de DC-005
    quedan fijos.
  - *Regla 1:* fijar antes de correr el `disponible_desde` de los tiros (rezago de publicación de
    Football-Data, ~2 veces por semana). Test de fuga con un mutante sobre los tiros, usando solo
    temporadas ≤ 2018/19.
  - *Compuerta en ajuste:* si gana `w_x = 0` o la mejora es menor que 0,0003, no se cruza a
    validación y la ficha cierra como negativa.
  - *Criterio (una sola prueba):* Δ log-loss DC-tiros − DC-005 con IC 95 % entero bajo cero, tanto en
    bloques de fecha de decisión como en liga × temporada, y Δ RPS ≤ 0. B = 10.000. Tres frases
    escritas de antemano que cierren con "la hipótesis salió de un análisis exploratorio en esta misma
    validación".
  - *Potencia:* calcularla antes de cruzar, con la dispersión del período de ajuste. El revisor
    estima que el 80 % exige ≈ 0,0015, y lo esperado es −0,0014 a −0,0019, exploratorio. "No se
    distingue" es un desenlace probable.
  - *Contra el jardín de senderos:*
    - un solo cruce a validación;
    - comandos separados y JSON versionado en `reports/` con commit y push antes de predecir;
    - SHA-256 de los artefactos;
    - desempate ≥ 1e-5 y todas las constantes declaradas;
    - si falla, no hay segunda versión sobre validación;
    - si pasa, DC-tiros es candidato a "modelo puro", no baseline.
  - *Fuera, cada una con su ficha:* prior asimétrico, olvido por escalón entre temporadas,
    predicción exp(η + var/2), xG.
- **Cómo trabajo** (lo aprendido en la sesión 2):
  - ficha → revisión del diseño → commit y push → código → commit y push → correr → auditoría →
    revisión, siempre en ese orden;
  - ningún número a la bitácora ni a la web sin pasar por `auditor-leakage`;
  - el auditor no corre variantes nuevas en validación sin ficha;
  - comandos: `make help`. Fichas en `docs/experimentos/` (003–005 cerradas) e informes en
    `reports/`.

## Registro

### 2026-12-10 — Sesión 2 (cont.): ficha 005, baseline congelado
- **Ficha 005** (`47df175` → código `c2540d6` → parámetros `4b085c6` → resultado `abd85d9`,
  `f277785`), con el diseño revisado antes del código. La grilla de 768 combinaciones, solo en
  2014/15–2018/19, eligió DC-005: ventana toda, ξ 0,0018, λ 0,5, λ de ascendidos 8, o −0,15.
- En validación (no ciega, descriptivo): DC-005 tiene 0,98835 de log-loss y H1-tiros − DC-005 =
  −0,0002 [−0,0017; +0,0014], así que "no se distingue". Auditoría sin fuga; revisión aceptada con
  reservas, ya corregidas.
- **Corrección al plan (A.9, Bronce):** ganarle en una sola mirada a los cuatro baselines congelados
  (Dixon-Coles de referencia, DC-justo, DC-005 y CatBoost + pi), con IC 95 % bajo cero en log-loss y
  Δ RPS ≤ 0. Cambiado después de ver validación y antes de la prueba final. Potencia: ≈ 0,0035
  contra DC-005; hoy H1 está a −0,0002.
- Tests movidos para que no predigan temporadas de validación con variantes no congeladas.
  `make help` ahora muestra los targets con dígitos.
- Prueba final: sin miradas.

### 2026-12-10 — Sesión 2: A4 (H1) y baseline justo
**Hecho**
- Instalé las skills externas de 3.1 (`taste-skill`, revisada: sin hooks ni MCP; `example-skills`
  con `webapp-testing`). Decidí dejar el post 1 de LinkedIn para el final.
- Understat responde "We will come back soon" (HTTP 200) desde dos IP: H1 por etapas.
- **Ficha 003 (H1)**: ficha `c9e99b8` → código `120d153` (`src/futbol/models/h1.py`, filtro de
  estados goles + tiros de Football-Data) → comparación `bf17216` → resultado. `make h1`,
  `make h1-eval`, `make h1-explore`. Criterio cumplido: H1-tiros − Dixon-Coles = −0,0036
  [−0,0055; −0,0018], p de Holm ≤ 0,0015. Auditado y revisado (aceptado con reservas).
- **Ficha 004 (DC-justo)**: ficha `3580c5f` y código `f8cbc0a` subidos **antes** de correr
  (`src/futbol/models/dc_fair.py`: Dixon-Coles propio con encogimiento y grilla en 2014/15–2018/19).
  Criterio cumplido: H1-tiros − DC-justo = −0,0025 [−0,0039; −0,0008], p = 0,002.
- Correcciones de las auditorías: p bootstrap (k + 1)/(B + 1); guardas en `prepare` y `load_base`;
  lista de equipos externa en `run_filter` y `predict` (para el vivo); error si L-BFGS no converge;
  tests de ventanas y de fuga del mismo día con control de poder (51 tests).

**Decidido**
- Lo que se puede afirmar es menos que lo que dicen los criterios:
  - el ajuste de H1 apagó la dinámica (q ≈ 0, φ = 1);
  - el 88–93 % de la ventaja está en los partidos con un recién ascendido;
  - un Dixon-Coles con ventana de 8 años y λ propio de ascendidos (post hoc del auditor) no se
    distingue de H1-tiros (−0,0002 [−0,0017; +0,0013]).

  Frase pública acotada en la ficha 004. Me desvío de lo pre-registrado en la 004, en contra de mi
  hipótesis: DC-justo no es la vara de Bronce hasta cerrar la 005.
- Lo único que aporta de forma medible (exploratorio) es la señal de tiros: −0,0014 a −0,0019 de
  log-loss dentro de H1.
- Desde la 004, las fichas y el código se suben al remoto antes de correr (sello externo).

**Correcciones al plan**
- A.10, A4: cumplida con tiros de Football-Data; Understat y las variantes xG quedan pendientes.
- `docs/fuentes.md`: Understat en mantenimiento; el ingestor debe validar el contenido, no solo el
  código HTTP.

**Prueba final:** sin miradas.

### 2026-12-10 — Sesión 1 (cont.): auditoría independiente de A2/A3 y A0
**Auditoría `auditor-leakage` (fable).** Veredicto: sin fugas que cambien los números; reprodujo
freq, Elo, CatBoost y Dixon-Coles exactamente y verificó que nada toca 2024+. Hallazgos y respuesta:
- H1 (importante): el test del futuro falso con corte fijo no detectaba fugas de pocos días. →
  `tests/test_no_leakage_strict.py`: truncado por fecha de decisión (12 fechas), control de poder
  con un mutante, espía de `walk_forward`, Dixon-Coles con futuro aleatorio y guardas de prueba final.
- H2 (importante): las cuotas pre de Football-Data se toman en la tarde, después de las 12:00 UTC.
  → `pre_odds_disponible_desde` = decisión + 6 h (18:00 UTC, conservador), `decision_mkt_utc` y
  `pre_odds_usable`; el modelo de mercado (H3) decide ahí, no a las 12:00. El snapshot "decision" en
  vivo pasa a las 16:00 UTC. Hoy no afecta a ningún número (los baselines no usan mercado).
- H3: Holm sobre 12 nichos, no 7 → corregido; conclusión igual.
- H4: la pendiente FLB depende del método → reporto multiplicativo y Shin; con Shin no hay FLB
  significativo en Pinnacle. **Corregí la conclusión de A3.**
- H5: `block_bootstrap` ignoraba `stat` → corregido (no afectaba números).
- H6: `dixon_coles_predict` sin guarda de prueba final → agregada.
- H7: origen de los hiperparámetros. Los fijé a priori, sin mirar validación: K = 20 y multiplicador
  de goles de eloratings.net, ventaja local 70, ξ = 0,0018 (valor de referencia de penaltyblog), ventana
  de 3 años, CatBoost con valores genéricos, C = 10. Desde ahora cualquier ajuste pasa por una ficha.
- H8: el pre-registro de 001/002 es débil (`market_study.py` se escribió después del commit de las
  fichas, pero el commit no lo prueba). Regla nueva: commit de la ficha, luego código, luego correr,
  en commits separados.
- H9: inconsistencia backtest/vivo con la lista de equipos de la temporada → `compute_ratings`
  acepta `season_teams` y hace inicialización perezosa de equipos no previstos.

**A0.** Clave de The Odds API guardada como variable de entorno de usuario (no en el repo). Prueba
real: **trae Pinnacle y Betfair Exchange** (`pinnacle`, `betfair_ex_eu`, además de `matchbook`), lo
que resuelve el pendiente de 0.1. Costo real: 1 crédito por liga y mercado.
Repos creados y `odds-snapshot` encendido: primera corrida automática completa el 2026-12-10 18:44 UTC
(5 ligas, 96 partidos, snapshot en `futbol-datos`). Quedan 490 créditos. Dos tropiezos en el camino:
PowerShell agregaba CR/LF al pasar secrets por tubería (clave inválida, llave SSH ilegible) y el
script no fallaba ante HTTP 401. Ahora sale con error si alguna liga falla.

### 2026-12-10 — Sesión 1: arranque del proyecto
**Hecho**
- Entorno: instalé `uv` 0.13, `git` 2.56 y GNU `make` 4.4 (no estaban). Repo `futbol-prediccion`
  con la estructura de la sección 1, subagentes (`.claude/agents/`, 7) y skills propias
  (`.claude/skills/`, 7).
- A1: ingesta de Football-Data top 5, 2005/06 → 2026/27 (110 archivos, caché, pausas de 2 s,
  `.meta.json` con `descargado_el`). Tabla maestra `data/interim/matches.parquet`: 38.680 partidos,
  cuotas normalizadas como `odds_{casa}_{pre|close}_{sel}`. Reporte `make data-report` →
  `reports/calidad_datos.md`: 0 duplicados, 0 resultados incoherentes; 16 cuotas = 0 y 10 tríos con
  margen negativo anulados en la ingesta.
- A2: mercado sin margen (multiplicativo, potencia, Shin con `penaltyblog.implied`) para Pinnacle,
  promedio, Bet365 y Betfair Exchange, pre y cierre; cierre de referencia con la jerarquía A.7;
  `decision_utc` (viernes o martes 12:00 UTC); Elo propio y pi-ratings (algoritmo original del
  paper) con `disponible_desde`; Dixon-Coles con decaimiento reajustado en cada fecha de decisión;
  CatBoost + pi; marco walk-forward y `make eval` con IC por bootstrap de jornadas.
- Tests: `test_no_leakage.py` (disponible_desde ≤ decisión, decisión < inicio, regla de días,
  **prueba del futuro falso** sobre los ratings, sin cuotas de cierre en features pre),
  `test_data.py` (parser de columnas, `team_map.csv` completo, integridad), `test_ah_implied.py`.
- A3: fichas 001 y 002 escritas y commiteadas **antes** de correr (commit `ef651bb`). Estudio en
  `reports/a3_mercado.md`.

**Correcciones al plan (verificadas contra los datos)**
- Betfair Exchange (`BFE*`) en Football-Data existe **solo desde 2024/25**, no antes. En validación
  (2019/20–2023/24) el cierre de referencia es siempre Pinnacle; en 2025/26 queda BFE (94 %) y
  promedio (6 %).
- Antes de 2019/20 el promedio y el máximo de mercado vienen de BetBrain (`BbAv*`, `BbMx*`); los
  unifiqué con `Avg`/`Max` y registro la fuente (`src_avg_pre`).
- El 1X2 de Pinnacle pre existe desde 2012/13; sus cuotas AH y O/U (pre y cierre) recién desde
  2019/20. Antes solo hay AH y O/U promedio de BetBrain (pre).
- Football-Data no trae partidos futuros (solo jugados): los fixtures en vivo vienen del recolector.
- `penaltyblog.ratings.PiRatingSystem` no es el algoritmo del paper (no usa la transformación
  b^{|R|/c} ni ψ = c·log10(1+e)). Implementé el original con λ = 0,035 y γ = 0,7.
- Comisión de Betfair Exchange: la probabilidad justa se calcula con la cuota cruda; la comisión
  (5 %, **verificar la tasa aplicable desde Chile**) se aplica solo al ROI/CLV de apuestas tomadas en
  el exchange. Aplicarla antes de quitar el margen sesgaría las probabilidades.
- ClubElo: `api.clubelo.com` no responde desde aquí (timeout http y https; el sitio sí carga).
  Queda pendiente; no bloquea porque el plan usa un Elo propio (A.5).
- The Odds API gratis = 500 créditos/mes: no alcanza para "varias veces al día" con 3 mercados.
  Calendario ajustado a ~460 créditos (ver `odds-snapshot.yml`).

**Decisiones**
- El estudio A3 usa 2012/13–2023/24 y **no** 2024/25 (el plan lo incluía), porque sus hallazgos
  guían el diseño de H3/H4 y mirar la prueba final para diseñar viola la regla 3. 2024/25 y 2025/26
  se reportan una sola vez como confirmación con el modelo congelado.
- Método de margen por defecto: Shin (empate práctico con potencia: 0,96281 vs 0,96279 en Pinnacle de
  cierre).
- ρ de Dixon-Coles para la grilla AH: −0,10 (elegido en 2012/13–2018/19).
- El walk-forward solo genera predicciones hasta 2023/24; `evaluation.run` y `walkforward` se
  niegan a tocar 2024/25+ sin `/prueba-final`.

**Resultados (validación 2019/20–2023/24, n = 8.954; pendientes de auditoría)**

| Modelo | Log-loss | RPS | Skill vs. cierre [IC 95 %] |
|---|---|---|---|
| Mercado cierre (Pinnacle, Shin) | 0,9706 | 0,1955 | 0 |
| Mercado pre (viernes/martes) | 0,9733 | 0,1963 | −0,0027 [−0,0044, −0,0011] |
| CatBoost + pi-ratings | 0,9906 | 0,2016 | −0,0206 [−0,0246, −0,0165] |
| Dixon-Coles | 0,9918 | 0,2021 | −0,0218 [−0,0256, −0,0178] |
| Elo + logit | 0,9923 | 0,2021 | −0,0223 [−0,0260, −0,0183] |
| Frecuencias | 1,0750 | 0,2310 | −0,1075 |

A3 en una línea por hipótesis: FLB con probabilidad multiplicativa en todas las casas (Pinnacle
cierre 1,05), pero **con Shin desaparece en Pinnacle** (1,025 [0,995; 1,054]) y solo queda en el
promedio de mercado (1,037 [1,006; 1,068]) · el cierre le gana al pre por 0,0027 de
log-loss · el 1X2 derivado de AH + O/U empata con el 1X2 de Pinnacle en pre y es levemente peor al
cierre · **ningún nicho de H4-b tiene CLV positivo tras Holm**.
