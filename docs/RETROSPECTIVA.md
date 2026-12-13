# Retrospectiva: Proyecto A (fútbol)

- Escrita: 2026-12-13, al cerrar la sesión 4. El vivo ya está encendido y la prueba final ya se miró.
- Para qué sirve: hice este proyecto para aprender a hacer bien el Proyecto B (demanda eléctrica
  del SEN). Este documento junta lo que hice, cómo lo probé, en qué me equivoqué y qué me llevo al
  siguiente proyecto. Cada cifra está copiada de su ficha o informe. Si una cifra de aquí no calza
  con la fuente, manda la fuente.
- Fuentes: `docs/BITACORA.md`, fichas `docs/experimentos/001`–`012`, `docs/fuentes.md`,
  `docs/operacion_vivo.md`, `docs/equivalencias_commits.md`, `PLAN.md`, `git log`, `Makefile`,
  `tests/`, `reports/prueba_final/informe.md` y `reports/muestra_2627/informe.md`.

---

## 1. Resumen en una página

**Qué logré**
- **Bronce en la prueba final** (2024/25–2025/26, n = 3.504, una sola mirada el 2026-12-13 a las
  14:12:23 UTC, registrada en `c695d4e` antes de calcular métricas). Mi modelo puro declarado,
  **S-log**, un apilamiento logístico de DC-005, DC-tiros, H1-tiros y CatBoost + pi sin datos de
  mercado, le gana a los cuatro baselines congelados:

  | S-log contra | Δ log-loss [IC 95 %, B = 2.000] | Δ RPS |
  |---|---|---|
  | Dixon-Coles de referencia | −0,00623 [−0,00923; −0,00330] | −0,00190 |
  | DC-justo | −0,00684 [−0,00969; −0,00392] | −0,00199 |
  | **DC-005** | **−0,00515 [−0,00789; −0,00245]** | −0,00150 |
  | CatBoost + pi | −0,00445 [−0,00715; −0,00142] | −0,00140 |

- **Bronce confirmado por una corrida correctiva** pre-declarada y sin reclamo (S-log-r3, con el
  rezago de tiros que H1 debió tener desde el principio). Contra DC-005 da −0,00513
  [−0,00788; −0,00246], y S-log-r3 − S-log = +0,00002 [−0,00003; +0,00007].
- **Sin Plata.** La brecha con el cierre de referencia es de 1,53 % [0,96; 2,07] (el umbral es 1 %).
  Además w = −0,185 (2024/25) y −0,201 (2025/26), y M1 − M0 = −0,00050 [−0,00125; +0,00027]. El
  mercado corrige mis desvíos; mi modelo no le agrega información.
- **Sin Oro.** La regla H5 hizo 20 apuestas, menos de las 500 exigidas. CLV −7,39 % [−11,03; −4,01],
  solo descriptivo.
- **Muestra nueva 2026/27** (ficha 012, 657 partidos jugados entre el 15/08 y el 07/12, una sola
  mirada): S-log − cierre de las casas = +0,00806 [−0,00142; +0,01718], es decir **"no se puede
  decir"**. En simple: no les ganamos a las casas (su cierre tuvo un error ≈ 0,8 % menor), aunque no
  es concluyente. Contra DC-005: −0,00603 [−0,01349; +0,00036].
- **Vivo encendido** (A7): `predict` y `settle` en GitHub Actions, con champion DC-005 y challenger
  S-log (con H1-tiros-r3) sellados en paralelo. El primer sello real es el viernes 18/12. A7 se cumple
  cuando la primera jornada se liquide sola.
- **Web** en GitHub Pages (Astro + Tailwind + ECharts): jornada, registro, modelo contra mercado,
  explorador de equipos, ficha de partido, máquina del tiempo, saldo de papel sin cuotas crudas y
  glosario.

**Qué no logré y por qué importa**
- Ninguna de mis hipótesis "propias" pasó limpia: H1 ganaba por los ascendidos y no por la dinámica
  (003, 004), los tiros en Dixon-Coles no se distinguieron de forma robusta (006) y el once probable
  tampoco (007). El Bronce vino de **combinar** modelos mediocres, no de una idea nueva.
- El Δ esperable a futuro es menor que el de la prueba: el promedio 2017–2023 de S-log − DC-005 fue
  −0,0020 [−0,0037; −0,0002].

---

## 2. El proceso, paso a paso

Todo ocurrió en cuatro sesiones: 10, 12 y 13 de diciembre de 2026, con 74 commits.

**A0. Repo, CI y recolector de cuotas (10/12).** Creé los repos (código público y datos privados),
los 7 subagentes y las 7 skills. Encendí `odds-snapshot` con The Odds API, que trae Pinnacle y
Betfair Exchange. Primera corrida automática completa: 2026-12-10 18:44 UTC, con 5 ligas y 96
partidos. Tropiezos: PowerShell agregaba CR/LF al pasar secrets y el script no fallaba ante un HTTP
401 (`505ec07`, `2434b6e`, `6cdd8f3`).

