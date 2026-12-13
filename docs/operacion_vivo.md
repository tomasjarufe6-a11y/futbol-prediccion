# Operación en vivo (fase A7)

## Qué corre solo y qué corro yo a mano

| Paso | Quién | Comando | Toca la red |
|---|---|---|---|
| Snapshots de cuotas | workflow `odds-snapshot` | `python -m futbol.live.odds_snapshot` | The Odds API (odds) |
| Liquidación e historia (diaria, 07:00 UTC) | workflow `settle` | `python -m futbol.live.settle --scores` | The Odds API (scores) |
| Predicción sellada (martes y viernes 12:00 UTC) | workflow `predict` | `python -m futbol.live.predict --no-challenger` | no |
| Sello del challenger S-log (después del champion) | workflow `predict` | `python -m futbol.live.predict --challenger-only` | no |
| Datos de la web | `predict` y `settle` | `python -m futbol.export.web_data` | no |
| **Refresco de Football-Data** | **yo, en local, a mano** | `make data` y luego `python -m futbol.live.history export` | football-data.co.uk |

**Ningún job automático descarga de football-data.co.uk.** Sus términos excluyen bots, scrapers e
IA automatizada. Para uso personal, refresco a mano y en local:

1. `make data`: la temporada en curso se descarga como máximo una vez por semana (caché).
2. `uv run python -m futbol.live.history export`: deja `data/raw/live/live_history.parquet` con
   solo resultados y tiros (match_id, liga, temporada, fecha, equipos, goles y tiros), sin cuotas.
   Si Football-Data todavía no trae algún resultado que llegó por `scores`, lo conserva.
3. Copio ese archivo al repo privado de datos, en `live/live_history.parquet`, y hago push.
   Antes hago pull, porque `settle` también escribe ahí.

## Arranque (una sola vez)

1. **Repo privado de datos** (p. ej. `usuario/futbol-datos`), vacío, con dos carpetas:
   `live/` y `odds_snapshots/`.
2. **Historia inicial:** en local, `make data` y `uv run python -m futbol.live.history export`.
   Copio `data/raw/live/live_history.parquet` a `live/live_history.parquet` del repo privado,
   commit y push. Sin ese archivo, `predict` y `settle` fallan con un error que lo dice.
3. **Deploy key:** genero un par `ssh-keygen -t ed25519 -f futbol_datos -N ""`. La pública va al
   repo privado (Settings → Deploy keys, **con escritura**). La privada va como secret del repo
   público.
4. **Secrets y variables del repo público** (Settings → Secrets and variables → Actions):
   - `DATA_REPO_KEY` (secret): la deploy key privada. La usan los tres workflows.
   - `ODDS_API_KEY` (secret): la clave de The Odds API. La usan `odds-snapshot` y `settle`.
   - `DATA_REPO` (variable): `usuario/futbol-datos`.
   - `ODDS_API_RESET_DAY` (variable opcional, la usa `settle`): día del mes (1–28) en que se
     reinicia el cupo; 1 por defecto. Lo verifico en el panel de The Odds API.
5. **Permisos:** Settings → Actions → General → Workflow permissions: "Read and write". `predict`
   y `settle` piden `contents: write` (commitean `predictions/` y la web); `odds-snapshot` solo
   `contents: read` (escribe en el repo privado con la deploy key).
6. **Primer `workflow_dispatch`, en este orden:**
   1. `odds-snapshot` con `mode = decision`: comprueba la clave y deja el primer snapshot en el
      repo privado (revisar que se haya hecho el commit `snapshot …`).
   2. `settle` (con `scores` marcado): comprueba la historia y la deploy key; sin sellos solo
      completa la historia.
   3. `predict` **solo dentro de las 24 h siguientes a una decisión** (martes o viernes 12:00
      UTC): fuera de esa franja rechaza la decisión (no sella ni el futuro ni el pasado). Si la
      historia está desactualizada, falla y dice qué partidos faltan: corro `settle` o refresco
      Football-Data a mano. `allow_stale_history` sella igual y lo deja registrado en el sello.
7. Ensayos locales: `uv run python -m futbol.live.predict --dry-run` escribe en una carpeta
   temporal (nunca en `predictions/`). Un ensayo nunca llega a la web: sin sello real,
   `upcoming.json` sale con `matches: []` y `status: "sin_sello"`.

## Historia al día (sin huecos)

- `settle` corre todos los días, haya o no sellos. Con `scores` completa la historia con **todos**
  los partidos terminados de las ligas que, según los snapshots, jugaron en los últimos 3 días
  (no solo los sellados). Un partido cuenta si el último snapshot de su liga antes del inicio
  todavía lo trae (los suspendidos con anticipación desaparecen y no se exigen).
