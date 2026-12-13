# Contrato de la Ficha de partido (`web/public/data/matches/`)

Lo genero con `python -m futbol.export.match_cards` (PLAN §2, página 6: por qué el modelo dice
lo que dice y grilla de marcadores probables). Reglas:

- Cubre la **validación (2019/20–2023/24)** y la **prueba final (2024/25–2025/26)**. Nunca
  2026/27. Para cargar la prueba final abro la vía con `walkforward.final_test_open(...)` solo
  dentro de esta exportación; está permitido porque la prueba final ya se miró y aquí no se elige
  nada con ella, solo se describe partido a partido.
- Solo predicciones propias, probabilidades de mercado **sin margen** (derivadas por mí con Shin)
  y el marcador final. Ninguna cuota ni fila cruda de Football-Data.
- Probabilidades y números con 4 decimales. JSON compacto (sin sangría). `null` = sin dato.
- `h`/`d`/`a` = local / empate / visita. `season` = año de inicio (2019 = 2019/20).
- **Reserva** (campo `reserva` en `index.json` y en cada archivo; texto generado desde
  `reports/prueba_final/resultado.json` y `correctiva_r3.json`): "En la prueba final (2024/25–2025/26), el insumo H1-tiros del modelo usaba tiros sin el rezago de publicación de 3 días (685 de 3.504 partidos). La versión corregida da lo mismo (Δ contra DC-005 −0,00513 en vez de −0,00515)."
- Mercado pre: el mercado pre se toma unas 6 horas después de la decisión del modelo (viernes o martes en la tarde). Por eso `p_market_pre` solo se publica si `market_pre_usable` es
  verdadero (partido que empieza después de esa toma); si no, es `null` y el flag queda.

## `index.json`: lista ligera

```json
{"generated_utc": "2026-12-13T15:03:11+00:00", "model": "s_log", "reserva": "En la prueba final …",
 "seasons": [
  {"season": 2025, "label": "2025/26", "split": "prueba_final",
   "leagues": [
    {"league": "E0", "name": "Premier League", "file": "2025_E0.json", "n": 380,
     "matches": [{"id": "E0_2025_20250815_Liverpool_Bournemouth", "date": "2025-08-15",
                  "home": "Liverpool", "away": "Bournemouth", "score": [4, 2],
                  "p": {"h": 0.6555, "d": 0.2091, "a": 0.1354}}]}]}]}
```

`split` es `"validacion"` (2019–2023) o `"prueba_final"` (2024–2025). `p` = modelo puro S-log.

## `{season}_{league}.json`: detalle

Cabecera:

| Campo | Contenido |
|---|---|
| `season`, `label`, `split`, `league`, `league_name`, `model` | identificación (`model` = `"s_log"`) |
| `reserva` | reserva de la prueba final (mismo texto que `index.json`) |
| `note` | "DC-005 y DC con tiros están muy correlacionados: sus contribuciones individuales se compensan; mirar la combinada." |
| `variables` | orden de las 12 variables de S-log (lo usa `explain.vars`) |
| `families` | `[{key, label, vars}]`: agrupación legible de las variables |
| `combined` | `[{key, label, families}]`: familias combinadas; hoy solo `dixon_coles_total` "Dixon-Coles (goles + tiros)" = `dc005` + `dc006` |
| `inputs` | nombre corto de cada insumo (`dc005`, `dc006`, `h1_tiros`, `catboost_pi`) |
| `fit` | ajuste de S-log de esa temporada: `n_train`, `train_seasons`, `intercept {hd, ad}`, `coef {var: {hd, ad}}` (escala estandarizada), `mean`/`sd` de estandarización |

Familias: `dc005` "Dixon-Coles (DC-005)", `dc006` "DC con tiros", `h1_tiros` "Modelo de estados
(H1)", `catboost_pi` "CatBoost + pi-ratings", `contexto` "Contexto (descanso, ascendidos)"
(`no_crowd`, `rest_diff`, `promoted_home`, `promoted_away`). Cada insumo entra con dos variables:
`*_lhd` = log(p_h/p_d) y `*_lad` = log(p_a/p_d) de ese modelo.

Cada partido de `matches`:

