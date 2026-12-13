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
      "band_note": "Banda puntual (no simultánea) de 2.000 estrategias al azar ..., evaluada a fin de cada temporada con apuestas; ...",
      "n_below_band": 0,
      "n_note": "Solo 20 apuestas; ROI +51 % es ruido: CLV −7,4 % con IC bajo cero.",
      "bets": [{"month": "2024-12", "league": "E0", "match": "Local – Visita"}],
      "curve": {"season": ["2024/25", "2025/26"], "n": [14, 6], "cum_profit": [..], "lo": [..],
                "hi": [..], "bank_kelly": [..]},
      "summary": {"n": 20, "clv": -0.0739, "clv_ci": [-0.110, -0.040], "roi_flat": 0.51,
                  "drawdown_flat": 3.0, "bank_kelly": 107.6, "drawdown_kelly": 0.027,
                  "clv_random_percentile": 11.45, "roi_random_percentile": 95.15}
    }
  }
}
```

- Solo agregados. `curve` es **por temporada**: un corte por temporada con apuestas (valor a fin
  de esa temporada); `n` = apuestas del corte. Una temporada con 1 sola apuesta se fusiona con la
  siguiente (la última, con la anterior) y el corte se rotula "AAAA/AA–AAAA/AA": con un corte de 1
  apuesta, la diferencia del acumulado daría su cuota. Todas las series tienen el largo de `season`.
- `cum_profit`: beneficio plano acumulado (unidades) a fin del corte; `bank_kelly`: banco con ¼ Kelly
  (inicial 100, actualizado al cierre de cada fecha de decisión) a fin del corte.
- `lo`/`hi`: percentiles 5 y 95, en esos mismos cortes, del beneficio plano acumulado de 2.000
  estrategias al azar con el mismo N (lógica de `random_strategies`, semilla 0): para cada
  estrategia, suma de sus apuestas de la última temporada del corte o anteriores.
- `bets` (por apuesta) lleva solo `month`, `league` y `match`: sin selección (H/D/A) ni resultado
  (el marcador es público en `matches/`, y con la selección y el acumulado se deduciría la cuota),
  sin cuotas, sin `clv` y sin beneficio ni acumulados (términos de uso de Football-Data).
  `drawdown_flat` en unidades; `drawdown_kelly` en fracción.
- `band_note` (cada tramo): advertencia de lectura de la banda; texto generado desde `N_RANDOM`.
- `n_below_band` (cada tramo): número de cortes i en que `cum_profit[i] < lo[i]` (calculado).
- `n_note` (solo `prueba_final`): advertencia de tamaño muestral, formateada desde `summary`
  (`n`, `roi_flat`, `clv`, `clv_ci`) con coma decimal.