**A1. Ingesta y tabla maestra (10/12).** Football-Data top 5, 2005/06 → 2026/27: 110 archivos y
38.680 partidos, con 0 duplicados. Anulé 16 cuotas = 0 y 10 tríos con margen negativo. Corregí el
plan con los datos: Betfair Exchange existe solo desde 2024/25, y Pinnacle AH y O/U solo desde
2019/20.

**A2. Mercado sin margen, baselines y marco de evaluación (10/12).** Shin, potencia y multiplicativo;
`decision_utc` (viernes o martes 12:00 UTC); Elo y pi-ratings propios (el de `penaltyblog` no es el
del paper); Dixon-Coles; CatBoost + pi; `make eval` con IC por bootstrap. Validación (n = 8.954):
cierre 0,9706, CatBoost + pi 0,9906, Dixon-Coles 0,9918.

**A3. Eficiencia del mercado (fichas 001 y 002, 10/12).** Con Shin, el sesgo favorito-longshot
desaparece en Pinnacle (1,025 [0,995; 1,054]). El cierre le gana al pre por 0,0027. El 1X2 derivado
del AH empata en pre y es levemente peor al cierre. Ningún nicho de H4-b tiene CLV positivo tras Holm
(m = 12).

**Auditoría independiente de A2/A3 (10/12).** Nueve hallazgos (H1–H9). Los más importantes: el test
del futuro falso con corte fijo no detectaba fugas de pocos días, y las cuotas pre de Football-Data se
toman después de las 12:00 UTC. Respuesta: `test_no_leakage_strict.py` y
`pre_odds_disponible_desde` = decisión + 6 h.

**A4. H1, modelo de estados (ficha 003).** H1-tiros − Dixon-Coles = −0,00363 [−0,00553; −0,00181],
con p de Holm ≤ 0,0015, así que el criterio se cumplió. Pero el ajuste apagó la dinámica (q ≈ 0,
φ = 1) y el 93 % de la ganancia estaba en partidos con un recién ascendido. Understat (xG) estaba
caído, así que H1-xG quedó pendiente.

**Ficha 004, baseline justo.** H1-tiros − DC-justo = −0,00245 [−0,00392; −0,00083], p = 0,002:
cumple. Sin embargo, frente a un Dixon-Coles con ventana de 8 años y λ propio de ascendidos (post
hoc, del auditor) la diferencia fue −0,0002 [−0,0017; +0,0013]. Me desvié de la decisión
pre-registrada, en contra de mi hipótesis.

**Ficha 005, baseline congelado DC-005.** Grilla de 432 combinaciones (más una ronda de bordes),
solo en 2014/15–2018/19: ξ 0,0018, ventana toda, λ 0,5, m 16, o −0,15. En validación, 0,98835;
H1-tiros − DC-005 = −0,0002 [−0,0017; +0,0014], "no se distingue". Redefiní Bronce: cuatro
baselines, una sola mirada.

**Ficha 006, tiros en Dixon-Coles (12/12).** La compuerta en ajuste quedó abierta por poco (mejora
de 0,00040 frente al umbral de 0,0003) y el MDE fue ≈ 0,0009. En validación, −0,00054
[−0,00106; −0,00001] con bloques de fecha, pero [−0,00110; +0,00002] con liga × temporada: **no
cumple**. Aquí declaré por fin el rezago D + 3 de los tiros.

**A5. H2, once probable con Transfermarkt (ficha 007, 13/12).** Era la primera señal que no había
mirado en validación. P-log − C-log = −0,00053 [−0,00162; +0,00060]: no cumple, con un MDE ≈ 0,0024.
H2 no entra al combinador, y Transfermarkt está detenido desde julio de 2026.

**A6. Combinador y prueba final (fichas 008 y 009).** S-log quedó declarado (validación 0,98699;
contra DC-005, −0,00136 [−0,00333; +0,00063]) y congelado en `reports/modelo_puro.json`. Hice un
ensayo general con la vía cerrada. La auditoría previa dio "no apta" y, tras corregir, "apta". Siguió
la prueba final en dos fases: Bronce sí, Plata y Oro no. Después vinieron la auditoría posterior
("válido con reservas") y la corrida correctiva S-log-r3.

**Ficha 012, muestra 2026/27.** Ficha `a629d95` → código `66cbd9b` → fase A `2477652` → mirada
`1f7e6aa` → resultado `446223b`. Resultado: "no se puede decir" contra el cierre de las casas.

**A7. Vivo y web.** Pipeline en vivo (`b29828d`), con once hallazgos de auditoría corregidos
(`5f00b1d`). Web Astro, S-log como challenger (`fbad35f`) y una revisión general de consistencia
(24 puntos corregidos). A8 (noticias, ficha 010) y A9 (segundas divisiones, ficha 011) quedaron
diseñadas, sin correr.

---

## 3. Cómo se testeó

