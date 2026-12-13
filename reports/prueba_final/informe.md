# Prueba final (fichas 008 y 009)

Modelo puro declarado: **s_log** · n = 3504 · predicciones inválidas del declarado: 0

## Bronce

En la prueba final (2024/25–2025/26), s_log le gana a los cuatro baselines congelados (Δ contra DC-005 = -0,00515 [-0,00789; -0,00245]): Bronce.

| baseline    |        d |       lo |       hi |   lo_B10000 |   hi_B10000 |    d_rps |
|:------------|---------:|---------:|---------:|------------:|------------:|---------:|
| dixon_coles | -0.00623 | -0.00923 | -0.00330 |    -0.00921 |    -0.00327 | -0.00190 |
| dc_justo    | -0.00684 | -0.00969 | -0.00392 |    -0.00980 |    -0.00383 | -0.00199 |
| dc005       | -0.00515 | -0.00789 | -0.00245 |    -0.00788 |    -0.00241 | -0.00150 |
| catboost_pi | -0.00445 | -0.00715 | -0.00142 |    -0.00727 |    -0.00158 | -0.00140 |

Δ log-loss por temporada (descriptivo):

|      |   Dixon-Coles de referencia |   DC-justo |   DC-005 |   CatBoost + pi |
|-----:|----------------------------:|-----------:|---------:|----------------:|
| 2024 |                    -0.00547 |   -0.00652 | -0.00578 |        -0.00449 |
| 2025 |                    -0.00699 |   -0.00717 | -0.00451 |        -0.00440 |

## Plata

El modelo puro queda a 1,53 % del log-loss del cierre de referencia [0,96; 2,07] %. La mezcla con el mercado pre mejora al mercado pre (Δ = -0,00146 [-0,00265; -0,00021]) y no agrega información sobre el mercado recalibrado (Δ M1 − M0 = -0,00050 [-0,00125; +0,00027]); w = -0,185 (2024/25) y -0,201 (2025/26). No alcanza Plata: falla la condición 1, 2b, 2c.

Brecha con el cierre por temporada: 2024: 1,81 % · 2025: 1,25 %

Pinnacle pre (descriptivo, 2024): {'n': 1726, 'logloss_pinnacle_pre': 0.9624717831981765, 'logloss_promedio_pre': 0.9628590465854076}

## Oro

Hubo 20 apuestas, menos de 500: no se reclama Oro. El CLV de -7,39 % [-11,03; -4,01] % es solo descriptivo.

```json
{
 "n": 20,
 "clv": -0.07390743177688427,
 "clv_ic": [
  -0.11029492877770541,
  -0.040142529722493624
 ],
 "roi_plano": 0.5145000000000002,
 "roi_max_cota": 0.5790000000000001,
 "drawdown_plano": 3.0,
 "banco_kelly": 107.64893587042702,
 "drawdown_kelly": 0.027486530553346683,
 "percentil_clv_azar": 11.450000000000001,
 "percentil_roi_azar": 95.15,
 "por_temporada": {
  "2024": {
   "n": 14,
   "clv": -0.08249764946986145,
   "roi": 0.7814285714285717
  },
  "2025": {
   "n": 6,
   "clv": -0.053863590493270865,
   "roi": -0.10833333333333332
  }
 }
}
```
