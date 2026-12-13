# Operación en vivo (fase A7)

## Qué corre solo y qué corro yo a mano

| Paso | Quién | Comando | Toca la red |
|---|---|---|---|
| Snapshots de cuotas | workflow `odds-snapshot` | `python -m futbol.live.odds_snapshot` | The Odds API (odds) |
| Liquidación e historia (diaria, 07:00 UTC) | workflow `settle` | `python -m futbol.live.settle --scores` | The Odds API (scores) |
| Predicción sellada (martes y viernes 12:00 UTC) | workflow `predict` | `python -m futbol.live.predict` | no |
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
  para 2024/25 y 2025/26.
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