Esta es la parte que más quiero repetir. El método tiene capas, y cada una cubre un tipo de error
distinto: la fuga de datos, el jardín de senderos, los errores de código, los fallos de protocolo y
el autoengaño en la redacción.

### 3.1 El orden de cada experimento

1. **Ficha pre-registrada** en `docs/experimentos/NNN-*.md`, con hipótesis, qué espero, datos,
   métrica, criterio de éxito, redacción de cada desenlace y decisión según el resultado. **Commit y
   push antes del código.** Desde la 004 subo al remoto antes de correr: el servidor de GitHub fija la
   hora y yo no la puedo cambiar. El auditor confirmó el orden con las horas del servidor (005) y con
   el reflog del remoto y `gh api` (006).
2. **Revisión del diseño por `revisor-estadistico`** antes del commit de la ficha. No es un trámite:
   rechazó la primera versión de la 009 y en casi todas las demás encontró bloqueantes (en la 006,
   la redacción simétrica de cinco desenlaces y el test de frontera; en la 007, la doble amarilla y
   `is_starter` leído solo de apariciones).
3. **Código antes de correr**, en un commit aparte. Comandos separados por etapa: `*-grid` (solo
   ajuste), `*-predict` (lee solo el JSON congelado y no acepta parámetros por línea de comandos) y
   `*-eval`.
4. **Compuerta en ajuste.** En la 006, si la mejora en 2014/15–2018/19 no llegaba a 0,0003, no se
   cruzaba a validación. Así la validación no se gasta en algo que ni en ajuste funciona.
5. **Potencia antes de cruzar**, anotada con commit: el MDE de la 006 (≈ 0,0009) y de la 007
   (≈ 0,0024). La frase se lee contra ese MDE.
6. **Un solo cruce a validación**, con una sola configuración congelada (SHA-256 de parámetros y
   grilla en la ficha antes de predecir). Si falla, no hay segunda versión sobre esa muestra.
7. **Auditoría (`auditor-leakage`)** antes de que un número llegue a la bitácora o a la web: busca
   fuga con mutantes propios, reproduce bit a bit y revisa el protocolo.
8. **Revisión final** del revisor: ¿la conclusión se sigue de los números? En casi todas las fichas
   corrigió frases que afirmaban más de lo que había: "empata", "desaparece", "los tiros aportan".

### 3.2 La prueba final y cualquier muestra que se mira una vez

- **Vía cerrada por defecto.** Todas las guardas pasan por `walkforward.dev_limit()`, que devuelve 2023
  salvo dentro de un contexto que solo abre el comando de prueba final. La fase B exige además
  `CONFIRMO="<frase>"`.
- **Ensayo general** (`make prueba-final-ensayo`) con 2022/23–2023/24 como pseudo-prueba. Los
  baselines reprodujeron sus predicciones con diferencia 0 (H1: 3e-16). Sirvió para encontrar errores
  antes de la mirada.
- **Fase A** (`25f5003`): predicciones de 2024/25–2025/26 con el código congelado, solo con controles
  estructurales (3.504 filas, 0 NaN) y SHA-256 en el manifiesto. Ninguna métrica.
- **Registro de la mirada** (`c695d4e`): `miradas.json` se sube **antes** de calcular nada. La fase B
  se niega a correr si ya hay una mirada.
- **Fase B** (`46b2e7d`): calcula todo en un paso, con las redacciones escritas antes.
- **`preflight`** antes de registrar: SHA de la fase A y de `base.parquet`, árbol limpio y HEAD igual
  al remoto.
- La 012 repitió exactamente el mismo protocolo para 2026/27.

### 3.3 Estadística

- **Bootstrap por bloques**: de fecha de decisión (manda) y de liga × temporada (robustez), percentil,
  con B y semilla fijos (B = 2.000 para el veredicto de Bronce, B = 10.000 en 006 y 007, semilla 0).
  El p de bootstrap es (k + 1)/(B + 1), nunca 0.
- Holm cuando hay familia (003, m = 3; 002, m = 12). Para Bronce, en cambio, la conjunción hace
  innecesaria la corrección.
- **Redacciones de resultados escritas antes**, una por desenlace, incluidos los casos límite (IC de
  un solo esquema, signos opuestos, N = 0). Ninguna dice "empata": no rechazar no es equivalencia.
- **Reproducción bit a bit con SHA-256**: cada artefacto congelado tiene su hash en la ficha, y
  `test_frozen_shas.py` lo verifica.

### 3.4 Tabla de tipos de test

