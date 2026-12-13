# Bitácora — Proyecto A (fútbol)

## Estado actual
- **Repos:** código público `github.com/tomasjarufe6-a11y/futbol-prediccion`; snapshots crudos en
  el privado `tomasjarufe6-a11y/futbol-datos` (deploy key de escritura solo para ese repo, secret
  `DATA_REPO_KEY`; clave de cuotas en el secret `ODDS_API_KEY`).
- **Fase:** A0–A6 hechas. **A6 cerrada con Bronce** (prueba final mirada una vez); **A7
  encendida** (predict y settle en GitHub Actions, web en
  https://tomasjarufe6-a11y.github.io/futbol-prediccion/), y se cumple cuando la primera jornada se
  liquide sola. A8 y A9 diseñadas (fichas 010 y 011), sin correr.
- **Muestra 2026/27 hasta el 07/12** (ficha 012): miradas = **1**.
- **Prueba final (2024/25, 2025/26):** miradas = **1** (2026-12-13 14:12 UTC, `c695d4e`), más una
  corrida correctiva pre-declarada y sin reclamo (S-log-r3). **No se vuelve a mirar.**
- **Miradas a validación (2019/20–2023/24):** fichas 003–009.
- **Modelos:**
  - champion en vivo: DC-005 (baseline);
  - challenger: S-log, el modelo puro declarado, que en vivo usa H1-tiros-r3.

  Champion/challenger según A.8: el reemplazo pide N jornadas en vivo.
- **Siguiente (empezar aquí):**
  - **primer sello real: viernes 18/12** (12:07 UTC). Entre el 15 y el 17 de diciembre no hay
    partidos, así que el martes 15 `predict` corre y no sella nada. Hay que revisar que selle
    champion y challenger, y que `settle` (05:17 UTC diario, más el paso previo dentro de
    `predict`) complete la historia con `scores`;
  - los cron de GitHub llegan con horas de atraso: si un sello no aparece, dispararlo a mano
    (`gh workflow run predict.yml`) dentro de las 24 h de la decisión;
  - antes del viernes, refrescar Football-Data a mano y volver a subir `live_history.parquet`. Así
    se cubre la posibilidad de partidos del 8 al 10 de diciembre y vuelven los tiros recientes;
  - después de la primera jornada liquidada, cerrar A7 en el plan;
  - para A9 (ficha 011), revisar el diseño con `revisor-estadistico` y la fuente con
    `/nueva-fuente`;
  - para A8 (ficha 010), elegir una fuente de noticias con términos verificados.

  Pendientes sueltos:
  - Understat y ClubElo siguen caídos (13/12);
  - comisión de Betfair desde Chile (supuesto 5 %, sin verificar);
  - confirmar que los términos de The Odds API permiten una segunda cuenta para `scores` (secret
    `ODDS_API_KEY_SCORES`);
  - Transfermarkt está detenido desde julio de 2026, así que H2 no sirve en vivo;
  - refrescar a mano la historia de Football-Data en `futbol-datos` cuando se quiera tiros
    recientes: los `scores` no traen tiros;
  - abrir Claude Code **dentro de `futbol-prediccion`**, para que carguen los subagentes del
    proyecto.
- **Cómo trabajo** (lo aprendido en la sesión 2):
  - ficha → revisión del diseño → commit y push → código → commit y push → correr → auditoría →
    revisión, siempre en ese orden;
  - ningún número a la bitácora ni a la web sin pasar por `auditor-leakage`;
  - el auditor no corre variantes nuevas en validación sin ficha;
  - comandos: `make help`. Fichas en `docs/experimentos/` (001, 002 y 004–009 y 012 cerradas; 003 con xG pendiente; 010 y 011 diseñadas) e informes en
    `reports/`.

## Registro

### 2026-12-13 — Sesión 4 (modo persistente): A5, A6, prueba final, A7
Tomás autorizó: modo persistente con subagentes, correr la prueba final sin consultarlo si
`auditor-leakage` y `revisor-estadistico` aprueban, y encender y publicar los workflows y la web.

**Hecho:**
- **Fuentes** (13/12):
  - Football-Data prohíbe bots y scrapers: ninguna descarga automática, solo refresco manual;
  - Understat y ClubElo siguen caídos;
  - The Odds API `scores` cuesta 2 créditos por liga.
- **A5:**
  - ingesta de Transfermarkt (CC0, 100 % emparejado, `a1aab7c`);
  - **ficha 007, negativa:** el once probable no se distingue de DC-005 recalibrado,
    Δ = −0,0005 [−0,0016; +0,0006]. Auditada sin fuga. H2 no entra al combinador.
- **A6** (fichas 008 y 009, revisadas antes del código):
  - **S-log** (apilamiento logístico de DC-005, DC-tiros, H1-tiros y CatBoost + pi, con contexto)
    es el modelo puro declarado. En validación: 0,98699; contra DC-005, −0,0014
    [−0,0033; +0,0006].
  - **Capa de mercado:** w < 0 en todas las temporadas (el mercado corrige mis desvíos). Agregué la
    condición 2c de Plata (w > 0) antes de mirar.
  - **Ensayo general** con la vía cerrada: reproducción exacta de los baselines.
  - Auditoría previa: **no apta** (dos fallos de protocolo de la fase B que podían quemar la
    muestra). Los corregí, con tests, y la re-auditoría dio **apta**.
- **Prueba final** (una sola mirada, protocolo en dos fases; la mirada se subió antes de las
  métricas):
  - **Bronce: sí.** S-log le gana a los cuatro baselines congelados. Contra DC-005:
    −0,00515 [−0,00789; −0,00245]; contra los otros tres, entre −0,0044 y −0,0068, todos con IC bajo
    cero y Δ RPS < 0.
  - **Plata: no.** Brecha de 1,53 % con el cierre, w < 0 y la 2b incluye el cero.
  - **Oro: no.** 20 apuestas, menos de 500; CLV −7,4 %.
  - **Auditoría posterior:** válido con reservas. H1-tiros usaba tiros sin el rezago de 3 días; es
    el incumplimiento que la 003 dejó abierto, y lo declaré tarde.
  - **Corrida correctiva S-log-r3** (pre-declarada, sin reclamo): contra DC-005,
    −0,00513 [−0,00788; −0,00246], así que el **Bronce queda confirmado** con insumos disponibles en
    tiempo real. La diferencia con S-log es +0,00002.
  - El Δ esperable a futuro es menor: el promedio 2017–2023 fue −0,0020.
- **A7:**
  - pipeline en vivo (fixtures desde los snapshots, sello exclusivo, `settle` con `scores`,
    historia en el repo privado);
  - auditado; once hallazgos corregidos;
  - web Astro en GitHub Pages;
  - S-log como challenger con sello paralelo;
  - presupuesto de The Odds API de ≈ 495 créditos en el peor mes, de 500 (día de reinicio: 10; `scores` con clave propia).

- **Ficha 012, muestra nueva 2026/27** (657 partidos ya jugados, una sola mirada): S-log − cierre
  de las casas = +0,0081 [−0,0014; +0,0172], **"no se puede decir"**. En simple: no les ganamos a
  las casas (su cierre tuvo un error ≈ 0,8 % menor), aunque no es concluyente. Contra DC-005:
  −0,0060 [−0,0135; +0,0004]. Auditada: correcta.
- **Coautor:** quité la línea de coautor de 53 mensajes (cambiaron los hashes de los 62 commits; reescritura de la historia, sin cambiar
  contenidos ni fechas). Las equivalencias de hashes están en `docs/equivalencias_commits.md`.

- **Web ampliada** (datos auditados, regla 7):
  - explorador de equipos (DC-005: fuerza neta a + d con banda);
  - ficha de partido (contribuciones de S-log, con la familia Dixon-Coles combinada por
    colinealidad, y grilla de marcadores);
  - máquina del tiempo (walk-forward por fecha, 2019/20–2025/26);
  - saldo de papel (sin cuotas crudas, por los términos de Football-Data);
  - portada por preguntas y glosario.
- **Verificación general** con un enjambre de subagentes:
  - consistencia de cifras entre documentos (24 puntos corregidos);
  - preparación del vivo: los cron de GitHub se atrasan horas, así que moví los horarios fuera de
    la hora en punto, `predict` completa la historia antes de sellar y el umbral de consulta queda
    en 36 h;
  - limpieza del código: `alpha` en vez de `C` (mismos bits), constantes centralizadas,
    `uv sync --locked`, test de SHA congelados, `FutureWarning` como error y tests lentos marcados.

  La CI queda en verde sin `data/` (guardas en 3 tests).

**Correcciones al plan:**
- A.7: el cierre de Betfair va con la cuota cruda, sin comisión;
- A.10: estados de A5–A9.

**Cómo trabajé:**
- cerca de 25 subagentes, todos con archivos propios y sin git;
- yo hice los commits después de verificar;
- toda cifra pasó por `auditor-leakage` y `revisor-estadistico`;
- los subagentes del proyecto se usaron como agentes generales con su misma definición, porque la
  sesión se abrió en `D:\MPRED`.

### 2026-12-12 — Sesión 3: ficha 006 (tiros en Dixon-Coles), negativa
- **Ficha 006**: diseño revisado (`71c4904`) → código (`b82dcbd`) → parámetros (`01f79ca`) →
  resultado (`7adae82`). Cada paso con push antes del siguiente.
- **Diseño:** DC-005 más un término de tiros con peso `w_x` (señal congelada de la 003). Usé
  desplazamientos `o_h` y `o_v` separados por localía, decididos antes de correr. Los tiros entran
  con rezago de D + 3 días; queda declarado en `feature_availability`, lo que cierra el
  incumplimiento abierto de la 003.
- **Ajuste:** el control con `w_x` = 0 reproduce DC-005 exacto. Gana `w_x` = 0,25 con una mejora de
  0,00040, así que la compuerta (0,0003) quedó abierta por poco. MDE 80 % ≈ 0,0009.
- **Validación:** DC-tiros − DC-005 = −0,00054.
  - IC con bloques de fecha: [−0,00106; −0,00001]. Con liga × temporada: [−0,00110; +0,00002].
  - Δ RPS = −0,00016.
  - **No cumple** (el IC excluye el cero en un solo esquema). La elección entre las frases 4 y 5
    depende de la semilla (45 % / 55 %), pero "no cumple" no depende de ella.
- **Auditoría** (`auditor-leakage`): sin fuga. Mutantes con los parámetros reales, I1 reproducida
  bit a bit. **Revisión final:** acepta con reservas; la redacción quedó corregida.
- **Decisión:** DC-005 sigue como baseline. DC-tiros no es candidato a modelo puro y no hay segunda
  versión sobre esta validación.
- Prueba final: sin miradas.

### 2026-12-10 — Sesión 2 (cont.): ficha 005, baseline congelado
- **Ficha 005** (`b16c7dc` → código `1db2e74` → parámetros `1ef0435` → resultado `e9edb9e`,
  `a2614ed`), con el diseño revisado antes del código. La grilla de 768 combinaciones, solo en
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
- **Ficha 003 (H1)**: ficha `8a6fd55` → código `8b639c2` (`src/futbol/models/h1.py`, filtro de
  estados goles + tiros de Football-Data) → comparación `c18a1f3` → resultado. `make h1`,
  `make h1-eval`, `make h1-explore`. Criterio cumplido: H1-tiros − Dixon-Coles = −0,0036
  [−0,0055; −0,0018], p de Holm ≤ 0,0015. Auditado y revisado (aceptado con reservas).
- **Ficha 004 (DC-justo)**: ficha `939b2c4` y código `4c793d2` subidos **antes** de correr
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
- A3: fichas 001 y 002 escritas y commiteadas **antes** de correr (commit `74985f1`). Estudio en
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
