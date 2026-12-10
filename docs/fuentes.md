# Fuentes de datos

| Fuente | URL | Cobertura descargada | Histórico | Retraso | Términos | Estado |
|---|---|---|---|---|---|---|
| Football-Data | `https://www.football-data.co.uk/mmz4281/{AAAA}/{liga}.csv` | Top 5 (E0, SP1, I1, D1, F1), 2005/06 → 2026/27 (al 07/12/2026) | Resultados desde 1993/94 | Archivo de la temporada en curso se actualiza ~2 veces por semana | Uso particular; no comercial ni recolección masiva; no redistribuir. Descarga única por temporada cerrada, semanal para la actual | OK |
| ClubElo | `http://api.clubelo.com/{fecha o club}` | — | — | — | Libre con atribución | **Caído desde aquí el 10/12/2026** (timeout http/https; clubelo.com sí responde). Reintentar |
| Understat | `https://understat.com/` (vía `soccerdata.Understat` o propio) | — | 2014/15 → hoy, top 5 + RFPL | — | — | **En mantenimiento desde el 10/12/2026** ("We will come back soon" con HTTP 200 desde dos IP; el ingestor debe validar contenido, no solo el código HTTP). H1-xG espera |
| Transfermarkt | `dcaribou/transfermarkt-datasets` | — | — | Semanal | CC0 (verificar) | Pendiente (A5) |
| The Odds API | `https://api.the-odds-api.com/v4/` | — | Solo pago | En vivo | 500 créditos/mes gratis | OK: clave en secret `ODDS_API_KEY`; trae Pinnacle y Betfair Exchange (A0) |

## Football-Data: cobertura de cuotas verificada (top 5, `make data-report`)

| Dato | Temporadas con el dato |
|---|---|
| Cuotas "pre" (viernes/martes en la tarde) de casas individuales | 2005/06 → hoy |
| Promedio y máximo de mercado "pre" | 2005/06–2018/19 de BetBrain (`BbAv`, `BbMx`); 2019/20 → hoy `Avg`, `Max` |
| Pinnacle pre y cierre 1X2 (`PS*`, `PSC*`) | 2012/13 → 2024/25 completo; 2025/26 ~51 %; 2026/27 no existe |
| Cierre de otras casas, promedio y máximo (`*C*`) | 2019/20 → hoy |
| Betfair Exchange pre y cierre (`BFE*`, `BFEC*`) | **Solo desde 2024/25** (2025/26 ~94 %, 2026/27 100 %) |
| Línea de hándicap asiático pre | 2005/06 → hoy (`BbAHh` hasta 2018/19, `AHh` desde 2019/20) |
| Línea y cuotas de hándicap asiático de cierre | 2019/20 → hoy |
| Over/under 2,5 Pinnacle de cierre | 2019/20 → 2024/25 completo; 2025/26 ~51 % |
| Hora de inicio (`Time`) | 2019/20 → hoy |
| Tiros, córners, tarjetas | 2005/06 → hoy |
| xG (`HxG`, `AxG`) | 2026/27 |

Limpieza en la ingesta: 16 cuotas = 0 (faltantes codificados como cero) → NaN; 10 tríos con margen
negativo en una casa individual o promedio → NaN.
