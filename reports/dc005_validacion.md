# Ficha 005: DC-005 en validación 2019/20–2023/24 (descriptivo, no ciego)

Parámetros congelados: `{"xi": 0.0018, "window": null, "lam": 0.5, "m": 16.0, "o": -0.15, "logloss_ajuste": 0.9752293541038254, "n_ajuste": 9130, "control": "control DC-justo 0.976847 (OK); variante del auditor 0.975427 (OK)", "ampliacion_de_bordes": {"lam": [0.25], "m": [32.0]}, "sigue_en_borde": [], "combinaciones_con_error": 0}`

n = 8954 partidos · 299 bloques de fecha de decisión · 25 bloques liga × temporada · partidos predichos con el ajuste de respaldo por no convergencia: 0

| modelo         |   log_loss |     rps |
|:---------------|-----------:|--------:|
| mercado_pre    |    0.97328 | 0.19629 |
| mercado_cierre |    0.97064 | 0.19555 |
| dixon_coles    |    0.99178 | 0.20214 |
| dc_justo       |    0.99061 | 0.20186 |
| dc005          |    0.98835 | 0.20118 |
| catboost_pi    |    0.99064 | 0.20157 |
| h1_tiros       |    0.98815 | 0.20101 |

## Comparaciones

| comparación                  |    delta | ic_95                |
|:-----------------------------|---------:|:---------------------|
| log-loss dc005 − dc_justo    | -0.00225 | [-0.00337, -0.00116] |
| RPS dc005 − dc_justo         | -0.00068 | [-0.00103, -0.00033] |
| log-loss dc005 − catboost_pi | -0.00229 | [-0.00464, +0.00008] |
| RPS dc005 − catboost_pi      | -0.00039 | [-0.00104, +0.00029] |
| log-loss h1_tiros − dc005    | -0.00020 | [-0.00169, +0.00141] |
| RPS h1_tiros − dc005         | -0.00017 | [-0.00064, +0.00032] |

## H1-tiros − DC-005: esquemas de dependencia

| esquema                              | ic_95                |
|:-------------------------------------|:---------------------|
| bloques de fecha de decisión (manda) | [-0.00169, +0.00141] |
| bloques liga × temporada             | [-0.00183, +0.00137] |
| t sobre 5 temporadas                 | t = -0.24            |

Δ por temporada:

|      |    delta |
|-----:|---------:|
| 2019 | -0.00097 |
| 2020 |  0.00273 |
| 2021 |  0.00105 |
| 2022 | -0.00116 |
| 2023 | -0.00279 |

| grupo         |    n |    delta | ic_95                |
|:--------------|-----:|---------:|:---------------------|
| con ascendido | 2357 | -0.00257 | [-0.00663, +0.00140] |
| sin ascendido | 6597 |  0.00064 | [-0.00097, +0.00235] |

## Frase (regla pre-escrita)

En validación, H1-tiros no se distingue del Dixon-Coles congelado (Δ = -0,0002 [-0,0017; +0,0014]); no es un empate demostrado. Las dimensiones de este baseline se eligieron mirando esta misma validación, lo que lo favorece; la confirmación queda para la prueba final.