| Tipo de test | Qué detecta | Ejemplo real |
|---|---|---|
| `disponible_desde` ≤ decisión | Variables construidas con información posterior | `test_no_leakage.py::test_disponible_desde_before_decision`, `test_pre_odds_after_decision_and_before_kickoff` |
| Sin mercado en el modelo puro | Cuotas (pre o cierre) que se cuelan como variable | `test_no_leakage.py::test_pure_features_exclude_market`, `test_no_closing_odds_in_pre_features` |
| Futuro falso por fecha de decisión | Ratings que usan partidos posteriores, aunque sean de pocos días | `test_no_leakage_strict.py::test_ratings_truncation_per_decision_date` |
| **Control de poder del test de fuga** | Un test de fuga que pasa en vacío | `test_no_leakage_strict.py::test_truncation_test_has_power`, `test_h1.py::test_h1_truncation_has_power` |
| Mutante con frontera | Rezagos mal implementados (D + 3 cambia la predicción, D + 2 no) | `test_dc006.py::test_boundary`, `test_h2.py::test_boundary_power`, `test_live_challenger.py::test_live_shots_respect_lag` |
| Anidamiento | El modelo extendido no reproduce al base cuando el término nuevo vale 0 | `test_dc006.py::test_wx0_is_dc005`, `test_live_challenger.py::test_run_filter_default_reproduces_frozen_predictions` |
| Walk-forward por temporada | El apilador o la mezcla entrenando con la temporada que predicen | `test_stack.py::test_season_not_used_for_itself`, `test_market_layer.py::test_blend_season_not_used_for_itself` |
| Guardas de la prueba final | Código que toca 2024/25+ sin la vía abierta | `test_no_leakage_strict.py::test_final_test_is_guarded`, `test_prueba_final.py::test_dev_limit_closed_outside_context` |
| Protocolo de una mirada | Una fase B que quema la muestra sin dar resultado, o una segunda mirada | `test_prueba_final.py::test_json_accepts_numpy_bool`, `test_register_look_rolls_back_when_push_fails`, `test_evaluar_refuses_second_look`, `test_preflight_detects_changed_files` |
| SHA congelados | Artefactos que cambian sin que nadie lo note | `test_frozen_shas.py::test_frozen_preds_sha`, `test_frozen_params_sha` |
| Vivo = backtest | Que la ruta en vivo decida con otra regla que el backtest | `test_live.py::test_live_matches_backtest_rule`, `test_live_challenger.py::test_live_inputs_match_backtest_rule` |
| Sello | Sobrescribir un sello, o que el challenger bloquee al champion | `test_live.py::test_sealed_file_is_never_overwritten`, `test_live_challenger.py::test_failing_challenger_never_blocks_champion` |
| Redacción | Una frase pre-escrita que no cubre un desenlace | `test_dc006.py::test_sentence_cases`, `test_h2.py::test_sentence_cases` |
| Fuentes de terceros en la web | Cuotas crudas publicadas o deducibles | `test_export_paper.py::test_no_per_bet_field_reveals_odds`, `test_no_raw_odds_and_notes` |
| Web = informe | Cifras de la web que no calzan con los informes auditados | `test_web_final.py::test_final_test_matches_sources`, `test_export_replay.py::test_final_logloss_matches_report` |
| Presupuesto | Que los cron gasten más créditos que el cupo | `test_snapshot_budget_matches_workflow` (90 por semana, 415 en el peor mes) |

### 3.5 Por qué funcionó

- **Separé quién diseña, quién revisa y quién audita.** El auditor no participó en el código, y por
  eso encontró cosas que yo no veía: la fuga de pocos días, las cuotas pre tomadas en la tarde, el
  `numpy.bool` y el rezago de H1.
- **El remoto es un notario.** Con commit y push antes de correr, no puedo reescribir el diseño
  después de ver el resultado sin que se note.
- **Los resultados negativos salieron tal cual.** Las fichas 006 y 007 cerraron como "no cumple" y no
  hubo segunda versión. Eso es lo que le da valor al único positivo (Bronce).
- **El ensayo general y la auditoría previa** atraparon dos fallos que habrían quemado la prueba
  final sin entregar resultado.

---

## 4. Errores que cometí y cómo se detectaron

Para cada uno anoto qué pasó, cómo se detectó, cuánto costó y la regla para no repetirlo.

**4.1 H1-tiros sin rezago de tiros (incumplimiento abierto desde la 003).**
- *Qué pasó:* en la 003 los tiros no tenían `disponible_desde`. Lo declaré como "incumplimiento
  abierto, hay que declararlo antes de A6/A7". En la 006 puse D + 3 para DC-tiros, pero **nunca lo
  corregí en H1**, que siguió como insumo de S-log. La ficha 008 decía que los insumos eran
  "walk-forward y sin fuga", y no era del todo cierto.
- *Detección:* la auditoría posterior a la prueba final (hallazgo H1, media). Afectaba a 685 de 3.504
  partidos.
- *Costo:* el Bronce quedó "con reserva" hasta la corrida correctiva S-log-r3, que lo confirmó
  (−0,00513 [−0,00788; −0,00246]; diferencia +0,00002). Tuve suerte: si el rezago hubiera importado,
  el Bronce del declarado seguiría siendo formal pero no confirmado.
- *Regla:* un pendiente de regla 1 no es una nota en una ficha: es un test rojo o un bloqueo en el
  código. Antes de congelar, recorrer la lista de incumplimientos abiertos de todos los insumos.

