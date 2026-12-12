# Ficha 006: DC-tiros − DC-005 en validación 2019/20–2023/24 (un solo cruce, no ciego)

Parámetros congelados: `{"w_x": 0.25, "c1": 0.275058612755679, "c2": 0.0036908325250151245, "shot_lag_days": 3, "dc005": {"xi": 0.0018, "window": null, "lam": 0.5, "m": 16.0, "o": -0.15}, "logloss_ajuste": 0.9748285826092258, "logloss_ajuste_wx0": 0.9752293541038254, "mejora_vs_wx0": 0.0004007714945996055, "n_ajuste": 9130, "control": "w_x = 0: 0.975229; máx |Δp| vs preds_dc005 = 0.00e+00 (OK)", "ampliacion_de_bordes": [], "sigue_en_borde": false, "combinaciones_con_error": 0, "compuerta_abierta": true, "cobertura_tiros_incompleta_ajuste": {"D1_2005": 0.0, "F1_2005": 0.9974, "F1_2016": 0.9974, "I1_2005": 0.9632, "I1_2012": 0.9974}, "potencia": {"se_escalado": {"fecha": 0.0003292867119176569, "liga_temporada": 0.0003229968217717559}, "se_usado": 0.0003292867119176569, "mde_80": 0.0009220027933694393, "nota": "cota inferior (ver ficha)"}, "sensibilidad_rezago_7": 0.9749250679113864}`

SHA-256 preds_dc006: 52a0ad546aabfc01adc94072e759f47dc8ba435cc8668f09dd42eb0ebfaf2bfc

n = 8954 partidos · 299 bloques de fecha · 25 bloques liga × temporada · B = 10000 · partidos con ajuste de respaldo: 0

| modelo         |   log_loss |     rps |
|:---------------|-----------:|--------:|
| mercado_pre    |    0.97328 | 0.19629 |
| mercado_cierre |    0.97064 | 0.19555 |
| dc005          |    0.98835 | 0.20118 |
| dc006          |    0.98782 | 0.20102 |
| h1_tiros       |    0.98815 | 0.20101 |

## Criterio

- Δ log-loss, bloques de fecha (manda): -0.00054 [-0.00106, -0.00001]
- Δ log-loss, liga × temporada: [-0.00110, +0.00002]
- Δ RPS: -0.00016 [-0.00032, -0.00000]

## Secundarios (descriptivos; no cambian la frase)

|      |    delta |
|-----:|---------:|
| 2019 | -0.00051 |
| 2020 | -0.00080 |
| 2021 | -0.00066 |
| 2022 | -0.00149 |
| 2023 |  0.00083 |

| grupo         |    n |    delta | ic_95                |
|:--------------|-----:|---------:|:---------------------|
| con ascendido | 2357 | -0.00129 | [-0.00243, -0.00017] |
| sin ascendido | 6597 | -0.00027 | [-0.00092, +0.00037] |

DC-tiros − H1-tiros: -0.00034 [-0.00187, +0.00114]

## Frase (regla pre-escrita)

En validación, el IC de bloques de fecha excluye el cero y el de liga × temporada no (Δ = -0,0005 [-0,0011; -0,0000]; liga × temporada: [-0,0011; +0,0000]); no cumple el criterio y no se distingue de forma robusta. La hipótesis salió de un análisis exploratorio en esta misma validación.
