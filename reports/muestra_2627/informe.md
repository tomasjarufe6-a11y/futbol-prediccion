# Ficha 012: muestra nueva 2026/27 (15/08–07/12/2026), una sola mirada

**¿Le ganamos a las casas?** No se puede decir: en 2026/27 (657 partidos) mi modelo y el cierre de las casas no se distinguen (Δ = +0,00806 [-0,00142; +0,01718]).

Contra el mercado pre: No se puede decir: en 2026/27 (650 partidos) mi modelo y el mercado a la hora de mi decisión (promedio pre) no se distinguen (Δ = +0,00426 [-0,00410; +0,01290]).

Log-loss: mi modelo 0,96780 · cierre 0,95974 · n = 657 · predicciones inválidas: 0

## Contra mis baselines (descriptivo)

| contra                    |        d |       lo |      hi |    d_rps |
|:--------------------------|---------:|---------:|--------:|---------:|
| Dixon-Coles de referencia | -0.00591 | -0.01508 | 0.00235 | -0.00228 |
| DC-justo                  | -0.00904 | -0.02119 | 0.00062 | -0.00274 |
| DC-005                    | -0.00603 | -0.01349 | 0.00036 | -0.00169 |
| CatBoost + pi             | -0.00708 | -0.01454 | 0.00027 | -0.00223 |

## Apuestas de papel, regla H5 (descriptivo)

```json
{
 "n": 4,
 "clv": -0.14085007228010138,
 "clv_ic": [
  -0.20258386103233195,
  -0.07911628352787081
 ],
 "roi_plano": -1.0,
 "roi_max_cota": -1.0,
 "drawdown_plano": 3.0,
 "banco_kelly": 97.01808765151583,
 "drawdown_kelly": 0.029819123484841725,
 "percentil_clv_azar": 2.4,
 "percentil_roi_azar": 0.0,
 "por_temporada": {
  "2026": {
   "n": 4,
   "clv": -0.14085007228010138,
   "roi": -1.0
  }
 }
}
```
