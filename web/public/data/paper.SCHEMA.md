# Contrato de `paper.json` (página "Saldo de papel")

Generado por `python -m futbol.export.paper`. Dinero de papel, nunca real. Regla H5 congelada
(ficha 009) sobre la mezcla M1. La prueba final ya se había mirado; aquí solo se relee. Sin 2026/27.

```json
{
  "generated_utc": "2026-12-13T00:00:00Z",
  "context": "La regla apuesta muy poco y con CLV negativo: no hay ventaja (fichas 009 y 012). ...",
  "rule": "...", "band": "...",
  "splits": {
    "validacion" | "prueba_final": {
      "label": "Prueba final 2024/25–2025/26",
      "n_bets": 20,
      "band_note": "Banda puntual (no simultánea) de 2.000 estrategias al azar ...",
      "n_below_band": 0,
      "n_note": "Solo 20 apuestas; ROI +51 % es ruido: CLV −7,4 % con IC bajo cero.",
      "bets": [{"date": "2024-08-17", "match": "Local – Visita", "bet": "Local|Empate|Visita",
                "clv": -0.07, "won": false,
                "cum_profit": -1.0, "bank_kelly": 99.5}],
      "curve": {"cum_profit": [..n..], "lo": [..n..], "hi": [..n..], "bank_kelly": [..n..]},
      "summary": {"n": 20, "clv": -0.0739, "clv_ci": [-0.110, -0.040], "roi_flat": 0.51,
                  "drawdown_flat": 3.0, "bank_kelly": 107.6, "drawdown_kelly": 0.027,
                  "clv_random_percentile": 11.45, "roi_random_percentile": 95.15}
    }
  }
}
```

- Las series de `curve` tienen largo `n_bets` y el índice k es la k-ésima apuesta (orden por fecha).
- `lo`/`hi`: percentiles 5 y 95 de la curva acumulada de beneficio plano (unidades de apuesta) de
  2.000 estrategias al azar con el mismo N (lógica de `random_strategies`, semilla 0).
- `cum_profit` en unidades de apuesta plana; `bank_kelly` con ¼ Kelly, banco inicial 100, actualizado
  al cierre de cada fecha de decisión. `drawdown_flat` en unidades; `drawdown_kelly` en fracción.
- Sin cuotas: no se publican la cuota tomada ni la cuota justa de cierre (son cuotas crudas o
  derivadas directas de Football-Data; términos de uso). Por apuesta solo `clv`, `won` y acumulados
  (sin beneficio por apuesta, que permitiría deducir la cuota).
- `band_note` (cada tramo): advertencia de lectura de la banda; texto generado desde `N_RANDOM`.
- `n_below_band` (cada tramo): número de apuestas k en que `cum_profit[k] < lo[k]` (calculado).
- `n_note` (solo `prueba_final`): advertencia de tamaño muestral, formateada desde `summary`
  (`n`, `roi_flat`, `clv`, `clv_ci`) con coma decimal.