```json
{"id": "E0_2025_20250815_Liverpool_Bournemouth", "date": "2025-08-15",
 "kickoff_utc": "2025-08-15T19:00:00+00:00", "home": "Liverpool", "away": "Bournemouth",
 "score": [4, 2], "result": "H",
 "p_model": {"h": 0.6555, "d": 0.2091, "a": 0.1354},
 "inputs": {"dc005": {"h": 0.6627, "d": 0.1872, "a": 0.15},
            "dc006": {"h": 0.6536, "d": 0.1887, "a": 0.1577},
            "h1_tiros": {"h": 0.6229, "d": 0.2146, "a": 0.1625},
            "catboost_pi": {"h": 0.7053, "d": 0.1859, "a": 0.1088}},
 "lambda": {"h": 2.2749, "a": 0.9888}, "rho": -0.0036, "grid": "dixon_coles",
 "top_scores": [[2, 0, 0.099], [2, 1, 0.0979], [1, 0, 0.0867], [1, 1, 0.0863],
                [3, 0, 0.0751], [3, 1, 0.0742]],
 "p_market_pre": {"h": 0.741, "d": 0.1528, "a": 0.1061}, "market_pre_usable": true,
 "p_close": {"h": 0.7555, "d": 0.1457, "a": 0.0987}, "close_src": "bfe",
 "logloss": {"model": 0.4223, "close": 0.2803},
 "explain": {"logit": {"hd": 1.1427, "ad": -0.4345},
             "intercept": {"hd": 0.4799, "ad": 0.0358},
             "families": {"dc005": {"hd": -0.9481, "ad": 0.6496},
                          "dc006": {"hd": 1.0264, "ad": -0.5445},
                          "h1_tiros": {"hd": 0.3081, "ad": -0.282},
                          "catboost_pi": {"hd": 0.2754, "ad": -0.2816},
                          "contexto": {"hd": 0.0011, "ad": -0.0118}},
             "combined": {"dixon_coles_total": {"hd": 0.0783, "ad": 0.1051}},
             "vars": {"hd": [-0.6653, -0.2829, 0.7426, 0.2837, 0.3021, 0.006, 0.2853, -0.0099,
                             0.0125, 0.0, -0.0144, 0.003],
                      "ad": [0.4587, 0.191, -0.3742, -0.1704, -0.1015, -0.1806, -0.1013,
                             -0.1803, -0.0168, 0.0, -0.0035, 0.0085]}}}
```

| Campo | Contenido |
|---|---|
| `p_model` | modelo puro S-log (validación: `preds_s_log`; prueba: `prueba_final/preds_declarado`) |
| `inputs` | p de los cuatro insumos del apilador, de la misma corrida |
| `lambda`, `rho` | goles esperados de DC-005 y su ρ de Dixon-Coles |
| `grid` | `"dixon_coles"`: grilla exacta de DC-005; `"poisson_aprox"`: Poisson independiente con las λ de DC-005 (aproximación; hoy 0 partidos) |
| `top_scores` | 6 marcadores más probables `[goles_local, goles_visita, p]` de esa grilla (0–10 goles, normalizada) |
| `p_market_pre` | promedio de mercado pre-partido sin margen (Shin), solo si `market_pre_usable`; si no, `null`. `market_pre_usable` = el partido empieza después de la toma del pre (≈ decisión + 6 h) |
| `p_close`, `close_src` | cierre de referencia sin margen (`ps` Pinnacle, `bfe` Betfair Exchange, `avg` promedio) |
| `logloss` | −log p(resultado) del modelo y del cierre |
| `explain` | logits de S-log respecto del empate: `hd` = log(p_h/p_d), `ad` = log(p_a/p_d) |

**Cómo leer `explain`.** S-log es una logística multinomial sobre variables estandarizadas con la
media/DE de su entrenamiento (`fit.mean`, `fit.sd`). Para cada partido,
`logit.hd = intercept.hd + Σ vars.hd` (igual para `ad`), con `vars.hd[j] = (w_H,j − w_D,j)·x_j`.
`families` suma las variables de cada familia. `combined.dixon_coles_total` = `families.dc005` +
`families.dc006` (no se suma aparte al logit: ya está dentro de esas dos). Un valor positivo en `hd` empuja hacia la victoria
local frente al empate; en `ad`, hacia la visita. Las probabilidades salen de
`softmax(hd, 0, ad)`. Por el redondeo a 4 decimales las sumas cuadran a ~1e-3.

**Cómo obtuve los coeficientes y ρ.** No estaban guardados con su estandarización: reajusto S-log
por temporada con la misma tabla y regla (`stack.load_inputs`, entreno con temporadas < s) y
verifico que las probabilidades reconstruidas coinciden con las guardadas a 1e-9 (error máximo
3e-16). ρ lo despejo exactamente de λ y p_d de DC-005 y compruebo que la grilla reproduce sus
p_h/p_d/p_a (error máximo 4e-16 en los 12.459 partidos).

Los coeficientes de familias distintas pueden tener signos opuestos (los insumos están muy
correlacionados: DC-005 y DC con tiros casi se cancelan). La contribución de una familia sola no
es "su opinión", sino cuánto mueve el logit dada la presencia de las demás. Por eso conviene
mirar `combined.dixon_coles_total` (ver `note`).
