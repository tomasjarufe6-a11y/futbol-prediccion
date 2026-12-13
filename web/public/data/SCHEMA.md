# Contrato de datos de la web (`web/public/data/`)

Estos JSON los genero con `python -m futbol.export.web_data` (lo corren los workflows `predict` y
`settle`). La web solo lee estos archivos. Reglas que respeto al generarlos:

- Solo publico predicciones, métricas y agregados propios. Nunca CSV ni filas crudas de
  Football-Data, ni cuotas crudas de The Odds API.
- La parte de validación sale **solo** de informes ya auditados en `reports/`. El exportador no
  calcula métricas nuevas de validación.
- Nada de la prueba final (2024/25 y 2025/26).
- Probabilidades con 6 decimales. Fechas en ISO 8601 UTC. `h`/`d`/`a` = local / empate / visita.
- `null` significa "no hay dato" (por ejemplo, sin cuota de mercado para ese partido).

## `upcoming.json`: la última ventana sellada

Solo sale de un sello real (nunca de un ensayo). Si todavía no hay ninguno:

```json
{"generated_utc": "…", "status": "sin_sello", "decision_utc": null, "window_end_utc": null,
 "model_version": null, "commit": null, "commit_url": null, "dry_run": false, "matches": []}
```

Con sello:

```json
{
 "generated_utc": "2026-12-18T12:03:10+00:00",
 "status": "sellado",
 "decision_utc": "2026-12-18T12:00:00+00:00",
 "window_end_utc": "2026-12-22T12:00:00+00:00",
 "model_version": "dc005+b667cdc51f",
 "commit": "3f2a…",
 "commit_url": "https://github.com/tomasjarufe6-a11y/futbol-prediccion/commit/3f2a…",
 "dry_run": false,
 "matches": [
  {
   "match_id": "I1_2026_20261218_Frosinone_Lazio",
   "league": "I1",
   "kickoff_utc": "2026-12-18T17:30:00+00:00",
   "home": "Frosinone", "away": "Lazio",
   "p_model":  {"h": 0.305151, "d": 0.22707, "a": 0.467779},
   "p_market": {"h": 0.347663, "d": 0.253967, "a": 0.39837},
   "market_source": "pinnacle",
   "market_snapshot_utc": "2026-12-18T16:00:00+00:00",
   "fair_odds": {"h": 3.277063, "d": 4.403929, "a": 2.137763},
   "lambda_home": 1.4505, "lambda_away": 1.838,
   "diff": {"h": -0.042512, "d": -0.026897, "a": 0.069409}
  }
 ]
}
```

- `p_model`: probabilidades del modelo champion, que viene de `live.registry` y queda identificado
  por `model_version` (nombre + hash de sus parámetros congelados).
- `fair_odds` = 1 / `p_model`: la cuota justa según mi modelo, sin margen.
- `lambda_home`, `lambda_away`: goles esperados de cada equipo.
- `p_market`: el mercado sin margen (método de Shin). Uso el snapshot "decision" de ese día
  (16:00 UTC) si ya existe; si no, el del sello. `market_source` dice qué precio usé:
  `pinnacle`, `betfair_ex_eu` o `avg_N` (promedio de N casas). El modelo **no** usa el mercado.
- `diff` = `p_model` − `p_market`, o `null` si no hay mercado.
- `commit`: el commit que selló el archivo. Si no se encuentra, uso el commit del código
  (`GITHUB_SHA`).
- `status`: `sellado` o `sin_sello`. `dry_run` siempre es `false`: un ensayo local nunca llega a
  `upcoming.json` ni a `record.json`.
- Antes de exportar, verifico que cada `predictions/AAAA-MM-DD.json` sea idéntico al contenido del
  commit que lo agregó (`git show`). Si difiere, la exportación falla.

## `record.json`: el registro sellado

Es una lista con un elemento por partido predicho, pendiente o liquidado:

```json
[
 {
  "match_id": "E0_2026_20261219_Arsenal_Chelsea",
  "league": "E0", "kickoff_utc": "2026-12-19T15:00:00+00:00",
  "home": "Arsenal", "away": "Chelsea",
  "decision_utc": "2026-12-18T12:00:00+00:00",
  "model_version": "dc005+b667cdc51f",
  "sealed_file": "predictions/2026-12-18.json",
  "commit": "3f2a…", "commit_kind": "seal",
  "commit_url": "https://github.com/tomasjarufe6-a11y/futbol-prediccion/commit/3f2a…",
  "dry_run": false,
  "status": "settled",
  "result": {"home_goals": 2, "away_goals": 0, "outcome": "H"},
  "p_model": {"h": 0.5, "d": 0.3, "a": 0.2},
  "p_market_pre": {"h": 0.45, "d": 0.3, "a": 0.25},
  "p_market_pre_source": "pinnacle",
  "p_market_pre_snapshot_utc": "2026-12-17T18:00:00+00:00",
  "p_market_close": {"h": 0.47, "d": 0.29, "a": 0.24},
  "close_source": "pinnacle",
  "close_snapshot_utc": "2026-12-19T13:00:00+00:00",
  "close_minutes_before": 120,
  "logloss": 0.693147, "rps": 0.145,
  "logloss_market_close": 0.755023, "rps_market_close": 0.16405,
  "clv": null
 }
]
```

- `status` puede valer:
  - `pending`: el partido aún no tiene resultado;
  - `settled`: ya está liquidado;
  - `no_result`: pasaron más de 10 días sin resultado (por ejemplo, un partido aplazado) y queda
    fuera de las métricas.
- `commit_kind` dice qué commit enlaza `commit_url`: `seal` es el commit que agregó el archivo y
  `code` es el commit del código cuando no se encontró el del sello.
- `p_market_pre`: el mercado **del sello**: el último snapshot de mi recolector tomado antes de
  sellar, es decir, antes de las 12:00 UTC del día de la decisión (puede ser de días antes).
  `p_market_pre_snapshot_utc` dice a qué hora se tomó y `p_market_pre_source` qué precio se usó.
  No es el "pre" de Football-Data ni el snapshot "decision" de las 16:00 UTC que muestra
  `upcoming.json`.
- `p_market_close`: el cierre propio, es decir, el último snapshot de mi recolector antes del
  inicio (A.7, punto 4), con la jerarquía Pinnacle → Betfair Exchange → promedio. No es el cierre
  real del mercado: `close_snapshot_utc` dice cuándo se tomó y `close_minutes_before`, cuántos
  minutos antes del inicio (con el calendario actual, de minutos a ≈ 20 horas).
- `clv`: por ahora siempre es `null`. La regla de apuesta todavía no existe. Hay un placeholder
  desactivado en `live/settle.py` (`PAPER_CLV_ENABLED = False`).

## `metrics.json`