**4.2 La mezcla de la 009 no identificaba w.**
- *Qué pasó:* en la primera versión, la mezcla podía ganarle al mercado solo recalibrándolo, sin que
  mi modelo aportara nada.
- *Detección:* `revisor-estadistico` **rechazó** el diseño.
- *Costo:* una vuelta de diseño, sin validación gastada. Así nacieron M0 (mercado recalibrado) y M1, y
  la condición 2b = M1 − M0.
- *Regla:* en cualquier mezcla con una referencia fuerte, comparar contra la referencia
  **recalibrada**, no contra la cruda.

**4.3 La condición 2c se agregó después de ver w < 0.**
- *Qué pasó:* en validación, w salió entre −0,10 y −0,18 en todas las temporadas. Con eso, la 2b
  podía cumplirse con mi modelo usado como señal **inversa**. Agregué la 2c (w > 0) en `744d97b`,
  después de ver la validación y antes de la prueba final.
- *Detección:* yo mismo, al leer la validación descriptiva. El revisor la aceptó porque solo puede
  convertir "Plata" en "no Plata", está fechada y coincide con la intención de A.9.
- *Costo:* una enmienda visible en el encabezado de la ficha. En el ensayo general, sin la 2c la 2b se
  habría cumplido con la señal inversa.
- *Regla:* el criterio tiene que definir el **signo** del efecto, no solo su significancia. Y si se
  enmienda, que sea solo en la dirección más estricta, fechada y antes de la mirada.

**4.4 Fallos de protocolo de la fase B que habrían quemado la muestra.**
- *Qué pasó:* B1: un `numpy.bool` rompía el JSON **después** de registrar la mirada. B2: si el push
  del registro era rechazado (los bots escriben en `main`), la mirada quedaba registrada sin evaluar.
- *Detección:* la auditoría previa dio **"no apta"** (sin fuga, pero con estos dos fallos).
- *Costo:* una vuelta más de código, tests nuevos (`tests/test_prueba_final.py`) y repetir el ensayo
  (`78a4a6b`). Si no lo detecto, gasto la única mirada sin resultado.
- *Regla:* el protocolo de una sola mirada se prueba como código: ensayo con la vía cerrada, tests de
  reintento y reversión, y `preflight` antes de registrar.

**4.5 Una frase que dependía de la semilla (006).**
- *Qué pasó:* el extremo superior del IC por fecha quedó en −0,00001. Con 200 semillas, quedaba bajo
  cero en el 45,5 % (frase 4) y sobre cero en el 54,5 % (frase 5). Además el informe imprimía
  "−0,0000".
- *Detección:* la auditoría (diagnóstico posterior, no pre-registrado).
- *Costo:* poco, porque "no cumple" no dependía de la semilla. Sí tuve que citar los IC con 5
  decimales.
- *Regla:* reportar el error de Monte Carlo del extremo del IC cuando quede cerca del cero, y elegir
  los decimales según la escala del efecto.

**4.6 Redondeos: −0,0052 contra −0,0051.**
- *Qué pasó:* la frase pública decía "Δ = −0,0052". El valor exacto es −0,0051481…; redondeé a 4
  decimales el −0,00515 ya redondeado (doble redondeo).
- *Detección:* la revisión general de consistencia (`e0ffd7a`, 24 puntos corregidos entre documentos).
- *Regla:* redondear siempre desde el valor completo del JSON, nunca desde una cifra ya redondeada.

**4.7 Unidad de la brecha: 0,0153 contra 1,53 %.**
- *Qué pasó:* `resultado.json` guarda `brecha_cierre` = 0,0153 como fracción relativa, y las
  fichas dicen 1,53 %. La portada publicada mostró "log-loss 0,0153 peor que el cierre", como si
  fuera una diferencia absoluta, que en realidad es 0,0148. Estuvo en línea hasta la auditoría
  final.
- *Detección:* la auditoría final de lo **publicado** (HTML, no solo JSON), que comparó cada número
  visible con su fuente.
- *Regla:* cada campo numérico exportado lleva su unidad en el nombre o en el contrato.

**4.8 Cuotas crudas deducibles en la web.**
- *Qué pasó:* el saldo de papel publicaba el beneficio por apuesta. Con stake 1, eso revela la cuota
  cruda de Football-Data, que no puedo redistribuir.
- *Detección:* la auditoría de la web (`b3e7814`: "sin cuotas ni beneficio por apuesta").
- *Regla:* un test que verifique que ningún campo exportado permite reconstruir datos de terceros
  (`test_no_per_bet_field_reveals_odds`).

**4.9 Los términos de Football-Data prohíben la automatización y los descubrí tarde.**
- *Qué pasó:* descargué Football-Data desde la sesión 1 (con caché y pausas de 2 s) y diseñé el vivo
  suponiendo que podía refrescarlo. Recién el 13/12 leí los términos: uso de particulares y **exclusión
  de bots, scrapers e IA automatizada**.
