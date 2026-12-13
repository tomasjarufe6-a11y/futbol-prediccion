# Operación en vivo (fase A7)

## Qué corre solo y qué corro yo a mano

| Paso | Quién | Comando | Toca la red |
|---|---|---|---|
| Snapshots de cuotas | workflow `odds-snapshot` | `python -m futbol.live.odds_snapshot` | The Odds API (odds) |
| Predicción sellada (viernes y martes 12:00 UTC) | workflow `predict` | `python -m futbol.live.predict` | no |
| Liquidación diaria (07:00 UTC) | workflow `settle` | `python -m futbol.live.settle --scores` | The Odds API (scores) |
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

Si no refresco, el vivo sigue funcionando: `settle` completa la historia con los resultados del
endpoint `scores`.

## Instante de decisión y fuga

- La decisión es el viernes o el martes a las 12:00 UTC anterior o igual al día del partido. Es
  la misma regla que el backtest (`features.market.decision_utc`), aplicada a la fecha local del
  Reino Unido, como hace Football-Data.
- El modelo se ajusta solo con partidos jugados de día < día de la decisión
  (`models.dc_fair.predict_live`). Lo prueban `tests/test_live.py`, con un mutante y con la
  equivalencia con el backtest.
- `predict_live` rechaza decisiones anteriores a ahora − 1 día y partidos de temporadas anteriores
  a 2026/27. El backtest sigue bloqueado para 2024/25 y 2025/26.
- El mercado se muestra al lado y nunca entra al modelo.

## Presupuesto de The Odds API (500 créditos/mes)

| Uso | Créditos/mes |
|---|---|
| `odds-snapshot` actual (decision 15 + close 5) | ≈ 460 |
| `settle` (`scores`, 2 créditos por liga, solo las ligas que lo necesitan) | ≈ 80 |
| **Total** | **≈ 540: no cabe** |

Propongo recortar dos horarios de "close" en `odds-snapshot.yml`:
- el de las 11 UTC del fin de semana (≈ 43 créditos/mes);
- el del viernes a las 18 UTC, que queda a 2 h del snapshot "decision" (≈ 22 créditos/mes).

Así el total queda en ≈ 475. Además, `settle` no consulta `scores` si los créditos que se saben
restantes bajan de 60.

## Secrets y variables

- `DATA_REPO_KEY` (secret): deploy key con escritura en el repo privado. `settle` hace push de
  `live/`.
- `DATA_REPO` (variable): `usuario/futbol-datos`.
- `ODDS_API_KEY` (secret): solo lo usa `settle`.
