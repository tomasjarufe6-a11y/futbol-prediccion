# Contrato de datos del Explorador de equipos (`web/public/data/teams/`)

Los genero con `python -m futbol.export.teams` (código y método en `src/futbol/export/teams.py`).
La web solo lee estos archivos. Reglas que respeto:

- Modelo: **DC-005**, el baseline congelado (ficha 005, `reports/dc005_params.json`: ξ 0,0018,
  ventana toda la historia, λ 0,5, m 16, o −0,15). En cada (liga, día de decisión) reajusto con
  los partidos jugados antes de ese día, igual que en el backtest: los a, d publicados reproducen
  exactamente las λ de `preds_dc005` (test `tests/test_export_teams.py`).
- Temporadas 2014/15 a 2025/26. Incluye 2024/25 y 2025/26 (prueba final ya mirada, ficha 008): solo
  parámetros del modelo y agregados, para el explorador. **Nada de 2026/27** (ficha 012).
- Solo parámetros propios y agregados por temporada. Nunca filas de partidos de Football-Data.
- Números redondeados a 4 decimales. Fechas `AAAA-MM-DD` (día de la decisión, UTC). `null` = no
  hay dato.

## Qué significa cada número

`log λ_local = μ + hfa + a_local − d_visita`, `log λ_visita = μ + a_visita − d_local`.

- `a`: ataque (más alto = marca más).
- `d`: defensa (más alto = **recibe menos**; ojo, no es "goles en contra").
- `net = (a + d) − media de la liga (a + d)`: fuerza neta centrada en la liga en esa fecha,
  log(goles a favor / goles en contra) esperados ante un rival medio en campo neutro. 0 = equipo
  medio; +0,3 ≈ marca 35 % más de lo que recibe. El puesto `rank` se ordena por `net`.
- `sd_*`: desviación estándar aproximada (Laplace: inversa de la Hessiana del objetivo penalizado,
  aproximación Poisson sin la corrección τ, ρ fijo). `sd_a` y `sd_d` son condicionales a μ y hfa e
  incluyen el nivel común de a y d que solo fija el prior (por eso son anchas); `sd_net` es la
  banda informativa: es invariante a esos desplazamientos. Banda sugerida: `net ± 1,96·sd_net`.

## `index.json`

```json
{
 "generated_utc": "2026-12-13T15:04:33+00:00",
 "model": {"name": "DC-005", "ficha": "005",
           "params": {"xi": 0.0018, "window": null, "lam": 0.5, "m": 16.0, "o": -0.15}},
 "seasons": [2014, 2025],
 "leagues": {"D1": "Bundesliga", "E0": "Premier League", "F1": "Ligue 1", "I1": "Serie A",
             "SP1": "LaLiga"},
 "current": {"E0": "2026-05-22", "...": "..."},
 "n_points": 48158, "n_fallback": 0,
 "teams": [
  {"id": "arsenal", "name": "Arsenal", "leagues": ["E0"],
   "seasons": [2014, 2015, "...", 2025],
   "last_date": "2026-05-22", "last_season": 2025, "last_league": "E0",
   "a": 0.3521, "d": 0.5202, "net": 0.7586, "rank": 1}
 ]
}
```

- `current[liga]`: último día de decisión de 2025/26 en esa liga (el "ahora" del explorador).
- `teams[].rank`: puesto por `net` en `current[last_league]`; `null` si el equipo no jugó 2025/26
  en el top 5.
- `teams[].a/d/net`: valores en `last_date` (su último día de decisión).
- `n_fallback`: puntos donde L-BFGS no convergió y se usó el último ajuste convergido (hoy 0).

## `{id}.json` (uno por equipo; `id` = slug ASCII del nombre canónico)

```json
{
 "id": "arsenal", "name": "Arsenal", "generated_utc": "…", "model": "DC-005",
 "leagues": ["E0"], "seasons": [2014, "...", 2025],
 "series": {
  "date":   ["2014-08-15", "2014-08-22", "..."],
  "season": [2014, 2014, "..."],
  "league": null,
  "a": [0.4144, 0.3988, "..."], "d": [0.2813, 0.2961, "..."], "net": [0.4999, 0.4948, "..."],
  "sd_a": [0.1482, 0.146, "..."], "sd_d": [0.1698, 0.1678, "..."], "sd_net": [0.1614, 0.1605, "..."],
  "fallback": []
 },
 "by_season": {
  "season": [2023, 2024, 2025], "label": ["2023/24", "2024/25", "2025/26"],
  "league": ["E0", "E0", "E0"], "played": [38, 38, 38], "points": [89, 74, 85],
  "gf_pg": [2.3947, 1.8158, 1.8684], "ga_pg": [0.7632, 0.8947, 0.7105],
  "sot_for_pg": [5.9737, 4.9474, 4.8947], "sot_against_pg": [2.2895, 3.1579, 2.3684],
  "xs_for_pg": [1.6849, 1.3957, 1.3819], "xs_against_pg": [0.6526, 0.8921, 0.6728]
 }
}
```

- `series`: arrays paralelos (mismo largo, ordenados por fecha), un punto por día de decisión en
  que el equipo estaba en la liga. `league` es `null` si el equipo jugó en una sola liga; si no, un
  array paralelo con el código. `fallback`: índices de puntos con ajuste de respaldo.
- `by_season`: agregados propios por temporada en el top 5 (arrays paralelos). `*_pg` = por
  partido. `gf/ga` goles a favor/en contra; `sot_*` tiros al arco; `xs_*` tiros ponderados
  `0,275·al arco + 0,0037·fuera` (coeficientes congelados de la ficha 006): es nuestro **proxy de
  xG** (no hay xG en la base), en unidades de goles esperados. `points` = puntos totales (3/1/0).