- `predict` exige la historia al día: si algún partido de los snapshots con inicio anterior a
  decisión − 1 día y fecha posterior al último día de la historia de su liga no tiene resultado,
  aborta. Así un viernes exige los partidos hasta el jueves 12:00 UTC, que `settle` ya trajo esa
  mañana o la anterior.
- Si `settle` no corre más de 3 días seguidos, `scores` ya no devuelve esos partidos: hay que
  refrescar Football-Data a mano.

## Instante de decisión y fuga

- La decisión es el viernes o el martes a las 12:00 UTC anterior o igual al día del partido. Es
  la misma regla que el backtest (`features.market.decision_utc`), aplicada a la fecha local del
  Reino Unido, como hace Football-Data. La temporada sale de la fecha con la misma partición que
  la tabla maestra (incluido el final tardío de la 2019/20 por el COVID).
- `predict` exige ahora − 1 día ≤ decisión ≤ ahora: no sella una decisión futura ni reconstruye
  el pasado.
- El modelo se ajusta solo con partidos jugados de día < día de la decisión
  (`models.dc_fair.predict_live`). Lo prueban `tests/test_live.py`, con un mutante y con la
  equivalencia con el backtest.
- `predict_live` rechaza partidos de temporadas anteriores a 2026/27. El backtest sigue bloqueado
  para 2024/25 y 2025/26, salvo las aperturas explícitas y registradas: la prueba final (fichas
  008 y 009) y la muestra 2026/27 (ficha 012), cada una mirada una sola vez.
- **Horarios (13/12):** `predict` corre a las 12:07 UTC, martes y viernes, y `settle` a las 05:17 UTC
  diario. Quedan fuera de la hora en punto porque GitHub atrasa esos cron. `predict` completa antes
  la historia con `scores` (todas las ligas con resultados pendientes, clave
  `ODDS_API_KEY_SCORES`), así que no depende de que `settle` haya corrido. Pages se dispara solo con
  `gh workflow run` desde `predict` y `settle`.
- El mercado se muestra al lado y nunca entra al modelo. El "pre" del sello es el último
  snapshot tomado antes del sello (12:00 UTC); el cierre propio es el último antes del inicio.
- `web_data` verifica, antes de exportar, que cada `predictions/AAAA-MM-DD.json` es idéntico al
  contenido del commit que lo agregó (`git show`); si difiere, falla.

## Presupuesto de The Odds API (500 créditos/mes)

Costo de una corrida = ligas × regiones × mercados (5 ligas, región `eu`).

| Uso | Calendario (UTC) | Créditos por corrida | Corridas por semana | Créditos por semana |
|---|---|---|---|---|
| `odds-snapshot` decision (h2h + spreads + totals) | martes y viernes 16:00 | 15 | 2 | 30 |
| `odds-snapshot` close (h2h) | sábado y domingo 13, 15, 17 y 19 | 5 | 8 | 40 |
| `odds-snapshot` close (h2h) | lunes a jueves 18:00 | 5 | 4 | 20 |
| **Snapshots** | | | **14** | **90** |

En **31 días** son 4 semanas (360) más 3 días. El peor caso es que esos 3 días sean viernes,
sábado y domingo (15 + 8 × 5 = 55): **415 créditos**; el mejor, miércoles a viernes: 385.

| Uso | Créditos en 31 días (peor caso) |
|---|---|
| Snapshots | 415 |
| `settle` (`scores`, 2 créditos por liga con `daysFrom`, ≈ 1,5 consultas por liga y jornada: 5 ligas × 5,5 jornadas × 1,5 × 2) | ≈ 80 |
| **Total** | **≈ 495 de 500** |

**Reserva.** `settle` no consulta `scores` si después de la consulta quedarían menos de
min(60, créditos que los snapshots programados gastan hasta el próximo reinicio del cupo).

- 60 créditos ≈ 4,5 días de snapshots en el peor caso (415 / 31 ≈ 13,4 por día): si algo gastó
  de más, los próximos días de snapshots (que no se recuperan) quedan cubiertos; un resultado
  que falte se recupera refrescando Football-Data a mano.
- El tope "lo que falta hasta el reinicio" evita que una reserva fija de 60 corte `scores` en los
  últimos días de un mes normal: con 495 de 500, al final del mes quedan menos de 60 créditos
  pero alcanzan para los snapshots restantes.
- Créditos restantes conocidos: la cabecera `x-requests-remaining` del último snapshot o de la
  última consulta de `scores`.

Lo prueba `test_snapshot_budget_matches_workflow` (los cron del YAML, 90 por semana, 415 en el
peor mes y la reserva).

## Challenger S-log (A.8)

