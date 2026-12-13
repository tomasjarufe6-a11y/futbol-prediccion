# Contrato de `web/public/data/replay/` (Máquina del tiempo)

Generado por `python -m futbol.export.replay`. Temporadas 2019/20 a 2025/26 (`season` = año de
inicio, 2019..2025). 2026/27 no entra. Solo predicciones propias, probabilidades sin margen y
resultados; sin filas crudas de Football-Data. Probabilidades y medias a 4 decimales; los campos
`logloss_sum` llevan 8 decimales (sumas exactas para reagregar).

Walk-forward: la predicción de un partido usa solo información anterior a su fecha de decisión
(`matchweek_block`). Muestra, igual que los informes: partidos con cierre; en validación además con mercado pre
(excluye Torino-Fiorentina, 2022-01-10). En prueba final el pre puede faltar.

**Reserva** (campo `reserva` en `index.json` y en cada `{season}.json`; generado desde
`reports/prueba_final/resultado.json` y `correctiva_r3.json`): "En la prueba final (2024/25–2025/26), el insumo H1-tiros del modelo usaba tiros sin el rezago de publicación de 3 días (685 de 3.504 partidos). La versión corregida da lo mismo (Δ contra DC-005 −0,00513 en vez de −0,00515)."

`nota_roles` (en `index.json`): "2019/20–2023/24: validación, donde se eligió el modelo (cifras
optimistas). 2024/25–2025/26: prueba final, una sola mirada (ver reserva)."

Mercado pre: el mercado pre se toma unas 6 horas después de la decisión del modelo (viernes o martes en la tarde). `logloss.pre` se calcula solo con partidos `pre_odds_usable` (que empiezan
después de esa toma); `n_pre` cuenta exactamente esos partidos.

Roles: 2019-2023 = "validación (aquí se eligió el modelo)"; 2024-2025 = "prueba final (una sola
mirada)". Series: `model` = S-log puro, `dc005` = DC-005, `pre` = mercado pre (promedio, Shin),
`close` = cierre (`p_ref_close`).

## `index.json`
```json
{"schema_version":1,
 "reserva":"En la prueba final …","nota_roles":"2019/20–2023/24: …",
 "leagues":[{"code":"E0","name":"Premier League"}, ...],
 "models":{"model":"S-log (...)","dc005":"...","pre":"...","close":"..."},
 "seasons":[{"season":2024,"label":"2024/25","role":"prueba final (una sola mirada)",
   "file":"2024.json","summary":<Resumen>,
   "dates":[{"date":"2024-08-16","leagues":["F1"], ...<Resumen>}]}]}
```

## `<Resumen>`
```json
{"n":10,
 "logloss":{"model":0.9712,"dc005":0.9801,"pre":0.9650,"close":0.9602},
 "logloss_sum":{"model":9.71234567,"dc005":...,"pre":...,"close":...},
 "n_pre":10,
 "hits":{"model":5,"close":6}}
```
`logloss.pre` es `null` si ningún partido tiene pre usable; `n_pre` = partidos con mercado pre
usable (`pre_odds_usable`); la media y `logloss_sum.pre` se calculan solo sobre ellos.

## `{season}.json`
```json
{"season":2024,"label":"2024/25","role":"prueba final (una sola mirada)",
 "reserva":"En la prueba final …",
 "summary":<Resumen>,
 "cumulative":{"all":{"dates":["2024-08-16",...],"n":[10,...],
                      "model":[0.97,...],"dc005":[...],"close":[...]},
               "E0":{...}, "SP1":{...}, ...},
 "dates":[{"date":"2024-08-16", ...<Resumen>,
   "leagues":{"F1":<Resumen>},
   "matches":[{"league":"F1","date":"2024-08-16","home":"Monaco","away":"Le Havre",
               "score":"2-1","result":"H",
               "p_model":[0.6012,0.2301,0.1687],"p_dc005":[0.58,0.24,0.18],
               "p_close":[0.6100,0.2200,0.1700]}]}]}
```
Probabilidades en orden [local, empate, visita]; `result` en {H,D,A}. `cumulative.*` es el
log-loss medio acumulado desde la primera fecha de la temporada hasta cada fecha (inclusive).
