# Fuentes de datos

| Fuente | URL | Cobertura descargada | Histórico | Retraso | Términos | Estado |
|---|---|---|---|---|---|---|
| Football-Data | `https://www.football-data.co.uk/mmz4281/{AAAA}/{liga}.csv` (redirige a `football-data.co.uk` sin `www`) | Top 5 (E0, SP1, I1, D1, F1), 2005/06 → 2026/27 (al 07/12/2026) | Resultados desde 1993/94 | "Al menos dos veces por semana (domingo y miércoles en la noche)" según data.php (13/12/2026); `Last-Modified` observado: lun 07/12/2026 23:29 GMT | **Términos (13/12/2026):** uso de particulares para predecir partidos de liga; no productos comerciales ni de entrenamiento de datos; **excluye bots, scrapers e IA automatizada**. Consecuencia: ninguna descarga automática (ni en GitHub Actions); refresco manual local; no redistribuir | OK, solo manual |
| ClubElo | `http://api.clubelo.com/{fecha o club}` | — | — | — | Libre con atribución | **Caído** (timeout el 10/12 y el 13/12/2026). Reintentar; el plan usa Elo propio |
| Understat | `https://understat.com/` (vía `soccerdata.Understat` o propio) | — | 2014/15 → hoy, top 5 + RFPL | — | — | **En mantenimiento** desde el 10/12/2026, confirmado el 13/12 ("We will come back soon" con HTTP 200, sin `teamsData`; el ingestor debe validar el contenido). H1-xG espera |
| Transfermarkt | `dcaribou/transfermarkt-datasets`: archivos `https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/{tabla}.csv.gz` (games, game_lineups, appearances, players, player_valuations, clubs, competitions); espejo en Kaggle `davidcariboo/player-scores` | Top 5 (E0, SP1, I1, D1, F1), 2012/13 → 2025/26: 25.241 partidos, 100 % emparejados con la maestra; alineaciones desde 2013/14 (2012/13 sin alineación); apariciones ~27-31 por partido; valoraciones desde 2001. **No existe 2026/27** | 2012/13 → 2025/26 | Dataset en pausa desde julio de 2026 (partidos hasta 06/07/2026, apariciones 28/06, valoraciones 12/06). Las alineaciones se publican ~1 h antes del partido: NO se conocen a las 12:00 UTC del viernes/martes; apariciones desde el día siguiente al partido; valor de mercado desde su fecha de valoración (+1 día por prudencia). Columnas de estado actual de `players` (club, valor, contrato) prohibidas en backtest | CC0-1.0 (verificada en el archivo LICENSE del repo, 13/12/2026: https://github.com/dcaribou/transfermarkt-datasets/blob/master/LICENSE). Sin scraping de transfermarkt.com; descarga única | OK: `python -m futbol.ingest.transfermarkt` (informe en `reports/cobertura_transfermarkt.md`) |
| The Odds API | `https://api.the-odds-api.com/v4/` | — | Solo pago | En vivo | 500 créditos/mes gratis | OK: clave en secret `ODDS_API_KEY`; trae Pinnacle y Betfair Exchange (A0). Endpoint `scores`: 2 créditos por liga con `daysFrom` (1–3 días), cubre las 5 ligas (verificado 13/12/2026) |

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

## Betfair Exchange: comisión
Supuesto de trabajo: 5 % (Market Base Rate estándar de deportes, sobre la ganancia neta por
mercado). **No verificado para Chile** (13/12/2026: sitios de soporte de Betfair inaccesibles desde
aquí; Chile no aparece como país restringido en listas no oficiales). Confirmarlo en "Rules" de un
mercado con cuenta propia.
