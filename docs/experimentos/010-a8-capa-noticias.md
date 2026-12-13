# 010 — A8: capa de noticias con LLM (bajas y rotaciones), evaluada solo en vivo

- Escrita: 2026-12-13 (hora de Chile). **Ficha de diseño: no se ha corrido nada.** Antes de
  encenderla pasa por `revisor-estadistico`, y el commit es el pre-registro.
- Fase: A8
- Estado: diseñada (sin correr)

## Por qué solo en vivo
Un LLM puede conocer resultados pasados por su entrenamiento, así que cualquier backtest estaría
contaminado (PLAN, nota de A.10). La única evaluación válida es hacia adelante, con predicciones
selladas antes de cada partido.

## Hipótesis
Las bajas y rotaciones que se publican entre el instante de decisión del modelo puro (12:00 UTC) y
el inicio del partido tienen información que el modelo no ve. Un ajuste del modelo puro con esa
información baja el log-loss en vivo frente al mismo modelo sin ajuste.

## Diseño
- **Fuente:** notas públicas de cada club (sitio oficial, RSS o comunicados) y conferencias previas,
  recogidas hasta T − 3 h del inicio. Solo fuentes con términos que permitan el uso; se registra la
  URL y la hora de cada nota.
- **Extracción:** un modelo pequeño (`haiku`) clasifica cada nota en {baja confirmada, duda,
  rotación anunciada, regreso, nada}, con el jugador y la confianza. La salida es JSON con un
  esquema fijo y se guarda tal cual (texto, modelo y versión).
- **Ajuste:** Δ en log-tasas = −β · (minutos esperados del jugador × valor relativo en el once), con
  β fijado de antemano (0,5) y sin ajuste con datos. El insumo de jugadores sale de la ficha 007; hoy
  Transfermarkt está detenido, así que el valor relativo se aproxima con los minutos de la temporada
  según la historia propia.
- **Sello:** el sello normal (12:00 UTC) no cambia. Hay un sello **adicional** a T − 2 h con el
  modelo ajustado y con el modelo sin ajustar recalculado al mismo instante, para aislar la capa.
- **Comparación:** Δ log-loss (con capa − sin capa) sobre los mismos partidos, con IC bootstrap por
  jornada.
- **Muestra mínima:** 8 jornadas completas de las cinco ligas (≈ 400 partidos).
- **Criterio:** IC 95 % entero bajo cero y Δ RPS ≤ 0, en una sola evaluación al cumplirse las 8
  jornadas. Con ≈ 400 partidos solo se detectan efectos ≥ 0,01; lo más probable es "no se
  distingue".

## Requisitos antes de encender
- Fuente de noticias con términos verificados (con `/nueva-fuente`).
- Costo: correrlo en local con mi plan de Claude Code. En GitHub Actions requiere una clave de API;
  se decide al encender.
- Un workflow `news-snapshot` a T − 3 h y un sello a T − 2 h, con el mismo esquema de sello del vivo.

## Decisión según el resultado
- Cumple: la capa pasa a "challenger" (A.8) y sigue N jornadas más antes de reemplazar al champion.
- No cumple: resultado negativo, se publica, y la capa se apaga.
