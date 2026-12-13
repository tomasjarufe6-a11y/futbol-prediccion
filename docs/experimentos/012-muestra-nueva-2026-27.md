# 012 — Muestra nueva: 2026/27 ya jugada (15/08 – 07/12/2026), una sola mirada

- Escrita: 2026-12-13 (hora de Chile), antes del código y antes de calcular cualquier predicción
  de 2026/27 con el modelo declarado. El commit y el push son la prueba.
- Fase: A6/A7 (confirmación fuera de muestra)
- Estado: abierta

## Por qué
La prueba final (2024/25–2025/26) ya se miró. Los 657 partidos de 2026/27 que ya se jugaron
(Football-Data, refrescado hasta el 07/12/2026) **nunca entraron a ninguna decisión ni a ningún
análisis**: ningún modelo ni hiperparámetro se eligió con ellos. Es una muestra nueva para ver cómo
funciona el modelo congelado "como si estuviera en vivo", partido a partido, solo con lo que se sabía
antes de cada fecha de decisión. Tomás pidió una frase simple: **¿le ganamos o no a las casas en esta
muestra?**

**Advertencia de tamaño:** con ≈ 650 partidos el IC del log-loss es de ≈ ±0,006, el doble que en la
prueba final. Es una confirmación descriptiva, sin reclamo de nivel (A.9 ya se decidió).

## Qué se corre (todo congelado, nada se ajusta)
- **Modelo:** S-log declarado (ficha 008, `reports/modelo_puro.json`), con el mismo código y los
  mismos hiperparámetros. Para predecir 2026/27, el apilador entrena con 2014/15–2025/26 (regla por
  temporada), y los insumos (DC-005, DC-tiros, H1-tiros, CatBoost + pi) se reajustan en cada
  decisión con los partidos anteriores, igual que en la prueba final.
- **Descriptivo al lado:** S-log-r3 (con el rezago de tiros), DC-005 y los otros tres baselines.
- **Vía:** una apertura explícita hasta 2026/27, solo en el comando de esta ficha. Primero corre la
  fase A (predicciones y controles estructurales, sin resultados), con commit y push de su
  manifiesto. Después la fase B registra la mirada, la sube y recién entonces calcula.
- **Muestra:** partidos de 2026/27 con resultado y cierre de referencia (Betfair Exchange, cuota
  cruda, 100 %). Mercado pre: promedio con Shin, en los partidos `pre_odds_usable`.

## "¿Le ganamos a las casas?" (definido ahora)
1. **Pregunta principal, la de la frase simple:** Δ log-loss = S-log − cierre del mercado (Betfair
   Exchange sin margen), con IC 95 % por bootstrap de bloques de fecha de decisión (B = 2.000,
   semilla 0).
   - IC entero bajo cero: **"Sí: en 2026/27 (n partidos) mi modelo predijo mejor que el cierre de
     las casas."**
   - IC entero sobre cero: **"No: en 2026/27 (n partidos) las casas predijeron mejor que mi modelo
     (mi log-loss es X % peor que el cierre)."**
   - Si incluye el cero: **"No se puede decir: en 2026/27 (n partidos) mi modelo y el cierre de las
     casas no se distinguen (Δ [IC])."**
2. **Contra el mercado a la hora de mi decisión:** S-log − mercado pre (promedio, Shin), con el mismo
   IC y la misma redacción. Es secundaria: el mercado pre se toma después de mi decisión, pero antes
   del cierre.
3. **Apuestas de papel** (descriptivo): regla H5 de la ficha 009 tal cual, con N, CLV con IC y ROI
   plano. Lo esperado es que haya muy pocas apuestas.
4. **Contra mis baselines** (descriptivo): Δ contra DC-005, Dixon-Coles de referencia, DC-justo y
   CatBoost + pi, con IC.

## Qué espero
S-log ≈ 1–2 % peor que el cierre en log-loss, así que lo más probable es **"No: las casas predijeron
mejor"**. Contra DC-005, Δ ≈ −0,002 a −0,005, con un IC que probablemente incluya el cero por el
tamaño de la muestra.

## Después de la mirada: queda como información para el modelo
- Estos partidos ya son historia para el vivo. Los insumos se reajustan en cada decisión con toda la
  historia anterior, así que el sello del 15/12 los usa.
- Los pesos del apilador en vivo (`reports/live_slog_2026.json`) se congelaron con 2014/15–2025/26,
  según la regla por temporada: se reentrenan al cierre de 2026/27, no a mitad de temporada.
- Esta muestra **no** se usa para elegir ni ajustar nada.

---

## Resultado

## Decisión