- *Detección:* la revisión de fuentes de la sesión 4 (`b30f9bd`).
- *Costo:* rediseñar el vivo sin descargas automáticas (`b29828d`). El refresco es manual y local, los
  `scores` de The Odds API no traen tiros y la web no publica cuotas crudas.
- *Regla:* leer y anotar los términos de cada fuente **el día 1**, antes de escribir el ingestor.

**4.10 Los cron de GitHub llegan atrasados.**
- *Qué pasó:* los workflows programados a la hora en punto llegaban con horas de atraso, y `predict`
  rechaza decisiones de más de un día de antigüedad.
- *Detección:* la verificación de preparación del vivo.
- *Costo:* mover `predict` a las 12:07 UTC y `settle` a las 05:17 UTC; hacer que `predict` complete la
  historia con `scores` antes de sellar; umbral de 36 h. `odds-snapshot` también pasó a `:03`, y la
  tabla de `operacion_vivo.md` quedó corregida (al cerrar la retrospectiva).
- *Regla:* cron fuera de la hora en punto, y ningún paso crítico que dependa de que otro cron haya
  corrido a tiempo.

**4.11 El orden de commits 007/008.**
- *Qué pasó:* el congelado de la 008 (`744d97b`) se subió antes que el resultado escrito de la 007
  (`d9fce17`), aunque la 008 decía "no se corre hasta cerrar la 007". El orden de **ejecución** sí se
  respetó: `h2_validacion.md` a las 10:29:26 y `stack_seleccion.json` a las 10:30:22.
- *Detección:* la revisión final antes de la mirada. Quedó declarado en la 008.
- *Regla:* cuando un experimento depende de otro, primero se sube el **resultado escrito** del que
  manda.

**4.12 La sesión abierta en la carpeta equivocada.**
- *Qué pasó:* abrí la sesión 4 en `D:\MPRED` y no en `futbol-prediccion`, así que no cargaron los
  subagentes del proyecto (`.claude/agents/`). Los usé como agentes generales con su misma definición.
- *Detección:* al intentar invocarlos.
- *Regla:* abrir Claude Code dentro del repo. Antes de la primera tarea, comprobar que los subagentes
  y las skills del proyecto aparecen.

**4.13 Agentes que se reactivaban solos.**
- *Qué pasó:* en la sesión 4, el agente de la ingesta de Transfermarkt, ya terminado, se reactivó
  varias veces: repitió su informe y volvió a correr la ingesta sobre `data/interim/tm_*`.
- *Detección:* los informes duplicados. Verifiqué que las variables H2 salieran idénticas con los
  datos regenerados, y lo detuve con `TaskStop`.
- *Costo:* atención y un riesgo de pisar datos, sin daño.
- *Regla:* un agente que se repite se detiene de inmediato, y después se verifica que no haya
  cambiado datos. Las incidencias del proceso también van a la bitácora.

**4.14 La reescritura de la historia para quitar el coautor.**
- *Qué pasó:* reescribí `main` para quitar la línea "Co-Authored-By" de los mensajes. Cambiaron todos
  los hashes, y eran justamente la prueba del orden del pre-registro.
- *Mitigación:* verifiqué que árboles y fechas quedaran idénticos y actualicé las referencias con
  `docs/equivalencias_commits.md`. Las horas de push originales quedan en esa tabla y en la historia
  previa de GitHub, que puede desaparecer.
- *Inconsistencia:* la bitácora dice "53 commits" y la tabla tiene 62 filas.
- *Costo:* parte de la prueba externa del orden queda ahora en un documento mío y no en el servidor.
- *Regla:* decidir la política de mensajes (coautor sí o no) **antes del primer commit**. Una
  historia que sirve de notario no se reescribe.

**4.15 Tests que fallaban en CI sin datos.**
- *Qué pasó:* varios tests leían `data/`, que no se versiona (datos crudos fuera del repo), así que la
  CI no podía quedar en verde.
- *Detección:* la limpieza final. Se corrigió con guardas en 3 tests (`221c502`), y los tests con
  datos se saltan si no existen.
- *Regla:* diseñar desde el inicio dos niveles de tests: los que corren sin datos (lógica, mutantes
  sintéticos, contratos) y los que exigen datos (con `skip` explícito).

**4.16 La ventaja estaba en los ascendidos.**
- *Qué pasó:* el criterio de la 003 se cumplió, pero el 93 % de la ganancia estaba en el 26 % de
  partidos con un recién ascendido. El baseline estaba mal ajustado: tenía ventana de 3 años y no
  encogía a los ascendidos.
- *Detección:* los análisis exploratorios de la 003 y la variante del auditor en la 004.
- *Costo:* dos fichas más (004 y 005) para tener un baseline honesto. Gasté miradas a validación en
  variantes post hoc del auditor, y por eso la 005 no es ciega.
- *Regla:* **ajustar el baseline con el mismo trato que el modelo propio** (mismos grados de libertad
  y misma ventana de ajuste) antes de comparar. Y desglosar siempre por subgrupos estructurales.

