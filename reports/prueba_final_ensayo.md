# Ensayo general (pseudo-prueba 2022–2023; descriptivo)

Modelo puro declarado: **s_log** · n = 3578 · predicciones inválidas del declarado: 0

## Bronce

En la prueba final, s_log no le gana a todos los baselines congelados; no alcanza Bronce. Dixon-Coles de referencia: Δ = -0,00615 [-0,00930; -0,00283], Δ RPS = -0,00175 (cumple) · DC-justo: Δ = -0,00434 [-0,00725; -0,00125], Δ RPS = -0,00132 (cumple) · DC-005: Δ = -0,00205 [-0,00468; +0,00072], Δ RPS = -0,00071 (falla: IC) · CatBoost + pi: Δ = -0,00388 [-0,00657; -0,00107], Δ RPS = -0,00080 (cumple). La potencia esperada era ≈ 0,0035 contra DC-005; no concluyo que no haya ventaja.

| baseline    |        d |       lo |       hi |   lo_B10000 |   hi_B10000 |    d_rps |
|:------------|---------:|---------:|---------:|------------:|------------:|---------:|
| dixon_coles | -0.00615 | -0.00930 | -0.00283 |    -0.00927 |    -0.00300 | -0.00175 |
| dc_justo    | -0.00434 | -0.00725 | -0.00125 |    -0.00725 |    -0.00134 | -0.00132 |
| dc005       | -0.00205 | -0.00468 |  0.00072 |    -0.00466 |     0.00067 | -0.00071 |
| catboost_pi | -0.00388 | -0.00657 | -0.00107 |    -0.00669 |    -0.00098 | -0.00080 |

Δ log-loss por temporada (descriptivo):

|      |   Dixon-Coles de referencia |   DC-justo |   DC-005 |   CatBoost + pi |
|-----:|----------------------------:|-----------:|---------:|----------------:|
| 2022 |                    -0.00553 |   -0.00313 | -0.00024 |        -0.00330 |
| 2023 |                    -0.00679 |   -0.00560 | -0.00392 |        -0.00449 |

## Plata

El modelo puro queda a 1,86 % del log-loss del cierre de referencia [1,30; 2,43] %. La mezcla con el mercado pre mejora al mercado pre (Δ = -0,00092 [-0,00186; -0,00002]) y agrega información sobre el mercado recalibrado (Δ M1 − M0 = -0,00072 [-0,00129; -0,00014]); w = -0,119 (2022/23) y -0,157 (2023/24). No alcanza Plata: falla la condición 1, 2c.

Brecha con el cierre por temporada: 2022: 1,82 % · 2023: 1,91 %

Pinnacle pre (descriptivo, 2022): {'n': 1799, 'logloss_pinnacle_pre': 0.9776993381356943, 'logloss_promedio_pre': 0.9780046681109382}

## Oro

Hubo 9 apuestas, menos de 500: no se reclama Oro. El CLV de -11,26 % [-17,14; -3,53] % es solo descriptivo.

```json
{
 "n": 9,
 "clv": -0.11261414691041158,
 "clv_ic": [
  -0.17136437154256978,
  -0.0353117134965571
 ],
 "roi_plano": 0.1166666666666667,
 "roi_max_cota": 0.15555555555555556,
 "drawdown_plano": 2.0,
 "banco_kelly": 100.32176266935167,
 "drawdown_kelly": 0.013604698037594147,
 "percentil_clv_azar": 0.3,
 "percentil_roi_azar": 66.9,
 "por_temporada": {
  "2022": {
   "n": 2,
   "clv": -0.09756556610659389,
   "roi": -1.0
  },
  "2023": {
   "n": 7,
   "clv": -0.11691374142578806,
   "roi": 0.4357142857142858
  }
 }
}
```

## Control de reproducción (vía cerrada)

```json
{
 "dixon_coles": {
  "n": 3578,
  "max_abs_diff": 0.0
 },
 "dc_justo": {
  "n": 3578,
  "max_abs_diff": 0.0
 },
 "dc005": {
  "n": 3578,
  "max_abs_diff": 0.0
 },
 "catboost_pi": {
  "n": 3578,
  "max_abs_diff": 0.0
 },
 "dc006": {
  "n": 3578,
  "max_abs_diff": 0.0
 },
 "h1_tiros": {
  "n": 3578,
  "max_abs_diff": 3.3306690738754696e-16
 }
}
```