```json
{
 "generated_utc": "…",
 "live": {
  "n": 120, "n_with_market": 118,
  "logloss_model": 0.99, "rps_model": 0.201,
  "logloss_model_same_matches": 0.99, "rps_model_same_matches": 0.201,
  "logloss_market": 0.97, "rps_market": 0.196,
  "market": "cierre propio (…)",
  "by_date": [{"decision_utc": "2026-12-18T12:00:00+00:00", "n": 39, "…": "…"}]
 },
 "validation": {
  "period": "2019/20–2023/24", "n": 8954, "note": "…", "sources": ["reports/…"],
  "models": [{"model": "dc005", "logloss": 0.98835, "rps": 0.20118}, "…"],
  "comparisons": {
   "dc005": [{"comparación": "log-loss dc005 − dc_justo", "delta": -0.00225, "ic_95": "[…]"}],
   "h1_vs_dc005_dependence": ["…"],
   "dc006_criterion": [{"comparacion": "dc006 − dc005", "medida": "Δ log-loss, …", "delta": -0.00054, "ic_95": "[…]"}],
   "h1": [{"modelo": "h1_tiros", "contra": "dixon_coles", "dlogloss": -0.00363, "…": "…"}]
  },
  "h1_by_league": [{"grupo": "D1", "catboost_pi": 0.996, "…": "…"}],
  "h1_by_season": [{"grupo": 2019, "…": "…"}],
  "market_a3": {
   "period": "2012/13–2023/24 (…)",
   "devig_methods": [{"casa": "ps", "momento": "close", "metodo": "shin", "log_loss": 0.96281, "…": "…"}],
   "flb_slope": [{"casa": "ps", "momento": "close", "metodo": "shin", "pendiente": 1.0247, "ic": "[0.995, 1.054]"}],
   "flb_roi_by_odds": [{"casa": "ps", "momento": "close", "rango_cuota": "[1.0, 1.5)", "roi": 0.0011, "…": "…"}],
   "pre_vs_close": [{"casa": "ps", "ll_pre": 0.96562, "ll_cierre": 0.962964, "ic": "[…]", "…": "…"}]
  }
 }
}
```

- `live` sale de los partidos liquidados que no son ensayo. `logloss_market` y `rps_market` usan
  el cierre propio y se calculan solo sobre los `n_with_market` partidos que tienen cierre. Para
  comparar en los mismos partidos, uso `*_model_same_matches`.
- `live.challenger` (A.8): las mismas métricas que `live` (`n`, `n_with_market`, `logloss_model`,
  `rps_model`, `*_same_matches`, `logloss_market`, `rps_market`, `market`, `by_date`), calculadas
  igual pero para el challenger (S-log) sellado en `predictions/challenger/AAAA-MM-DD.json` y
  liquidado en `predictions/settled/challenger/`. Agrega `model` (o `null` si todavía no hay
  sellos), `model_versions` (lista), `n_sealed` (sellos reales) y `n_errors` (sellos con
  `status: "error"`, sin partidos). El challenger nunca entra a `upcoming.json` ni a
  `record.json`; sus sellos se verifican contra su commit igual que los del champion.

  ```json
  "challenger": {"model": "s_log", "model_versions": ["s_log+64cb9ad7af"], "n_sealed": 2,
                 "n_errors": 0, "n": 75, "n_with_market": 75, "logloss_model": 0.98, "…": "…",
                 "by_date": ["…"]}
  ```
- `validation.models[]` agrega a cada modelo `ficha` (número de la ficha de
  `docs/experimentos/`, o `null`) y `cumple_criterio` (`true`/`false` según el criterio
  pre-registrado de esa ficha; `null` si la ficha no tiene criterio sobre ese modelo, como los
  baselines y el mercado). Ejemplo: `{"model": "dc006", "ficha": "006", "cumple_criterio": false}`.
- `validation` es una copia de las tablas de los informes. Las claves de cada fila son las
  columnas del informe de origen, que están en español. Los intervalos (`ic`, `ic_95`) son texto.

## `experiments.json`

```json
[
 {"number": "006", "title": "Tiros en Dixon-Coles (DC-tiros)",
  "status": "cerrada (no cumple el criterio)",
  "result": "En validación, el IC de bloques de fecha excluye el cero y el de liga × temporada no (…); no cumple el criterio y no se distingue de forma robusta. …",
  "result_from": null,
  "file": "docs/experimentos/006-tiros-en-dixon-coles.md"}
]
```

- `status`: el texto de la línea "- Estado:" de la ficha.
- `result`: `"en curso"` si la ficha está abierta. Si no, la última "Frase" vigente (frase pública
  o regla pre-escrita). Si la frase fue reemplazada por otra ficha ("Nota posterior … queda
  reemplazada", "reemplaza a la de la ficha N", "la ficha N los reemplaza"), uso la de la ficha
  que manda y la anoto en `result_from` (p. ej. la 003 → 004 → 005). Sin "Frase", la primera
  oración de la última sección "Decisión".