**4.17 Expectativas que fallaron.**
- En la 009 esperaba w ≈ +0,05 a +0,20 y salió entre −0,10 y −0,18. No reescribí "Qué espero".
- En la 006 esperaba −0,0014 a −0,0019 en validación y salió −0,0005.
- En la 008 esperaba "no alcanza Bronce" y lo alcanzó con −0,00515. El auditor explicó que la prueba
  se parece a 2018 y 2023, mientras que la validación incluía la pandemia.
- *Regla:* dejar escrita la expectativa y contrastarla siempre. Mis expectativas sobre efectos
  pequeños fueron sistemáticamente optimistas.

**4.18 Errores menores repetidos.**
- Constantes no declaradas: `P0_NEW` en H1, optimizador y valores iniciales.
- `tol` = 1e-4 por defecto en `LogisticRegression`.
- Una tolerancia de desempate (1e-6) más fina que el ruido del optimizador (2e-6).
- Tests que generaban predicciones de validación con variantes no congeladas (005).
- La 012 prometía S-log-r3 "al lado" y no se calculó.

Ninguno cambió un veredicto, pero todos son del tipo "lo que no está en la ficha, lo decide el
código por mí".

---

## 5. Lo que funcionó y lo que no

**Repetiría:**
- Fichas con commit y push antes del código, y redacciones pre-escritas para todos los desenlaces.
- Revisor y auditor como subagentes independientes con el modelo caro. Fueron los que más errores
  encontraron.
- Prueba final en dos fases, con registro de la mirada antes de las métricas, ensayo general y
  `preflight`.
- Baselines congelados con SHA-256 y un test que los verifica.
- Compuerta en ajuste y potencia antes de cruzar. Sirvieron para leer los negativos con calma.
- Publicar los negativos (006, 007) tal cual y sin segunda versión.
- Corregir el plan cuando los datos lo desmentían (regla 6), siempre anotado en la bitácora.
- Champion y challenger en vivo con sellos separados: un fallo del challenger nunca bloquea al
  champion.

**No repetiría:**
- Dejar incumplimientos "abiertos" en prosa (4.1).
- Empezar con un baseline débil (Dixon-Coles con hiperparámetros a priori) y descubrirlo después de
  "ganarle" (4.16).
- Leer los términos de las fuentes tarde (4.9).
- Reescribir una historia de git que es prueba (4.14).
- Comprimir A5, A6, la prueba final, A7, la 012 y la web en una sola sesión (la 4). Funcionó, pero
  dejó muchos detalles para la revisión de consistencia (24 puntos) y para el final.
- Gastar miradas a validación en análisis post hoc del auditor sin código en el repo (004).

---

## 6. Lecciones transferibles al proyecto de energía

1. **Verificar los términos de cada fuente el día 1** (Coordinador, clima, calendario): uso
   permitido, automatización, redistribución. Anotarlo en `docs/fuentes.md` antes de escribir el
   ingestor y decidir desde ahí qué puede correr en GitHub Actions.
2. **Definir `disponible_desde` para TODA variable antes del primer modelo**, incluidas las que
   parecen inocentes (aquí, los tiros). En energía, la "compuerta" de información del Coordinador
   (B.1.2) y el clima **pronosticado** (no el observado) son el equivalente.
3. **Ningún incumplimiento de la regla 1 queda en prosa**: es un test que falla o un `raise` en el
   código, hasta que se cierra.
4. **Test de SHA congelados desde el inicio**: cada baseline y cada predicción congelada con su hash
   en la ficha y verificada por `pytest`.
5. **Baselines honestos primero.** El pronóstico oficial es el rival, pero los baselines estadísticos
   (naive estacional, regresión con temperatura) deben tener el mismo trato de ajuste que mi modelo.
   Ajustarlos en la misma ventana y con los mismos grados de libertad antes de comparar.
6. **Protocolo de dos fases para cualquier muestra que se mira una vez**: fase A sin métricas →
   registrar la mirada y subirla → fase B. Con ensayo general con la vía cerrada, `preflight`, una
   guarda central tipo `dev_limit()` y tests de reintento y reversión del registro.
7. **Pedirle al auditor que reproduzca de forma independiente** (reimplementación ingenua, mutantes
   propios, otra semilla), no que lea mi código. Y que no corra variantes en validación sin ficha.
8. **Redacciones pre-escritas que cubran todos los desenlaces**, incluidos los casos límite (IC en un
   solo esquema, signos opuestos, N = 0, extremo del IC pegado al cero). Con un test de la función de
   redacción.
9. **El criterio define el signo**, no solo la significancia (la lección de la 2c). Y una mezcla con
   el oficial se compara contra el oficial **recalibrado**.
10. **Bootstrap por bloques** acordes a la dependencia (en energía: día, semana, mes), con B y semilla
    fijos y el error de Monte Carlo informado cuando el extremo del IC esté cerca del cero.
11. **CI sin datos con guardas desde el inicio**: dos niveles de tests, los que no necesitan `data/` y
    los que la exigen con `skip`.
