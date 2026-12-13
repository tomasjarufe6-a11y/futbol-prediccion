# 011 — A9: segundas divisiones y otros mercados (nichos declarados de antemano)

- Escrita: 2026-12-13 (hora de Chile). **Ficha de diseño: no se ha corrido nada.** Antes del código
  pasa por `revisor-estadistico`, y el commit es el pre-registro.
- Fase: A9
- Estado: diseñada (sin correr)

## Hipótesis
El mercado de las ligas con menos liquidez (segundas divisiones europeas) es menos eficiente que el
de las cinco grandes: el CLV de una regla fija con el modelo puro es mayor que en el top 5.

## Datos (verificar con `/nueva-fuente`)
- **Ligas:** E1 (Championship), SP2, I2, D2 y F2, de Football-Data, 2012/13 → hoy. Tienen
  resultados, tiros y cuotas 1X2, O/U y AH pre (y de cierre desde 2019/20).
- **Términos de Football-Data:** descarga única y manual, sin automatización; solo uso de
  particulares.
- **Particiones:** las mismas del top 5. Ajuste 2014/15–2018/19, validación 2019/20–2023/24 y prueba
  2024/25–2025/26, **intocable**: esa muestra es nueva para estas ligas, así que se mira una sola vez,
  con su propia ficha de prueba.

## Modelo (sin cambios de diseño)
- El mismo modelo puro declarado en la ficha 008, con los insumos reentrenados por liga y sin tocar
  hiperparámetros: DC-005, DC-tiros, H1-tiros, CatBoost + pi y el apilador S-log.
- Los ascensos y descensos entre la primera y la segunda división se tratan con el prior de
  ascendidos de DC-005.

## Nichos (declarados ahora, con Holm sobre los 3)
1. **N1:** 1X2 de segunda división, regla H5 (τ = 0,03, cuota ≤ 6) con la mezcla M1 de la ficha 009.
2. **N2:** over/under 2,5 de segunda división. Probabilidad de goles del modelo (λ de DC-tiros) contra
   el promedio pre, con la misma τ.
3. **N3:** hándicap asiático de segunda división, con la línea promedio pre y la grilla de
   Dixon-Coles.

## Criterio (Oro de nicho, A.9)
CLV promedio > 0 con IC 95 % entero sobre cero tras Holm (m = 3) y N ≥ 500 apuestas, en la prueba
2024/25–2025/26. En validación solo se informa, sin elegir nada.

## Riesgos declarados
- La ficha 009 mostró que en el top 5 w < 0: el mercado corrige mis desvíos. Si en segunda división
  ocurre lo mismo, la regla H5 apuesta contra mi modelo.
- Con menos liquidez, la cuota "pre" promedio puede estar más lejos de algo que se pueda tomar de
  verdad.
