# Equivalencias de commits (reescritura del 2026-12-13)

El 2026-12-13 reescribí la historia de `main` para quitar de los mensajes de commit la línea
"Co-Authored-By: Claude …", a pedido mío. Solo cambiaron los **mensajes**. El contenido de cada
commit (el árbol), las fechas de autor y las fechas de commit quedaron idénticos; lo verifiqué con
`git diff` entre la punta vieja y la nueva (sin diferencias) y comparando las 62 fechas una a una.

Como el hash de un commit depende de su mensaje, **todos los hashes cambiaron**. Las fichas, la
bitácora y `reports/` citan commits como prueba del orden del pre-registro (ficha → código →
corrida). Esas referencias se actualizaron a los hashes nuevos con esta tabla. Las horas originales
de push quedan registradas en esta tabla (columna "fecha") y en la historia de GitHub previa a la
reescritura, que puede dejar de estar disponible.

| Hash anterior | Hash nuevo | Fecha (autor) | Mensaje |
|---|---|---|---|
| `54c2a40` | `66cbd9b` | 2026-12-13 12:00:22 | Ficha 012: código de la muestra 2026/27 (apertura explícita hasta 2026/27, flujo congelado |
| `2188c74` | `a629d95` | 2026-12-13 11:58:42 | Ficha 012: muestra nueva 2026/27 ya jugada (una sola mirada; ¿le ganamos a las casas?), an |
| `e03400a` | `d031a38` | 2026-12-13 11:55:52 | Corrida correctiva S-log-r3: confirma el Bronce con insumos disponibles en tiempo real (Δ  |
| `d1945b7` | `da9e5d8` | 2026-12-13 11:55:20 | Corrida correctiva S-log-r3 (pre-declarada en la ficha 008, sin reclamo): código antes de  |
| `3ac6ba7` | `fbad35f` | 2026-12-13 11:54:52 | A7: S-log como challenger en vivo (sello paralelo, H1-tiros-r3 con rezago de tiros, apilad |
| `5ee2a24` | `c510765` | 2026-12-13 11:32:00 | Fichas 008/009: revisión del resultado (declaración tardía del rezago de H1, submuestra po |
| `dd3d2da` | `c0c618a` | 2026-12-13 11:30:15 | Fichas 008 y 009: resultado de la prueba final (Bronce con reserva declarada; sin Plata ni |
| `4edf29d` | `7272bf1` | 2026-12-13 11:13:38 | Fichas de diseño 010 (A8, capa de noticias, solo en vivo) y 011 (A9, segundas divisiones y |
| `80f3c14` | `46b2e7d` | 2026-12-13 11:12:57 | Prueba final, fase B: resultado de la única mirada (Bronce: cumple; Plata: no; Oro: no apl |
| `2be2c8d` | `c695d4e` | 2026-12-13 11:12:23 | Prueba final: mirada 1 registrada antes de calcular métricas |
| `2377bf2` | `25f5003` | 2026-12-13 11:12:10 | Prueba final, fase A: predicciones 2024/25-2025/26 generadas con código congelado; solo co |
| `0e57183` | `78a4a6b` | 2026-12-13 11:00:40 | Prueba final: correcciones de protocolo de la auditoría (JSON con numpy.bool, registro de  |
| `e3028e3` | `888faa7` | 2026-12-13 10:46:55 | Fichas 007-009: resultados de validación y ensayo escritos y revisión final antes de la pr |
| `91a0cca` | `938ec98` | 2026-12-13 10:44:33 | Prueba final: ensayo general 2022/23-2023/24 (vía cerrada; reproducción de baselines exact |
| `ed5e6a4` | `396e33b` | 2026-12-13 13:43:31 | settle: liquidación y web 2026-12-13T13:43:31Z |
| `47e94c5` | `5f00b1d` | 2026-12-13 10:42:30 | A7: correcciones de la auditoría del vivo (historia sin huecos, decisión no futura, verifi |
| `0e054a1` | `c2b9764` | 2026-12-13 10:36:20 | A7: web estática (Astro + Tailwind + ECharts): portada, jornada, registro, modelo vs. merc |
| `6673a93` | `d9fce17` | 2026-12-13 10:34:48 | Ficha 007: resultado (no cumple; H2 no entra al combinador) y auditoría sin fuga |
| `1ef60ef` | `744d97b` | 2026-12-13 10:31:47 | Ficha 008: S-log declarado como modelo puro (validación 0,98699) y congelado en reports/mo |
| `55d52d5` | `486b637` | 2026-12-13 10:29:19 | Ficha 007: variables construidas y potencia (MDE ≈ 0,0024) antes de cruzar a validación |
| `0418f3b` | `a0b9ecb` | 2026-12-13 10:29:00 | Ficha 007: variables H2 (once probable, ausencias, expulsiones) con disponible_desde, comp |
| `a6480fd` | `b29828d` | 2026-12-13 10:26:10 | A7: pipeline en vivo (fixtures, predict con sello, settle con scores, export web; sin desc |
| `d4fef5e` | `4310d4c` | 2026-12-13 10:23:11 | Ficha 009: capa de mercado (M0/M1, regla H5, CLV, Kelly, azar) y tests; antes de correr |
| `b1bb246` | `013b71d` | 2026-12-13 10:21:51 | Ficha 008: apilador (S-log, S-cb + temperatura) walk-forward por temporada, selección e in |
| `104af98` | `a0291e4` | 2026-12-13 10:19:30 | Ficha 007 (H2, once probable con Transfermarkt) revisada antes de construir variables; 008 |
| `3f58731` | `04df7ff` | 2026-12-13 10:18:57 | Fichas 008 (combinador y modelo puro, protocolo de prueba final) y 009 (mezcla M0/M1, Plat |
| `d9c2788` | `b30f9bd` | 2026-12-13 10:16:15 | fuentes: LF; términos de Football-Data (sin automatización), calendario, Understat y ClubE |
| `67819ff` | `a1aab7c` | 2026-12-13 10:16:00 | A5: ingesta de Transfermarkt (CC0), 100 % emparejado 2012/13-2025/26, disponible_desde por |
| `01d7f98` | `4962805` | 2026-12-12 17:19:33 | Bitácora: sesión 3 (ficha 006 negativa) y punto de partida en A5 |
| `96681f2` | `7adae82` | 2026-12-12 17:19:16 | Ficha 006: resultado (no cumple; DC-tiros no se distingue de DC-005 de forma robusta), aud |
| `b9d765a` | `01f79ca` | 2026-12-12 17:10:22 | Ficha 006: parámetros de DC-tiros congelados (w_x 0,25; compuerta abierta por 0,0004), pot |
| `81ce9d6` | `b82dcbd` | 2026-12-12 17:05:53 | DC-tiros (ficha 006): término de tiros en dc_fair, disponible_desde D+3, grilla/predicción |
| `a1deda0` | `71c4904` | 2026-12-12 17:01:37 | Ficha 006 (tiros en Dixon-Coles) revisada antes del código |
| `af1a644` | `b1dfb07` | 2026-12-10 22:52:54 | Bitácora: punto de partida de la próxima sesión y notas de diseño de la ficha 006 |
| `32b8981` | `fec53ee` | 2026-12-10 22:25:32 | Bitácora: ficha 005 y A.9 |
| `f277785` | `a2614ed` | 2026-12-10 22:25:16 | Ficha 005: revisión final (lectura acotada, baselines de Bronce identificados con SHA-256, |
| `abd85d9` | `e9edb9e` | 2026-12-10 22:18:37 | Ficha 005: resultado (DC-005 congelado; H1-tiros no se distingue), correcciones de la audi |
| `4b085c6` | `1ef0435` | 2026-12-10 21:54:55 | Ficha 005: parámetros de DC-005 congelados (grilla solo en ajuste), antes de validar |
| `c2540d6` | `1db2e74` | 2026-12-10 21:03:27 | DC-005 (ficha 005): ventana y λ de ascendidos en dc_fair, grilla/predicción/informe separa |
| `47df175` | `b16c7dc` | 2026-12-10 21:00:38 | Ficha 005 (congelar baseline DC) revisada antes del código |
| `3d976f4` | `aa0ff26` | 2026-12-10 18:02:09 | Bitácora: sesión 2 (A4, fichas 003 y 004) |
| `8341bbc` | `392bd74` | 2026-12-10 18:01:46 | Ficha 004: correcciones de la revisión estadística (frase pública acotada, desviación decl |
| `9a048de` | `7e02e8c` | 2026-12-10 17:51:22 | Ficha 004: resultado y decisión; nota en ficha 003 |
| `2850e5b` | `9929e87` | 2026-12-10 17:51:12 | DC-justo: error si L-BFGS no converge, lista de equipos externa, test de fuga del mismo dí |
| `f8cbc0a` | `4c793d2` | 2026-12-10 17:23:26 | DC-justo (ficha 004): modelo, tests de fuga y script de comparación, antes de correr |
| `3580c5f` | `939b2c4` | 2026-12-10 17:21:30 | Ficha 004 (Dixon-Coles justo) antes del código |
| `de3d5bf` | `e81844f` | 2026-12-10 17:16:11 | Ficha 003: resultado, análisis exploratorios (make h1-explore), revisión estadística; PLAN |
| `bf65f8a` | `e757bc0` | 2026-12-10 17:05:57 | H1: correcciones de la auditoría (p bootstrap (k+1)/(B+1), guarda en prepare, lista de equ |
| `cd53cdc` | `7ed8c28` | 2026-12-10 15:57:50 | Normalizar finales de línea a LF en fuentes.md y h1.py |
| `020a715` | `e00f59f` | 2026-12-10 15:57:33 | fuentes: Understat en mantenimiento; The Odds API activa |
| `bf17216` | `c18a1f3` | 2026-12-10 15:57:26 | Ficha 003: script de comparación (Δ pareado, bootstrap de jornadas, Holm m=3) |
| `120d153` | `8b639c2` | 2026-12-10 15:56:59 | H1: filtro de estados (goles + tiros), tests de fuga y target make h1 |
| `810c0bd` | `901663a` | 2026-12-10 15:54:01 | Ficha 003: aclarar que la actualización incluye los estados de liga |
| `c9e99b8` | `8a6fd55` | 2026-12-10 15:53:55 | Ficha 003 (H1, modelo de estados) antes de escribir el modelo |
| `44e1870` | `bea7763` | 2026-12-10 15:45:23 | Bitácora: detalle A0 |
| `6f2657f` | `6f78851` | 2026-12-10 15:44:43 | Bitácora: A0 encendida |
| `50d6664` | `6cdd8f3` | 2026-12-10 15:43:58 | odds_snapshot: falla si la API devuelve error; strip de la clave |
| `b50b3ad` | `2434b6e` | 2026-12-10 15:42:52 | odds-snapshot: limpiar CR de la deploy key |
| `54fde0c` | `505ec07` | 2026-12-10 15:42:04 | odds-snapshot: deploy key al repo privado de datos, concurrencia y reintentos |
| `7cb58f8` | `3669bc4` | 2026-12-10 15:29:05 | Auditoría A2/A3: tests de fuga estrictos, disponibilidad de cuotas pre, Holm m=12, FLB con |
| `5ffd314` | `9ab11c4` | 2026-12-10 15:13:00 | A2/A3: CatBoost+pi, evaluación, estudio de mercado, recolector de cuotas, bitácora |
| `ef651bb` | `74985f1` | 2026-12-10 15:06:49 | A0/A1/A2: estructura, ingesta Football-Data, tabla maestra, ratings, baselines; fichas 001 |