12. **Cron fuera de la hora en punto**, y que cada paso crítico complete lo que necesita (por ejemplo,
    traer los datos) en vez de depender de que otro cron haya corrido.
13. **Exportes web sin datos crudos de terceros**, ni campos que permitan reconstruirlos, verificado
    por test. Unidades explícitas en cada campo (0,0153 frente a 1,53 %).
14. **Redondear desde el valor completo** y pasar una revisión de consistencia de cifras entre
    documentos antes de publicar.
15. **Subagentes con archivos propios y sin git; la sesión principal hace los commits** después de
    verificar. Alcance cerrado por subagente y entrega única.
16. **Abrir la sesión dentro del repo** y comprobar que cargan los subagentes y skills del proyecto.
17. **Política de git decidida antes del primer commit** (mensajes, coautoría). No reescribir la
    historia que sirve de notario.
18. **Escribir y contrastar las expectativas**: mis expectativas sobre efectos pequeños fueron
    optimistas. Calcular la potencia antes de diseñar el criterio, no después.
19. **Desglosar por subgrupos estructurales desde el principio**: aquí fueron ascendidos y pandemia; en
    energía serán feriados, olas de frío o calor, cambio de hora y mediodía solar.
20. **Una sesión por fase grande.** Si se juntan muchas, anotar las incidencias del proceso en la
    bitácora en el momento, no al final.

---

## 7. Números finales

| Qué | Cifra | Fuente |
|---|---|---|
| Validación, n | 8.954 partidos (2019/20–2023/24) | 003, 005 |
| DC-005, log-loss en validación | 0,98835 | 005 |
| H1-tiros − Dixon-Coles (validación) | −0,00363 [−0,00553; −0,00181] | 003 |
| H1-tiros − DC-justo (validación) | −0,00245 [−0,00392; −0,00083] | 004 |
| H1-tiros − DC-005 (validación) | −0,00020 [−0,00169; +0,00141] | 005 |
| DC-tiros − DC-005 (validación) | −0,00054 [−0,00106; −0,00001]; liga × temporada [−0,00110; +0,00002] | 006 |
| P-log − C-log (H2, validación) | −0,00053 [−0,00162; +0,00060] | 007 |
| S-log, log-loss en validación | 0,98699 | 008 |
| S-log − DC-005 (validación) | −0,00136 [−0,00333; +0,00063] | 008 |
| w de M1 en validación | −0,10 a −0,18 | 009 |
| Prueba final, n | 3.504 (1.752 por temporada), 113 bloques | 008 |
| **S-log − DC-005 (prueba final)** | **−0,00515 [−0,00789; −0,00245]** | 008, `informe.md` |
| S-log-r3 − DC-005 (correctiva) | −0,00513 [−0,00788; −0,00246] | 008 |
| S-log-r3 − S-log | +0,00002 [−0,00003; +0,00007] | 008 |
| Brecha con el cierre (Plata, cond. 1) | 1,53 % [0,96; 2,07] | 009 |
| M1 − M0 (Plata, 2b) | −0,00050 [−0,00125; +0,00027] | 009 |
| w en la prueba | −0,185 (2024/25) · −0,201 (2025/26) | 009 |
| Oro: apuestas y CLV | 20 · −7,39 % [−11,03; −4,01] | 009 |
| S-log − DC-005, promedio 2017–2023 | −0,0020 [−0,0037; −0,0002] | 008 |
| Muestra 2026/27, n | 657 | 012 |
| S-log − cierre de las casas (2026/27) | +0,00806 [−0,00142; +0,01718] | 012 |
| S-log − DC-005 (2026/27) | −0,00603 [−0,01349; +0,00036] | 012 |
| Presupuesto de The Odds API | ≈ 495 de 500 créditos en el peor mes | `operacion_vivo.md` |

**Fichas:**
- [001 Eficiencia del mercado](experimentos/001-eficiencia-mercado.md)
- [002 H4, coherencia AH](experimentos/002-h4-coherencia-ah.md)
- [003 H1, estados](experimentos/003-h1-estados.md)
- [004 Dixon-Coles justo](experimentos/004-dixon-coles-justo.md)
- [005 Baseline DC-005](experimentos/005-baseline-dc-congelado.md)
- [006 Tiros en Dixon-Coles](experimentos/006-tiros-en-dixon-coles.md)
- [007 H2, jugadores](experimentos/007-h2-jugadores.md)
- [008 Combinador y modelo puro](experimentos/008-combinador-modelo-puro.md)
- [009 Capa de mercado, Plata y Oro](experimentos/009-capa-mercado-plata-oro.md)
- [010 A8, noticias](experimentos/010-a8-capa-noticias.md)
- [011 A9, segundas divisiones](experimentos/011-a9-segundas-divisiones.md)
- [012 Muestra 2026/27](experimentos/012-muestra-nueva-2026-27.md)

**Informes:**
- [Prueba final](../reports/prueba_final/informe.md)
- [Muestra 2026/27](../reports/muestra_2627/informe.md)