El modelo declarado de la ficha 008 (S-log) corre en vivo como **challenger**, sellado en paralelo
al champion DC-005. El sello oficial (`predictions/AAAA-MM-DD.json`, lo que muestra la web en
`upcoming.json` y `record.json`) no cambia.

**Sello.** En el workflow `predict`, primero sello y commiteo al champion
(`python -m futbol.live.predict --no-challenger`). Después, en un paso aparte con
`timeout-minutes: 15` y `continue-on-error`, `python -m futbol.live.predict --challenger-only`
sella `predictions/challenger/AAAA-MM-DD.json` con el mismo mecanismo exclusivo (modo `x`), los
mismos partidos y el mismo mercado del sello del champion. Así, ni un error ni un cuelgue del
challenger impide el sello del champion. Si el challenger falla, queda sellado el error
(`status: "error"`, sin partidos): no se reintenta para no elegir a posteriori. En local, sin
flags, `predict` sella los dos en ese orden y un fallo del challenger nunca lanza.
`settle` liquida los dos (`predictions/settled/challenger/`) y `web_data` publica las métricas del
challenger en `metrics.json` → `live.challenger`.

**Insumos en vivo** (`models/live_inputs.py`), para una decisión C, con `live_history` recortada a
partidos jugados de día < C antes de cualquier cálculo:

| Insumo | Cómo | Parámetros |
|---|---|---|
| DC-005 | `dc_fair.predict_live` | `reports/dc005_params.json` |
| DC-tiros | `fit_dc` con el término de tiros; un partido del día D aporta tiros solo si D + 3 ≤ C | `reports/dc006_params.json` |
| H1-tiros-r3 | filtro H1 con el mismo rezago de 3 días en los tiros (los goles entran con D < C) | `reports/h1_params_tiros.json`, c1 y c2 de la 006 |
| CatBoost+pi | pi-ratings (`compute_ratings`) sobre la historia; CatBoost entrenado con fecha < primera decisión del mes de C (reentreno mensual del walk-forward) | spec de `catboost_pi_fit_predict` |
| Contexto | `no_crowd` = 0; `rest_diff` del calendario (historia + fixture); `promoted_*` con la lista de la temporada | |

- Los `scores` de The Odds API no traen tiros: esos partidos aportan solo goles a DC-tiros y a
  H1-tiros-r3 (el término se omite). El sello declara `model_meta.shots_last_date` por liga y
  `shots_usable_until` (C − 3 días). Mientras no refresque Football-Data a mano, los tiros
  recientes faltan.
- Con la historia de 2023 cada insumo reproduce su versión de backtest (DC-tiros y DC-005 a
  ~1e-11, CatBoost+pi exacto, H1-tiros-r3 igual a `h1.run_filter(..., shot_lag_days=3)`); lo
  prueba `tests/test_live_challenger.py`, junto con los mutantes de fuga (cambiar o agregar
  partidos de día ≥ C no mueve nada; tiros con D + 3 > C no mueven DC-tiros ni H1-tiros-r3).

**Apilador congelado.** `python -m futbol.models.live_inputs freeze` ajustó una sola vez S-log con
`stack._fit_predict("s_log", …)` sobre las 21 589 filas 2014/15–2025/26 con resultado y los cuatro
insumos (walk-forward de desarrollo y de la prueba final, con su SHA verificado) y lo guardó en
`reports/live_slog_2026.json` (coeficientes, intercepto, media y DE de estandarización, columnas,
SHA de insumos y parámetros). En vivo solo se aplica; `model_version` = `s_log+<hash del
artefacto>`.

**Desajustes declarados.**

1. **H1-tiros:** el apilador se entrenó con H1-tiros **sin** rezago de tiros (la versión de
   desarrollo y de la prueba final); en vivo recibe **H1-tiros-r3** (con rezago de 3 días), una
   versión nueva tras la auditoría posterior a la prueba final. En 2014–2023 la diferencia media
   por partido es ≈ 2e-4 en probabilidad (máximo ≈ 0,02).
2. **Tiros ausentes:** en el entrenamiento casi todos los partidos tienen tiros; en vivo, los que
   llegan solo por `scores` no los tienen hasta el refresco manual de Football-Data.
3. **CatBoost+pi:** el walk-forward reentrena una vez al mes; en vivo se reentrena en cada corrida
   con el mismo corte (primera decisión del mes), que da el mismo ajuste si la historia anterior a
   ese corte no cambió.

Ensayo local (decisión 2026-12-11 12:00 UTC, 48 partidos): el challenger tarda ≈ 17 s (CatBoost+pi
≈ 13 s, H1 ≈ 2,5 s), muy por debajo del límite de 15 min del paso.
