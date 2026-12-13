Hecho por Tomás Jarufe · tjarufe@usm.cl

# PLAN MAESTRO — Predicción de fútbol y de demanda eléctrica

Versión 3.3 · 10 de diciembre de 2026 (verificada contra las fuentes, sección 0.1; decisiones cerradas, sección 0.2; skills, sección 3.1)

> **Instrucción para Claude Code (leer primero).**
> Este archivo es la fuente de verdad de mis dos proyectos. Al iniciar una sesión nueva:
> 1. Lee este archivo completo.
> 2. **Pregúntame por cuál proyecto quiero partir (fútbol o demanda eléctrica) y no escribas código antes de que responda.** Mi orden previsto es fútbol primero y energía después.
> 3. Revisa `docs/BITACORA.md` del repo para saber en qué fase voy y continúa desde ahí.
> 4. Respeta las reglas de la sección 1. Si algo de este plan resulta ser falso al verificarlo (un endpoint, una columna, una fuente), corrige el plan y anótalo en la bitácora; no lo ignores en silencio.
> 5. La sección 0.1 dice qué está verificado y qué sigue abierto. Todo lo marcado **(verificar)** hay que confirmarlo contra la fuente antes de depender de ello.

---

## 0. Qué quiero lograr

Dos sistemas de predicción que funcionen de verdad, con métricas claras, registro público y una interfaz web bonita. No quiero una copia de modelos existentes: los modelos publicados son **la vara a superar y la fuente de piezas**, y mi aporte está en combinarlos de una forma que hoy no existe en público y en atacar los puntos donde los modelos actuales son débiles.

| | Proyecto A — Fútbol | Proyecto B — Demanda eléctrica |
|---|---|---|
| Qué predigo | Probabilidades de local / empate / visita, goles y hándicap | Demanda horaria del Sistema Eléctrico Nacional (SEN), con intervalos |
| Rival a vencer | El cierre del mercado sin margen: Pinnacle hasta 2024/25; Betfair Exchange y promedio de mercado desde 2025/26 | El pronóstico oficial del Coordinador Eléctrico Nacional |
| Meta ambiciosa | CLV positivo y estadísticamente significativo en un nicho definido | Menor error que el pronóstico oficial (MAPE mensual entre 1,9 % y 3,8 % según el mes) emitiendo a la misma hora que él |
| Cómo sé que funciona | Predicciones selladas antes del partido + cierre real | La demanda real se publica después y se compara sola |

**Honestidad sobre la ambición.** "Mejor que lo que existe" es una hipótesis que voy a poner a prueba, no un resultado garantizado. En fútbol, ganarle al cierre de Pinnacle en el mercado 1X2 de ligas grandes es lo más difícil que hay; por eso el plan busca el edge en lugares concretos (sección A.2) y define de antemano qué cuenta como éxito y qué cuenta como "no hay edge" (sección A.9). En energía la vara es clara: el Coordinador reporta un MAPE mensual de entre 1,9 % (verano) y 3,8 % (invierno), con días malos de 5 % a 10 %. No encontré ningún modelo público que se compare contra ese pronóstico en igualdad de información; el único repo chileno que encontré lo deja como tarea pendiente.

## 0.1 Estado de verificación (10 de diciembre de 2026)

Revisé cada dato del plan contra su fuente. Esto fue lo que cambió y lo que sigue abierto.

**Correcciones importantes de esta versión**

| Tema | Antes decía | Lo verificado |
|---|---|---|
| Rival en fútbol | Cierre de Pinnacle como referencia única | Football-Data avisa que desde el 23/07/2025 las cuotas de Pinnacle llegan desactualizadas; faltan en cerca de la mitad de 2025/26 y no están en 2026/27. La referencia pasa a ser una jerarquía (A.7) |
| "Cuotas de apertura" | Football-Data traía apertura y cierre | El primer juego de cuotas no es la apertura: se toma el viernes en la tarde (fin de semana) o el martes en la tarde (entre semana). Lo llamo **pre-cierre** |
| xG en Football-Data | No tenía | Agregó columnas `HxG`/`AxG`, pero recién desde 2026/27. Para historia sigue siendo Understat |
| Uso de Football-Data | Sin restricciones | Sus términos dicen que es para uso de particulares y no para productos comerciales ni recolección automatizada masiva. Ver A.3 |
| Vara en energía | MAPE oficial ~1,9–2,0 % | Eso es solo diciembre. En invierno llega a 3,1–3,8 %. Tabla completa en B.1.5 |
| "El oficial falla más en horas punta" | Afirmado | No es estable: la peor hora fue 21 h en agosto de 2025 y 18 h en septiembre, pero 16 h en julio y **12 h en enero y junio de 2026**. Queda como hipótesis por mes |
| Indicadores oficiales | MAPE | La norma técnica define RMSE, MAE y BIAS normalizados por la demanda máxima; los reportes mensuales usan MAPE. Calculo ambos |
| Hora de la compuerta | 08:30 | Los clientes envían sus proyecciones hasta las 08:00 y el Coordinador pronostica antes de las 09:00. Mi compuerta queda en **08:00** |
| Subagentes | Solo campo `model` | La documentación confirma `fable`, `opus`, `sonnet`, `haiku`, `inherit` y un campo `effort` |

**Verificado sin cambios:** eliminación del xG de FBref (20/01/2026); Understat y `soccerdata`; dataset de Transfermarkt (activo, actualización semanal, incluye alineaciones); pi-ratings (Constantinou y Fenton, 2013); Hegarty y Whelan (2025); Holmes y McHale (2024); Kaunitz et al. (2017); Walsh y Joshi (2024); resultados del Soccer Prediction Challenge 2023; guía de la API SIP v2 y sus recursos; definición oficial de demanda real; apagón del 25/02/2025; decreto de cambio de hora; capacidad de baterías y de net billing; participación de clientes libres; APIs de Open-Meteo; servicios web de la DMC; método ganador de la competencia IEEE post-COVID.

**Sigue abierto (no pude confirmarlo desde aquí)**

| Pendiente | Cómo resolverlo |
|---|---|
| Rutas vigentes de la API del Coordinador (v2 vs. v3) y su histórico | El portal no se deja leer de forma automática: entrar con mi cuenta y anotar en `docs/fuentes.md` |
| Si la demanda real incluye la carga de baterías | Ningún reporte lo dice. Prueba con datos (B.4.1) |
| Si `demanda_programada_sistema` es el pronóstico de D−1 | Reproducir el MAPE de un mes publicado |
| Hora exacta en que el Coordinador emite su pronóstico | La norma solo dice "antes de la etapa de programación". Preguntar por transparencia o inferir de la Base de Programación |
| Proveedor de cuotas en vivo con Pinnacle o Betfair Exchange | Probar los planes gratuitos el primer día |
| Acceso al histórico de Betfair desde Chile | Hay reportes de bloqueo por país; probar |
| Formato de los datos de la SEC (net billing) | Revisar al llegar a la fase B9 |

---

## 0.2 Decisiones tomadas

Donde el plan dejaba alternativas, quedó elegida la recomendada:

| Tema | Elegido | Por qué |
|---|---|---|
| Orden | Fútbol primero, energía después | Mejores datos y ciclo de validación más corto |
| Tablas | `pandas` + `duckdb` | Compatibilidad con las librerías del proyecto |
| Bayesiano | `numpyro` | Velocidad en modelos de estados |
| Boosting | CatBoost en fútbol, LightGBM en energía | Pocos datos y categorías vs. muchas filas |
| Calibración (fútbol) | Temperatura | Un parámetro; no sobreajusta |
| Cuotas en vivo | The Odds API | Documentada y con plan gratuito |
| Instante de predicción (fútbol) | Viernes y martes, 12:00 UTC | Coincide con las cuotas pre-cierre del histórico |
| GAM adaptativo | `pygam` + Kalman propio | Control total del filtro |
| Agregación de expertos | BOA | Robusto en la literatura de carga eléctrica |
| Red neuronal | N-HiTS | Liviana; inferencia en CPU |
| Modelo fundacional | Chronos-2 | Acepta covariables futuras |
| Intervalos | Regresión cuantílica + ACI | Se adapta cuando el sistema cambia |
| GPU | Kaggle | Gratis |
| Web | Astro + Tailwind + ECharts en GitHub Pages | Estático, sin servidor, mismo repo |
| Skill de diseño | taste-skill (`design-taste-frontend`) | La prefiero a `frontend-design` |
| Panel privado | Streamlit | Maduro y rápido de armar |
| Capa de noticias | `haiku`, local | Volumen alto, tarea simple, sin costo de API |
| Compuerta (energía) | 08:00 de D−1 | Igual o antes que el oficial |

Cualquiera se puede cambiar con una ficha de experimento que lo justifique.

---

## 1. Reglas que valen para los dos proyectos

1. **Cero fuga de datos (leakage).** Cada variable debe poder calcularse con información disponible *antes* del momento de la predicción. Toda tabla de features lleva una columna `disponible_desde` (timestamp) y hay un test automático que falla si una feature usa algo posterior al instante de predicción.
2. **Validación siempre temporal.** Nunca split aleatorio. Se usa walk-forward: entreno hasta T, predigo T+1, avanzo.
3. **Tres conjuntos separados en el tiempo:** entrenamiento, validación (para elegir modelos e hiperparámetros) y **prueba final intocable** (la última temporada / los últimos 12 meses). La prueba final se mira una sola vez por versión del modelo y cada mirada queda registrada en la bitácora.
4. **Baselines primero.** Ningún modelo complejo se acepta sin ganarle al baseline simple y al rival profesional en datos no vistos.
5. **Una mejora a la vez.** Cada variable o modelo nuevo es un experimento con hipótesis escrita antes de correrlo (`docs/experimentos/NNN-nombre.md`): qué espero, cómo lo mido, resultado, decisión. Así no me engaño probando 50 cosas y quedándome con la que salió bien por azar.
6. **Significancia, no anécdotas.** Las comparaciones entre modelos llevan intervalo de confianza por bootstrap (por bloques de jornada o de día) o test de Diebold-Mariano.
7. **Registro público sellado.** Cada predicción en vivo se guarda con fecha en el repo *antes* de conocerse el resultado (commit automático de GitHub Actions; el historial de Git es la prueba).
8. **Reproducible.** `uv` para dependencias, semillas fijas, datos crudos nunca se editan (`data/raw` es de solo lectura), todo paso es un comando del `Makefile`.
9. **Respeto a las fuentes.** Los datos crudos de terceros no se suben al repo público (`data/raw` va en `.gitignore`); se publican mis predicciones y métricas, y se cita cada fuente. Descargas con caché, pausas y baja frecuencia.
10. **Idioma y estilo.** Código y nombres de variables en inglés; documentación, bitácora e interfaz en español; textos en primera persona.

### Stack común

- **Python 3.12+**, `uv`, `pandas` (es lo que devuelven `soccerdata`, `penaltyblog` y Nixtla), `duckdb` + archivos Parquet como almacén y para las tablas grandes, `scikit-learn`, `lightgbm`, `catboost`, `optuna` (hiperparámetros), `shap`, `pytest`, `ruff`.
- **Bayesiano:** `numpyro` (modelos de estados; rápido con JAX).
- **Series de tiempo:** `statsforecast`, `mlforecast`, `neuralforecast` (Nixtla), `chronos-forecasting` (Chronos-2).
- **Fútbol:** `soccerdata`, `penaltyblog`.
- **Automatización:** GitHub Actions (repo público: gratis).
- **Web:** sitio estático (sección 2).

### Estructura de cada repo

```
proyecto/
├── PLAN.md                  ← este archivo (o la parte que corresponda)
├── CLAUDE.md                ← 10 líneas: "lee PLAN.md, pregunta por dónde partir, reglas"
├── Makefile
├── pyproject.toml
├── .claude/agents/          ← subagentes (sección 3)
├── .claude/skills/          ← skills propias (sección 3.1)
├── data/
│   ├── raw/                 ← descargas tal cual, con fecha de descarga
│   ├── interim/             ← limpio y unificado
│   └── features/            ← tablas de features con disponible_desde
├── src/<paquete>/
│   ├── ingest/              ← un módulo por fuente
│   ├── features/
│   ├── models/
│   ├── evaluation/
│   ├── live/                ← predicción en vivo y registro
│   └── export/              ← genera los JSON para la web
├── tests/                   ← incluye test_no_leakage.py
├── predictions/             ← registro público sellado (CSV/JSON por fecha)
├── docs/
│   ├── BITACORA.md          ← qué se hizo, qué se decidió, en qué fase voy
│   ├── experimentos/
│   └── MODEL_CARD.md
├── web/                     ← interfaz
└── .github/workflows/
```

---

# PROYECTO A — FÚTBOL

## A.1 Qué existe hoy (la vara)

| Enfoque | Qué hace | Resultado de referencia | Debilidad que voy a atacar |
|---|---|---|---|
| Elo / ClubElo | Rating por equipo según resultados | Baseline sólido | Ignora cómo se jugó y quién jugó |
| Dixon-Coles / Poisson bivariado | Modela goles con ataque/defensa por equipo y corrección para marcadores bajos | Estándar académico | Fuerzas casi estáticas; usa goles (ruidosos) |
| pi-ratings + CatBoost (Soccer Prediction Challenge 2023) | Ratings como features de gradient boosting | RPS ≈ 0,1925 y accuracy ≈ 55,8 % en el dataset del desafío (no comparable directo con otras ligas) | Solo resultados; sin xG, sin plantel, sin mercado |
| Berrar ratings / k-NN (DeepFoot) | Ratings ofensivo/defensivo con actualización logística | Top en predicción de marcador exacto 2023 | Igual que arriba |
| Modelo por jugadores (Holmes & McHale, 2024) | La fuerza del equipo sale de los jugadores que juegan | Retornos positivos en backtest con Kelly | Depende de ratings de un proveedor; no usa el mercado como señal |
| "Beating the bookies" (Kaunitz et al., 2017) | No modela fútbol: usa el promedio del mercado para detectar cuotas mal puestas en casas blandas | Rentable en simulación y con dinero real hasta que les limitaron las cuentas | No escala: las casas limitan a quien gana |
| Whelan y coautores (2023–2025) | Estudian eficiencia de mercados | 1X2 tiene sesgo favorito-longshot; el hándicap asiático es eficiente y no lo tiene | Hallazgo académico, nadie lo convirtió en un sistema público |
| Walsh & Joshi (2024) | Selección de modelos | Elegir por calibración rinde mucho más que elegir por accuracy | — (es un principio que adopto) |

Conclusión de la investigación: casi todos los modelos públicos hacen **una sola cosa** (ratings, o goles, o jugadores, o mercado). Ninguno público combina las cuatro capas con validación seria contra el cierre.

## A.2 Mi diseño propio: "modelo de tres capas + residuo de mercado"

Las cinco ideas que hacen distinto a este proyecto. Cada una es una hipótesis con su experimento.

**H1 — Fuerza de equipo como proceso latente alimentado por tiros, no por goles.**
Un modelo de espacio de estados bayesiano donde el ataque y la defensa de cada equipo evolucionan partido a partido (random walk), y la observación no es el marcador sino el xG tiro a tiro de Understat, **corregido por estado del partido** (un equipo que va ganando tira menos y concede más tiros: sin corregir, el xG castiga al que ganó temprano). El marcador real entra como segunda observación con menos peso. Esto junta lo mejor de Dixon-Coles (estructura de goles) con lo mejor del xG (menos ruido) y entrega incertidumbre por equipo.

**H2 — Capa de jugadores y disponibilidad.**
La fuerza del equipo se descompone en contribuciones de jugadores (xG, xA, xGChain por 90 de Understat; valor de mercado de Transfermarkt como prior para jugadores con pocos minutos). Con la alineación probable se calcula la fuerza *de ese once*, no la del equipo promedio. Aquí está el edge de tiempo: saber antes que el mercado cuánto vale una baja.

**H3 — Modelar el error del mercado, no el partido.**
Capa final: un meta-modelo cuyo objetivo es `resultado − probabilidad del mercado sin margen`. Sus variables son la discrepancia entre mi modelo y el mercado, el rango de cuota (sesgo favorito-longshot), la dispersión entre casas, el movimiento pre-cierre→cierre, la liga y la jornada. Pregunta que responde: *¿en qué tipo de partido el mercado se equivoca de forma sistemática y predecible?* Si la respuesta es "en ninguno", ese es el resultado honesto y también se publica.

**H4 — Coherencia entre mercados.**
La literatura dice que el hándicap asiático es eficiente y el 1X2 no. Entonces: de la línea asiática y del over/under de cierre se despejan los goles esperados implícitos de cada equipo (`penaltyblog.goal_expectancy_extended` hace algo así con 1X2 + O/U; hay que adaptarlo a AH + O/U), se reconstruye la grilla de marcadores y de ahí salen probabilidades 1X2 "limpias". Donde la cuota 1X2 de una casa se aleja de esa probabilidad hay una señal que no requiere saber nada de fútbol. Es la idea de Kaunitz llevada un paso más allá, usando el mercado más eficiente como ancla en vez del promedio.

**H5 — Apostar solo donde la incertidumbre lo permite.**
El modelo bayesiano entrega una distribución de cada probabilidad, no un número. Regla: hay "apuesta de papel" solo si la cuota disponible supera el valor justo con margen *también en el escenario pesimista* (por ejemplo, percentil 20 de mi probabilidad). Tamaño con Kelly fraccionado (¼) y mezcla con el mercado: `p_final = w·p_modelo + (1−w)·p_mercado`, con `w` aprendido en validación.

**Dónde busco el edge, en orden de probabilidad realista:**
1. Cuotas pre-cierre (uno o dos días antes del partido) y de casas blandas contra mi valor justo, medido con CLV.
2. Ligas con menos liquidez (segundas divisiones europeas, ligas "extra" de Football-Data).
3. Bajas y rotaciones detectadas antes de que la cuota se mueva (H2 + capa de noticias, fase A7).
4. Sesgos estructurales del 1X2 (H3, H4).
5. Cierre del mercado "sharp" en ligas top: improbable; lo mido igual porque es la vara.

## A.3 Datos: qué descargar, de dónde y cómo

| # | Dato | Fuente | Cómo | Cobertura | Para qué |
|---|---|---|---|---|---|
| 1 | Resultados, estadísticas y cuotas (1X2, O/U 2,5, hándicap asiático) | **Football-Data.co.uk** | CSV: `https://www.football-data.co.uk/mmz4281/{temporada}/{liga}.csv` (ej. `2425/E0.csv`); o `soccerdata.MatchHistory` | 22 divisiones europeas; resultados desde 1993/94; estadísticas en todas las divisiones desde 2017/18 | Base de todo; benchmark de mercado |
| 1b | Ligas "extra" | Football-Data, un archivo por liga con todas las temporadas (`new/{CÓDIGO}.csv`) | CSV | 16 ligas desde 2012/13 (Argentina, Brasil, México, MLS, Japón, países nórdicos, etc.): resultados y cuotas 1X2 de cierre | Nichos menos líquidos (fase A9) |
| 2 | Tiros con xG, coordenadas, minuto, situación; xG por partido y jugador | **Understat** | `soccerdata.Understat` (v1.9+) | 5 grandes ligas + liga rusa, desde 2014/15 | H1 y H2 |
| 3 | Elo histórico por fecha | **ClubElo** | `soccerdata.ClubElo` | Europa | Baseline; equivalencia entre ligas |
| 4 | Valores de mercado, planteles, alineaciones, apariciones, transferencias | **Transfermarkt** vía `dcaribou/transfermarkt-datasets` | Archivo DuckDB/CSV, actualización semanal | 79.000+ partidos, 37.000+ jugadores, 1,8 millones de apariciones | Prior de jugadores; fuerza del once (H2) |
| 5 | Alineaciones y minutos | Transfermarkt (4) y Understat (jugadores por partido) | — | Top 5 | H2 |
| 6 | Cuotas en vivo y su trayectoria | **Recolector propio** con un agregador: **The Odds API** (gratis 500 créditos/mes; histórico solo de pago; cubre también la liga chilena). Segunda opción solo si confirmo que trae Betfair Exchange o Pinnacle: OddsPapi (gratis 250 consultas/mes) **(verificar)** | Workflow programado | Desde que lo encienda | CLV real, H3, H4. **Encenderlo el día 1** |
| 7 | Cuotas de exchange históricas | Columnas `BFE*` de Football-Data; Betfair Historical Data plan Basic (gratis, 1 min) **(verificar acceso desde Chile: hay reportes de bloqueo por país)** | — | — | Segundo benchmark "sharp" |
| 8 | Eventos detallados | StatsBomb Open Data (`statsbomb/open-data`) | GitHub | Competiciones sueltas | Modelo propio de xG (opcional) |
| 9 | Calendario, descanso, viajes | Derivado de (1) + coordenadas de estadios | cálculo propio | — | Fatiga |

**Cómo son las cuotas de Football-Data (verificado en su documentación):**
- **Dos juegos de cuotas desde 2019/20.** El primero se recoge después de la apertura del mercado: viernes en la tarde para partidos de fin de semana y martes en la tarde para los de entre semana. El segundo son las cuotas de cierre, con una `C` en el nombre de la columna. Antes de 2019/20 solo existe el primer juego, salvo Pinnacle.
- **Cierre de Pinnacle 1X2 desde 2012/13.**
- **Aviso sobre Pinnacle:** desde el 23/07/2025 su API pública es poco confiable y sus cuotas quedan desactualizadas respecto de las demás casas; Football-Data las excluyó de sus promedios y máximos. En la práctica faltan en cerca de la mitad de los partidos de 2025/26 y no aparecen en 2026/27.
- **Columnas:** 1X2 `B365H/D/A`, `PSH/PSD/PSA` (Pinnacle), `BFEH/D/A` (Betfair Exchange), `MaxH/D/A`, `AvgH/D/A`; cierre con `C` (`PSCH`, `BFECH`, `AvgCH`, `B365CH`). Goles: `B365>2.5`, `P>2.5`, `Max>2.5`, `Avg>2.5` y sus `<2.5`. Hándicap: `AHh` (línea, desde 2019/20), `B365AHH/AHA`, `PAHH/PAHA`, `MaxAHH`, `AvgAHH`; cierre `AHCh`, `PCAHH`… Estadísticas: `HS`, `AS`, `HST`, `AST`, `HC`, `AC`, `HF`, `AF`, `HY`, `AY`, `HR`, `AR`, y desde 2026/27 `HxG`, `AxG`.
- Las columnas cambian entre temporadas: el lector debe elegir por temporada lo que exista y registrar la cobertura.
- Fechas en formato día/mes/año y horas en hora del Reino Unido: convertir a UTC en la ingesta.

**Términos de uso de Football-Data.** El sitio dice que los datos son para uso de particulares, con fines de predicción de partidos, y no para productos comerciales ni para recolección automatizada masiva. Consecuencias para mi proyecto: descargo cada archivo una sola vez y lo guardo en caché (las temporadas cerradas no cambian; la actual, una vez por semana); no redistribuyo los CSV; el repo público contiene mi código, mis predicciones y mis métricas; cito la fuente. Si el proyecto llegara a ser comercial, habría que contratar un proveedor de datos.

**Otros avisos:**
- **FBref ya no sirve para xG:** Opta cortó el suministro y FBref eliminó sus estadísticas avanzadas el 20 de enero de 2026. Cualquier tutorial anterior que lo use está obsoleto.
- **Nombres de equipos** distintos en cada fuente: `data/reference/team_map.csv` (tabla maestra de equivalencias) y un test que falla si aparece un equipo sin mapear.
- **Ligas para partir:** Premier League, LaLiga, Serie A, Bundesliga, Ligue 1 (tienen xG). Segunda etapa: segundas divisiones europeas y ligas extra, donde el modelo corre con resultados, tiros básicos y mercado.
- **Ventanas:** 2014/15 → hoy para el modelo con xG; 2012/13 → 2024/25 para el estudio de eficiencia con cierre de Pinnacle; 2019/20 → hoy para todo lo que necesite pre-cierre y cierre de varias casas.
- **Liga chilena:** no está en Football-Data. The Odds API la cubre en vivo (histórico de pago desde junio de 2022). Es una liga poco líquida, interesante como nicho futuro, pero sin histórico gratis de cuotas.

## A.4 Limpieza y tabla maestra

1. Una fila por partido con `match_id` propio estable (liga + temporada + fecha + local + visita).
2. Fechas con hora de inicio en UTC (Football-Data trae `Time` solo en temporadas recientes).
3. Quitar margen a las cuotas con tres métodos y compararlos: multiplicativo, potencia y **Shin** (el que mejor funciona según la literatura). Todo con `penaltyblog.implied`.
4. Auditoría de datos: marcadores vs. suma de goles de tiros de Understat, partidos duplicados, partidos aplazados, cuotas imposibles (< 1,01), márgenes negativos.
5. Reporte automático de calidad (`make data-report`) con conteos por liga/temporada y % de faltantes por columna.

## A.5 Variables (todas con `disponible_desde`)

**Fuerza:** Elo propio (con margen de goles y ventaja de local por liga), pi-ratings, Berrar ratings, salidas del modelo de estados H1 (ataque, defensa, y su desviación estándar).
**Rendimiento reciente:** xG a favor/en contra con decaimiento exponencial (probar vidas medias de 5, 10, 20 partidos), xG sin penales, xG corregido por estado del partido, diferencia goles − xG (suerte que debería revertir), tiros y tiros al arco.
**Plantel (H2):** suma ponderada por minutos esperados del aporte de los once probables, valor de mercado del once vs. del plantel, minutos acumulados en los últimos 14 días, número de titulares habituales ausentes.
**Contexto:** días de descanso de cada equipo, partido europeo antes/después, distancia de viaje, tramo de temporada, técnico nuevo (partidos desde el cambio), recién ascendido, motivación (distancia en puntos a objetivos con partidos restantes).
**Mercado (solo para H3/H4):** probabilidad sin margen de pre-cierre y cierre, movimiento entre ambas, dispersión entre casas, goles esperados implícitos de AH + O/U.
**Regla de oro:** las variables de mercado de cierre **no** entran al modelo que decide una apuesta de papel hecha antes del cierre. Hay dos modelos distintos según el instante de decisión: "T−24 h" y "cierre".

## A.6 Modelos, en el orden en que se construyen

| Nivel | Modelo | Rol |
|---|---|---|
| 0 | Frecuencias históricas (siempre local) · Elo simple | Piso |
| 0 | **Mercado sin margen (cierre de referencia, ver A.7)** | Techo de referencia |
| 1 | Dixon-Coles con decaimiento temporal · Poisson bivariado (`penaltyblog`) | Baseline estadístico serio |
| 1 | CatBoost sobre pi-ratings (réplica del ganador 2023) | Baseline de ML a superar |
| 2 | **H1:** espacio de estados bayesiano sobre xG corregido (`numpyro`) | Núcleo propio |
| 2 | **H2:** capa de jugadores → fuerza del once | Núcleo propio |
| 3 | Gradient boosting con **CatBoost** con todas las variables no-mercado, objetivo multiclase y también regresión de goles de cada equipo | Combinador |
| 3 | Ensamble por apilamiento (stacking) con pesos aprendidos walk-forward | Predicción final "pura" |
| 4 | Calibración por **temperatura** (un solo parámetro, apta para pocos datos), ajustada solo en validación | Obligatoria |
| 5 | **H3:** meta-modelo del residuo de mercado · **H4:** valor justo desde AH + O/U | Capa de edge |
| 6 | **H5:** regla de decisión con incertidumbre + Kelly fraccionado | Estrategia |

Selección de modelos por **log-loss y calibración**, nunca por accuracy.

## A.7 Validación: cómo sé que funciona

**Esquema temporal.**
- Entrenamiento inicial: 2014/15–2018/19.
- Validación walk-forward jornada a jornada: 2019/20–2023/24 (aquí se elige todo).
- **Prueba final intocable: 2024/25 y 2025/26.** Mirada una sola vez el 2026-12-13 (fichas 008 y 009); no se vuelve a mirar.
- En vivo: 2026/27 desde que se encienda el registro. El tramo 15/08–07/12/2026 se evaluó en retrospectiva una sola vez (ficha 012); los sellos corren desde el 15/12.

**Cierre de referencia (jerarquía, se usa el primero disponible por partido y se registra cuál fue):**
1. Pinnacle de cierre (`PSC*`), solo hasta 2024/25. En 2025/26 se descarta aunque exista, por el aviso de datos desactualizados.
2. Betfair Exchange de cierre (`BFEC*`), con la cuota cruda: la probabilidad justa de referencia no lleva comisión, porque no apuesto en el exchange. La comisión (5 %, por confirmar para Chile) solo se descuenta del ROI de una apuesta tomada en el exchange. Corregido el 2026-12-13 (ficha 009); el código ya lo hacía así desde la sesión 1.
3. Promedio de mercado de cierre (`AvgC*`).
4. En vivo: el último precio de mi propio recolector antes del inicio.
Cada resultado se reporta por separado para la parte "con Pinnacle" (2024/25) y "sin Pinnacle" (2025/26), porque no son comparables. La validación 2019/20–2023/24 usa Pinnacle.
- 2019/20 y 2020/21 (pandemia, sin público): marcar con variable y revisar la ventaja de local aparte.
- **Instante de decisión del backtest:** las cuotas pre-cierre de Football-Data (viernes o martes en la tarde) fijan el momento "T−24/48 h". Mi modelo solo puede usar lo conocido hasta ese instante, y el CLV se mide entre esa cuota y el cierre.

**Métricas de predicción (todas contra el mercado):**
- Log-loss, Brier multiclase y **RPS** (penaliza menos confundir empate con victoria que victoria con derrota).
- Curva de calibración y ECE, por resultado y por rango de probabilidad.
- "Skill vs. mercado": `1 − logloss_modelo / logloss_mercado`, con IC por bootstrap de jornadas.
- Desglose por liga, temporada, tramo de temporada, rango de cuota y tamaño de la discrepancia con el mercado.

**Métricas de edge:**
- **CLV (closing line value):** `cuota_tomada / cuota_cierre_justa − 1`, promedio e IC. Es la métrica principal: tiene mucha menos varianza que la ganancia.
- ROI y rendimiento simulado con stake plano y con ¼ Kelly; drawdown máximo; número de apuestas.
- Test contra azar: comparar con 2.000 estrategias aleatorias sobre los mismos partidos (como Kaunitz).
- Experimento a replicar con cuidado: un análisis público no revisado por pares reporta que el cierre de Pinnacle estuvo bien calibrado hasta 2022/23 y mostró sesgo contra los longshots en 2023/24–2025/26. Puede ser real o un efecto de los datos desactualizados; se prueba separando por temporada y por fuente.
- Realismo: usar la cuota de una casa concreta o el promedio, **no** `Max` (la cuota máxima histórica casi nunca se puede tomar de verdad). Reportar también con `Max` como cota superior.

**Cuánta evidencia hace falta.** Con cuotas cercanas a 2,0 la desviación por apuesta es ≈ 1 unidad; para distinguir un ROI de 2 % del azar con 95 % de confianza hacen falta alrededor de (1,96 / 0,02)² ≈ 9.600 apuestas. Con CLV bastan unos cientos. Por eso el veredicto se basa en CLV y el ROI es acompañamiento.

**Auditoría de leakage (obligatoria antes de creer cualquier resultado bueno):**
- Test automático de `disponible_desde`.
- "Prueba del futuro falso": desordenar las fechas dentro del test y confirmar que el modelo *no* mejora.
- Si un modelo supera al cierre de referencia en log-loss en ligas top, **asumir que hay un error hasta demostrar lo contrario** y pasarlo al subagente auditor (sección 3).

## A.8 Operación en vivo y mejora continua

**Workflows de GitHub Actions:**
- `odds-snapshot` (varias veces al día): guarda cuotas actuales → `data/raw/odds_snapshots/`.
- `predict` (**viernes y martes a las 12:00 UTC**, antes de la hora en que Football-Data toma las cuotas pre-cierre, para que el vivo y el backtest decidan en el mismo instante): actualiza datos, recalcula ratings, genera predicciones, las escribe en `predictions/AAAA-MM-DD.json` y hace commit. **Ese commit es el sello.**
- `settle` (diario): trae resultados y cuotas de cierre, calcula log-loss, CLV y saldo de papel, actualiza los JSON de la web.
- `retrain` (semanal: ratings; mensual: boosting y stacking; por temporada: revisión completa).

**Monitoreo:**
- Log-loss móvil del modelo vs. mercado; alerta si la calibración se degrada.
- Deriva de variables (distribución actual vs. entrenamiento).
- Registro de versiones: cada predicción guarda `model_version`.

**Ciclo de mejora (champion / challenger):**
1. Idea → ficha de experimento con hipótesis y métrica.
2. Backtest walk-forward en validación.
3. Si mejora con IC que excluye el cero → pasa a "challenger" y predice en vivo en paralelo, sin afectar el registro oficial.
4. Tras N jornadas, si sostiene la mejora → reemplaza al "champion". Se anota en `docs/BITACORA.md` y en la página de versiones de la web.
5. Análisis de errores mensual: los 20 partidos donde más me alejé del cierre, ¿quién tenía razón y por qué?

## A.9 Criterios de éxito y de abandono (escritos antes de empezar; Bronce redefinido el 2026-12-10, antes de cualquier mirada a la prueba final)

| Nivel | Criterio (en prueba final + en vivo) |
|---|---|
| Bronce | Mi modelo "puro" (sin variables de mercado), declarado por nombre y commit antes de `/prueba-final`, supera en la **primera y única** mirada a **todos** los baselines congelados (código e hiperparámetros fijos, identificados por commit y archivo de parámetros en la ficha 005): Dixon-Coles de referencia, DC-justo (ficha 004), DC-005 (ficha 005) y CatBoost + pi. En cada caso, IC 95 % de Δ log-loss entero bajo cero (bootstrap de bloques de fecha de decisión, percentil, B = 2.000, semilla 0) y Δ RPS ≤ 0. Las versiones posteriores no pueden reclamarlo sobre la misma muestra. Muestra: partidos de 2024/25–2025/26 con resultado y cierre de referencia; un NaN del modelo declarado no reduce la muestra. Cambio del 2026-12-10 (ficha 005; después de ver validación, antes de la prueba final): antes eran dos baselines y se pedía el IC también en RPS. Potencia: con ≈ 3.500 partidos y la dispersión de H1-tiros en validación, el 80 % exige ≈ 0,0035 contra DC-justo y DC-005, ≈ 0,004 contra el de referencia y ≈ 0,006 contra CatBoost + pi, y la conjunción tiene menos; si no pasa, reporto los IC y no concluyo que no hay ventaja |
| Plata | Queda a menos de 1 % del log-loss del cierre de referencia y mejora al mercado cuando se mezcla con él (`w > 0` significativo) |
| Oro | CLV promedio > 0 con IC al 95 % que excluye el cero en ≥ 500 apuestas de papel en un nicho definido de antemano |
| Platino | Lo anterior sostenido una temporada completa en vivo con registro sellado |

**Criterio de "no hay edge":** si tras una temporada en vivo el CLV no se distingue de cero en ningún nicho predefinido, lo publico tal cual. Buscar nichos después de ver los datos hasta que alguno dé positivo no cuenta: los nichos se declaran antes.

## A.10 Fases

| Fase | Entregable | Hecho cuando… |
|---|---|---|
| A0 | Repo, estructura, CI, **recolector de cuotas encendido** | El workflow guarda snapshots solo |
| A1 | Ingesta de Football-Data + ClubElo, tabla maestra, reporte de calidad con cobertura de cada casa por temporada | Top 5 ligas 2005–hoy cargadas y auditadas |
| A2 | Mercado sin margen + baselines (Elo, Dixon-Coles, CatBoost+pi) + marco de evaluación | Tabla comparativa reproducible con `make eval` |
| A3 | Estudio de eficiencia de mercado: sesgo favorito-longshot, pre-cierre vs. cierre, 1X2 vs. hándicap (H4) | Informe con resultados y significancia. **Primer post de LinkedIn** |
| A4 | Ingesta Understat + modelo de estados H1 | H1 supera a Dixon-Coles en validación. **Cumplido el 2026-12-10 con H1-tiros** (tiros de Football-Data; ficha 003), porque Understat está en mantenimiento. La ingesta de Understat y las variantes xG quedan pendientes y se corren cuando vuelva |
| A5 | Capa de jugadores H2 | Mejora medible al añadir el once. **Hecha el 2026-12-13, negativa** (ficha 007): con Transfermarkt (CC0), el once probable (valor, ausencias, expulsiones) no se distingue de DC-005 recalibrado (Δ = −0,0005 [−0,0016; +0,0006]). Transfermarkt está detenido desde julio de 2026, así que no sirve en vivo |
| A6 | Combinador, calibración, H3, H5 | Evaluación en prueba final (una sola vez). **Hecha el 2026-12-13** (fichas 008 y 009): modelo puro S-log (apilamiento logístico). Prueba final mirada una vez: **Bronce**, confirmado por la corrida correctiva S-log-r3 (−0,00513 [−0,00788; −0,00246] contra DC-005); **sin Plata ni Oro** (w < 0: el mercado corrige mis desvíos). Muestra nueva 2026/27 (ficha 012): no se distingue del cierre de las casas |
| A7 | En vivo: workflows, registro sellado, web | Una jornada completa predicha y liquidada sola. **Encendido el 2026-12-13:** predict, settle y la web en GitHub Pages; champion DC-005 y challenger S-log. Cumplido cuando se liquide la primera jornada sola |
| A8 | Capa de noticias con LLM (bajas, rotaciones) evaluada **solo en vivo** | Experimento de 8+ jornadas con y sin la capa. Diseñada (ficha 010), sin correr |
| A9 | Segundas divisiones y otros mercados (O/U, AH) | Nichos declarados y medidos. Diseñada (ficha 011), sin correr |

Nota sobre A8: un LLM no se puede validar con partidos pasados porque puede conocer los resultados por su entrenamiento. Solo cuenta la evaluación hacia adelante.

---

# PROYECTO B — DEMANDA ELÉCTRICA DEL SEN

## B.0 Resumen en una página

- **Qué predigo:** la demanda horaria agregada del Sistema Eléctrico Nacional para el día siguiente, con intervalos de confianza, emitida a la misma hora y con la misma información pública que tiene el Coordinador.
- **Rival:** el **Pronóstico Centralizado de Demanda** del Coordinador Eléctrico Nacional, que es el que se usa para programar la operación del país.
- **La vara, con números oficiales:** MAPE mensual de **1,9 % en verano a 3,8 % en invierno** (tabla en B.1.5). Los días malos llegan a 5–10 %.
- **Dónde está la oportunidad:** cambios bruscos de temperatura, feriados y vísperas, caídas repentinas del consumo industrial, y la transformación del sistema (baterías, solar en techos, data centers). En 2026 la peor hora del oficial pasó a ser el mediodía.
- **Mi diseño:** un modelo por componentes (regulado, industrial, solar detrás del medidor, baterías), que se adapta en línea con filtro de Kalman y combina varias familias de modelos con agregación de expertos, evaluado con el clima que de verdad se conocía a la hora de pronosticar.

---

## B.1 Cómo funciona el problema real (lo que hay que entender antes de modelar)

### B.1.1 Qué hace el Coordinador

- Por reglamento (Decreto 125, arts. 77 y 83) debe elaborar una proyección centralizada de demanda, calcular índices de desviación y publicar reportes periódicos. Tiene un equipo dedicado a pronósticos de corto plazo desde enero de 2020; hay reportes mensuales de desempeño desde 2020.
- **Qué recibe (Norma Técnica, Título 2-15):** las distribuidoras envían cada día, hasta las 08:00, su proyección de consumo con horizonte de al menos 10 días, separada en clientes libres y regulados. Los clientes libres conectados a transmisión envían la suya los días hábiles hasta las 08:00, por barra.
- **Qué produce:** una proyección centralizada con horizonte de al menos 10 días, que corre al menos una vez al día **antes de que parta la etapa de programación**. La modelación del programa diario empieza a más tardar a las 09:00 y sus resultados se publican a más tardar a las 18:00. Los reportes describen el pronóstico como un vector horario de 168 horas del que se evalúan las primeras 24.
- **Insumos que declara:** demanda histórica, tipos de clientes, tipo de día, estación y clima (temperatura, precipitación). No dice qué modelo usa. En 2025 y 2026 menciona ajustes al modelo y que evalúa mejoras para días atípicos: **el rival mejora con el tiempo**.
- **Qué publica:** la proyección usada en cada etapa forma parte de la Base de Programación, y la norma lo obliga a guardar una base de datos de proyecciones y al menos 10 años de consumos reales.
- **Cómo define "demanda real":** una estimación del consumo de clientes libres y regulados, calculada como la **generación bruta de todas las centrales informada por la plataforma de operación real, menos flujos en ciertas subestaciones**. Es una demanda derivada de la generación, no una suma de medidores, y queda **sujeta a ajustes posteriores** según el balance físico definitivo.
- **Cómo se mide a sí mismo:** la norma define RMSE, MAE y BIAS del error agregado, normalizados por la demanda máxima horaria del período. Los reportes mensuales usan MAPE y un gráfico de sesgo.

**Ventaja informativa del Coordinador que yo no tengo:** las proyecciones que le envían clientes libres y distribuidoras (por ejemplo, una minera que avisa una mantención). Mi contrapeso son mejores métodos, más variables públicas y adaptación diaria.

### B.1.2 La consecuencia más importante: la "compuerta" de información

Si el pronóstico oficial se emite en la mañana de D−1, al pronosticar la hora 21 del día D **no conoce la demanda de las 21 h de D−1**. Lo último completo que tiene es D−2, más unas pocas horas de la madrugada de D−1.

Casi todos los proyectos públicos (incluido el repo chileno que encontré, con MAPE 2,25 %) usan como variable "la demanda de hace 24 horas". Eso es información que el Coordinador no tiene al emitir, así que compararse así contra el oficial sería trampa.

**Regla del proyecto (compuerta):** mi pronóstico para el día D se emite a las **08:00 de D−1** (hora local) y solo usa:
- demanda real hasta las 23:59 de D−2, más lo que esté publicado de la madrugada de D−1 (provisorio);
- la última corrida de pronóstico meteorológico ya publicada a esa hora;
- calendario y eventos conocidos.

Eso equivale a pronosticar entre 16 y 40 horas hacia adelante, el mismo planteamiento de la competencia IEEE de pronóstico day-ahead. La hora exacta de emisión del oficial no está en la norma: hay que confirmarla y, si es anterior a las 08:00, adelantar mi compuerta.

Además del pronóstico "con compuerta" (el que compite), reporto variantes informativas: con rezago de 24 h (para comparar con la literatura) e intradía.

### B.1.3 De qué está hecha la demanda chilena

- **Más del 60 % del consumo es de clientes libres** (minería y gran industria); los regulados bajaron de ~53 % en 2000 a **38 % en 2025** (30.465 GWh).
- La parte industrial es casi plana y no depende del clima, pero tiene caídas bruscas por mantenciones, fallas y paros. La parte regulada es la que sigue a la temperatura, la hora y el calendario.
- **Crecimiento bajo y cambiante:** 2,1 % anual promedio en 2021–2025, caída de 0,2 % en 2025 y 0,9 % proyectado para 2026. El máximo horario de 2025 fue de 12.397,5 MWh/h.
- **Sensibilidad al frío:** el reporte de junio de 2026 atribuye a una máxima de 9 °C un aumento de consumo de unos 1.000 MW.
- **Dos regímenes en el año:** en verano el calor corre el peak hacia la tarde; en invierno está en la tarde-noche.

### B.1.4 Cuatro particularidades de Chile que casi ningún modelo genérico considera

1. **Control de horas punta.** Entre abril y septiembre, de 18 a 22 h, los clientes con medición de potencia pagan caro su consumo máximo, así que lo reducen en esa franja. Es un cambio de comportamiento con fecha y hora exactas. Ha tenido excepciones (en 2020 se excluyeron abril y mayo; en 2021 rigió solo en junio y julio) y la CNE publicó en septiembre de 2026 un estudio para redefinir el período de control, así que **la regla puede cambiar**.
2. **Baterías a escala de sistema.** Había 3.672 MW y 17.202 MWh de almacenamiento operando en octubre de 2026, con otros 4.837 MW en construcción. Cargan en horas de sol y descargan en la tarde-noche. Frente a un máximo de demanda de ~12.400 MWh/h, su carga puede ser una fracción enorme del mediodía. **Pregunta crítica:** ¿la "demanda real" incluye la carga de baterías como consumo? Como se calcula desde la generación bruta, es posible. Los reportes del pronóstico no mencionan baterías ni una sola vez. Si la respuesta es sí, la serie tiene un cambio estructural fuerte desde 2024.
3. **Solar detrás del medidor.** La generación distribuida (net billing) alcanzó 466,7 MW en abril de 2026, con un crecimiento de 42 % en 12 meses. No se mide como generación: aparece como menos demanda al mediodía en días despejados, y crece cada mes.
4. **Cambio de hora.** Chile continental adelanta el reloj el primer sábado de septiembre y lo atrasa el primer sábado de abril (Decreto 98 de 2026, vigente hasta abril de 2029; próximo cambio: 3 de abril de 2027). Aysén y Magallanes no cambian, pero son sistemas eléctricos separados del SEN. El comportamiento humano sigue la hora local y el sol sigue la hora UTC: se necesitan las dos.

Otros cambios de fondo: data centers (el Coordinador estima que pasen de 325 MW en 2025 a ~1.200 MW en 2030), electromovilidad y migración de clientes regulados a libres (el umbral bajó a 300 kW en 2025).

### B.1.5 Radiografía del pronóstico oficial (lo que ya dicen sus reportes)

MAPE mensual de las primeras 24 horas, según los reportes del Coordinador:

| Mes | Año anterior | Año del reporte | Peor hora | Peor día y causa declarada |
|---|---|---|---|---|
| Dic 2024 | 2,0 % (2023) | **1,9 %** | 15 h (2,28 %) | 4,17 %: cambio brusco de temperatura |
| Ene 2026 | 1,9 % (2025) | **2,5 %** | 12 h (3,46 %) | 5,04 %: máxima atípicamente baja (22 °C), sobreestimó |
| Mar 2025 | — | — | 24 h (3,07 %) | — |
| May 2026 | 2,2 % (2025) | **2,8 %** | 24 h (3,22 %) | 8,37 %: feriado del 21 de mayo con temperaturas extremas; pocos datos de días así |
| Jun 2025 | 2,7 % (2024) | **2,5 %** | 16 h (3,25 %) | 5,83 %: una limitación de transmisión redujo el consumo *registrado* en el norte |
| Jun 2026 | 2,5 % (2025) | **2,3 %** | 12 h (2,87 %) | 4,76 %: máxima de 9 °C, consumo +1.000 MW, subestimó |
| Jul 2025 | 2,8 % (2024) | **3,1 %** | 16 h (4,56 %) | 7,25 %: caída brusca del consumo entre días laborales |
| Ago 2025 | 3,8 % (2024) | **3,3 %** | 21 h (4,76 %) | 10,36 %: consumo cayendo varios días hábiles seguidos |
| Sep 2025 | 2,5 % (2024) | **3,1 %** | 18 h (3,74 %) | 6,12 %: la baja de Fiestas Patrias se adelantó al día 16 |

Lo que se aprende de esta tabla:
1. **El error es estacional:** cerca de 2 % en verano y sobre 3 % en invierno. El promedio anual ronda 2,5 %.
2. **Cinco causas se repiten** en los peores días: choque de temperatura; feriados y vísperas; caídas bruscas y persistentes del consumo (industrial); artefactos de medición (la demanda se deriva de la generación, así que una restricción de transmisión la altera); y días raros con poca historia.
3. **En 2026 la peor hora se movió al mediodía** (12 h en enero y en junio). Es compatible con el efecto del solar distribuido y de las baterías, pero es una hipótesis mía, no algo que el reporte diga.
4. **Los mejores días rondan 0,7–1,5 %:** ese es el piso práctico en condiciones normales.
5. **Los reportes traen erratas** (textos que contradicen sus gráficos, fechas equivocadas). Sirven como referencia, pero los números definitivos se recalculan con los datos.
6. El último reporte publicado que encontré es el de junio de 2026.

**Tarea de la fase B3:** leer los ~80 reportes mensuales (2020–2026) y armar `data/reference/mape_oficial.csv` con mes, MAPE, peor hora, peor día y causa. Es la tabla contra la que valido mis cálculos y el mapa de dónde atacar.

---

## B.2 Qué existe hoy (la vara)

| Referencia | Qué hace | Resultado | Qué le falta |
|---|---|---|---|
| **Pronóstico Centralizado del Coordinador** | Vector de 168 h emitido en D−1 con historia, tipos de cliente, tipo de día y clima | MAPE mensual entre 1,9 % y 3,8 % según el mes; peores horas entre 2,3 % y 4,8 %; peores días de 4 % a 10 % | No publica modelo ni intervalos de confianza; sufre con choques de temperatura, feriados, caídas industriales y días atípicos |
| Repo público `pronostico-demanda-chile` | LightGBM con rezagos de 24/48/168 h, grados-día y feriados | MAPE 2,25 % (2018–2024) vs. 3,48 % del ingenuo semanal; no declara su partición | Usa rezago de 24 h (más información que el oficial), generación como aproximación, temperatura de ayer, 3 ciudades, sin intervalos, sin comparar con el oficial |
| GEFCom2014 / GEFCom2017 | Competencias mundiales de pronóstico probabilístico | Ganan regresión cuantílica, GAM y boosting con buen tratamiento de temperatura; el "vanilla benchmark" de Tao Hong es el baseline clásico | Contexto de EE. UU., sistemas estables |
| Competencia IEEE DataPort post-COVID (2021) | Day-ahead con 16–40 h de anticipación en un sistema que cambiaba | **1.er lugar: modelos de espacio de estados (GAM adaptado con filtro de Kalman) + agregación de expertos** (de Vilmarest y Goude, EDF). 3.er lugar: agregación en línea de muchos modelos (Ziel) | Es la referencia directa para un sistema que cambia, como el chileno hoy |
| BigDEAL Challenge 2022 | Magnitud, hora y forma del peak diario | Ensambles de modelos horarios; la elección de la fuente de clima resultó clave | — |
| Operadores europeos (ENTSO-E) | Publican su pronóstico day-ahead | Estudios muestran que suelen superar al ingenuo, que tienen sesgos y que **un modelo simple sobre sus errores pasados los mejora**; en un benchmark de 2026 el pronóstico del operador solo fue fuerte en Francia | Confirma que ganarle al operador es posible |
| Modelos fundacionales (Chronos-2, TimesFM 2.5, TabPFN-TS) | Pronóstico sin entrenar o con ajuste fino | Compiten con LightGBM ajustado; Chronos-2 acepta covariables futuras de forma nativa, pero en carga eléctrica las covariables le aportan poco (≤ 10 %) y pierde robustez si el clima pronosticado es ruidoso | No conocen las reglas locales (horas punta, feriados chilenos) |

**Lectura:** el estado del arte para sistemas que cambian no es un modelo más grande, sino **modelos que se adaptan en línea y se combinan**. Y nadie ha publicado para Chile un modelo con compuerta, clima pronosticado, componentes y comparación continua contra el oficial.

---

## B.3 Mi diseño propio: modelo por componentes, adaptativo y con compuerta

Diez hipótesis; cada una es un experimento con su ablación.

**H1 — Comparación justa y continua contra el oficial.** Reproducir el MAPE de los reportes mensuales del Coordinador con mis propios datos (si para diciembre de 2024 obtengo ~1,9 %, sé que tengo la serie correcta de pronóstico y de demanda real). Después, mantener un marcador público hora a hora, con desglose que el reporte oficial no entrega.

**H2 — Backtest con el clima que se conocía.** Usar pronósticos meteorológicos archivados (no la temperatura observada) para que el error histórico refleje la operación real. Reportar siempre los dos números: con clima perfecto y con clima pronosticado. La diferencia entre ambos dice cuánto error es del modelo y cuánto del tiempo.

**H3 — Descomposición por componentes.**
`Demanda = Regulada + Libre/industrial − Solar detrás del medidor + Carga de baterías (si la definición la incluye) + Pérdidas`
Cada componente tiene su propio modelo, con las variables que le corresponden:
- *Regulada:* clima, calendario, hora, horas punta. Por zona.
- *Libre/industrial:* nivel casi constante + calendario de mantenciones + eventos. Por grandes clientes y zona.
- *Solar detrás del medidor:* capacidad instalada × radiación pronosticada.
- *Baterías:* capacidad instalada × patrón de carga según radiación y precios.
Los componentes se aprenden del histórico de retiros por barra y cliente (que llega con 1–2 meses de desfase). En vivo no se observan por separado: la demanda total observada corrige sus niveles día a día (H4). Hipótesis: la suma de modelos especializados y reconciliados le gana al modelo directo del total, sobre todo cuando un componente cambia (más baterías, más solar).

**H4 — Adaptación en línea con filtro de Kalman.** Un GAM (efectos suaves de temperatura, hora y calendario) cuyos coeficientes se actualizan cada día con un filtro de Kalman, como el método ganador de la competencia post-COVID. Así el modelo sigue los cambios de nivel y de forma sin reentrenar desde cero. Es la respuesta directa a que "los datos históricos ya no se parecen al presente", que el propio Coordinador menciona como dificultad.

**H5 — Agregación de expertos en línea.** Varios modelos distintos (GAM adaptativo, LightGBM, red, modelo fundacional, ingenuos) combinados con pesos que se actualizan cada día según el desempeño reciente, por hora del día (algoritmo **BOA**). Dos versiones que se reportan por separado:
- **Independiente:** no usa el pronóstico oficial.
- **Con el oficial como experto:** incluye el pronóstico del Coordinador como un modelo más y un corrector de sus errores sistemáticos. Por construcción tiende a no ser peor que el oficial; lo interesante es cuánto lo mejora y en qué horas.

**H6 — Reglas locales como variables explícitas.** Horas punta (con su calendario real año por año y sus excepciones), cambio de hora, feriados chilenos e interferiados, Fiestas Patrias, eventos masivos. Hipótesis: reduce el error de la tarde-noche de invierno, que fue la peor franja del oficial en agosto y septiembre de 2025.

**H7 — Capa de nowcast.** Estimar la demanda de las últimas horas antes de la compuerta con lo que se publica casi en tiempo real (generación real, demanda neta parcial), corrigiendo que los datos recientes llegan incompletos y se revisan. Incluye tratar explícitamente que el dato "real" de hoy puede cambiar mañana.

**H8 — Pronóstico probabilístico calibrado y centrado en los peaks.** Cuantiles por regresión cuantílica sobre los residuos, adaptados en línea, y calibración conformal adaptativa para que el intervalo de 90 % contenga la realidad el 90 % de las veces aunque el sistema cambie. Evaluación específica de la hora y la magnitud del máximo diario y de la rampa de la tarde.

**H9 — Días atípicos con información prestada.** El propio Coordinador reconoce que le faltan datos representativos para feriados con clima extremo y vísperas. Mi respuesta: modelar los efectos de feriados de forma jerárquica (todos los feriados comparten información, y cada tipo ajusta lo suyo), usar el clima histórico desde 1940 para saber qué tan raro es un día, y buscar días parecidos en toda la historia. Incluye el "efecto víspera" y el "efecto puente" como variables con anticipación de varios días.

**H10 — Detector de caídas industriales.** Los peores días del oficial en julio y agosto de 2025 fueron caídas bruscas del consumo que persistieron varios días. Un modelo que, al ver una caída en D−2 o en la madrugada de D−1, estime la probabilidad de que continúe (según tamaño, zona, mantenciones programadas y cuánto duraron las caídas pasadas) debería reducir esos errores. Se alimenta de `programas_de_mantenimiento`, de la generación por zona y del historial de retiros de grandes clientes.

---

## B.4 Datos: qué descargar, de dónde y cómo

### B.4.1 Coordinador Eléctrico Nacional

**Acceso:** registrarse en `https://portal.api.coordinador.cl`, plan "Información Pública (SIP) → Consulta de Datos". La clave se activa de inmediato y va en `?user_key=`. Conviven dos estilos de API **(verificar cuáles siguen vivos)**:
- **v2** (guía de 2022): base `https://sipub.api.coordinador.cl/api/v2/recursos/`, paginación con `limit` y `offset`, cada recurso tiene `/slices/` que lista las fechas disponibles.
- **v3** (más nuevo): rutas tipo `/generacion-real/v3/findByDate` y `/cotas-embalses-reales/v3/findAll?startDate=…&endDate=…&page=…`.

| # | Dato | Recurso (v2) | Campos | Uso |
|---|---|---|---|---|
| 1 | **Demanda real del sistema** | `demanda_sistema_real/` | fecha, hora, demanda [MWh] | Variable objetivo |
| 2 | **Pronóstico oficial (sistema)** | `demanda_programada_sistema/` | fecha, hora, demanda [MWh] | Rival |
| 3 | Pronóstico oficial por barra | `demanda_programada_barra/` + `demanda_programada_llaves/` | barra, fecha, hora, demanda | Rival por zona |
| 4 | Desviación real vs. programada | Descarga web (TSV mensual): real, programada, desviación, % | — | Validar que 1 y 2 son las series correctas |
| 5 | Retiros por barra, suministrador y cliente | `retiros_barras/` | propietario, suministrador, cliente, barra, retiro [kWh], hora | Componentes (H3) |
| 6 | Generación real por central | `generacion_centrales/` o `/generacion-real/v3/findByDate` | central, fecha, hora, generación, tipo | Nowcast (H7); separar baterías |
| 7 | Inyecciones por barra | `inyecciones_barra/` | generador, central, barra, inyección | Baterías y PMGD |
| 8 | Contratos de suministro | `contratos_de_suministro_vigentes/` | cliente, tipo (L, R, C, LD), energía, potencia | Clasificar clientes en libres y regulados |
| 9 | Barras, subestaciones, empresas | `infotecnica/barras/`, `subestaciones/` (región, coordenadas), `empresas/` | — | Asignar cada barra a zona y a punto de clima |
| 10 | Programas de mantenimiento | `programas_de_mantenimiento/` | tarea, inicio, fin | Caídas previsibles |
| 11 | Energía no suministrada | `energia_no_suministrada/` | evento, carga afectada, energía | Marcar anomalías (apagones, fallas) |
| 12 | Costo marginal real y programado | `costos_marginales_reales/`, `costo_marginal_programado/` | barra, fecha, hora, USD/MWh | Valor económico del error; extensión a precios |
| 13 | Demanda neta, pronóstico v3 | `demanda-neta`, `pronostico`, `pronostico-mediano` | — | Nowcast y rival en vivo |
| 14 | Reportes mensuales del pronóstico centralizado (2020–2026) | PDF por año en `coordinador.cl` → Mercados → Documentos → Pronósticos → Reportes mensuales de desempeño | MAPE mensual, por hora y por día; causas de los peores días | Números oficiales de referencia (B.1.5) |
| 15 | Base de Programación diaria | Publicación del programa diario (incluye la proyección de demanda usada en cada etapa) **(verificar dónde se descarga)** | — | Fuente primaria del pronóstico oficial tal como se usó |

**Lo primero que hay que resolver con estos datos:**
1. ¿`demanda_programada_sistema` es exactamente el pronóstico emitido en D−1, o incluye reprogramaciones del mismo día? Prueba: calcular el MAPE mensual contra `demanda_sistema_real` y compararlo con la tabla de B.1.5 (por ejemplo, diciembre de 2024 debe dar cerca de 1,9 % y agosto de 2025 cerca de 3,3 %).
2. ¿Cuánto histórico entrega cada recurso? (usar `/slices/`).
3. ¿Con cuánto retraso aparece cada dato? Guardar la fecha de descarga y medirlo durante un mes.
4. ¿La demanda real incluye la carga de baterías? Prueba: comparar el perfil del mediodía de 2023 vs. 2026 en días equivalentes y contrastar con los retiros de las barras donde hay baterías.

**Límites medidos por otros usuarios:** máximo 10.000 filas por consulta (pedir 20.000 devuelve 502); responde 429 si se consulta muy seguido (esperar ~2 s entre llamadas) y 504 si la consulta es pesada; la numeración de páginas no es uniforme entre recursos; los días recientes llegan provisorios.

**Estrategia para los retiros por barra (~400.000 filas por día):** no guardar el detalle. Agregar al vuelo a (hora × zona × tipo de cliente × grandes clientes) y guardar solo eso. Partir con los últimos 24 meses y extender hacia atrás en segundo plano. Alternativa: los archivos mensuales del balance de transferencias del sitio web.

### B.4.2 Clima

| # | Dato | Fuente | Notas |
|---|---|---|---|
| 16 | Clima observado histórico (reanálisis) | Open-Meteo Historical Weather API `archive-api.open-meteo.com/v1/archive` | Sin clave; desde 1940; temperatura, humedad, punto de rocío, viento, nubosidad, radiación, precipitación |
| 17 | **Pronósticos archivados** | Open-Meteo *Single Runs API* (corridas individuales por hora de inicio; ECMWF desde marzo de 2024), *Previous Runs API* (pronóstico hecho 1–7 días antes, desde enero de 2024) y *Historical Forecast API* (desde ~2022) | Para H2. La Single Runs es la más fiel a la compuerta: elegir la última corrida ya publicada a las 08:00 de D−1 |
| 18 | Pronóstico en vivo | Open-Meteo Forecast API | Operación diaria |
| 19 | Estaciones reales y modelo WRF chileno | Dirección Meteorológica de Chile, servicios web de `climatologia.meteochile.gob.cl` (registro gratis: usuario + token) | Datos horarios de estaciones automáticas y series del modelo WRF-DMC. Segunda fuente para validar y para olas de calor y frío |

**Puntos de clima:** uno o más por zona de consumo (Arica–Iquique, Antofagasta–Calama, Copiapó, La Serena, Valparaíso–Viña, Santiago, Rancagua, Talca, Concepción, Temuco, Valdivia–Osorno, Puerto Montt), ponderados por el consumo regulado de cada zona. Los pesos se estiman de los retiros regulados por barra, no de la población.

### B.4.3 Calendario, regulación y estructura

| # | Dato | Fuente |
|---|---|---|
| 20 | Feriados nacionales y regionales | Librería `holidays` (país `CL`) + tabla manual: interferiados, elecciones, feriados irrenunciables, censo, partidos de la selección |
| 21 | Calendario de horas punta año por año, con excepciones | Decretos de precio de nudo y resoluciones de la CNE; tabla manual `data/reference/horas_punta.csv` |
| 22 | Cambios de hora históricos | Base de datos de zonas horarias (`America/Santiago`) + decretos; tabla de verificación manual |
| 23 | Vacaciones escolares | Calendario del Mineduc por región |
| 24 | Capacidad de net billing y PMGD por región y mes | SEC / Energía Abierta (CNE) **(verificar formato)** |
| 25 | Capacidad de baterías por mes | Reportes del Coordinador, CNE y ACERA |
| 26 | Actividad económica y minera | Banco Central (IMACEC, producción minera), API de la BDE |

---

## B.5 Construcción de la serie objetivo y control de calidad

1. **Tiempo:** todo se guarda en UTC con una columna derivada de hora local. Los archivos del Coordinador vienen en hora local con "hora 1 a 24": documentar la convención (¿la hora 1 es 00:00–01:00?) y convertir una sola vez, en la ingesta. Test con los días de 23 y 25 horas de cada año.
2. **Validación cruzada de fuentes:** API vs. descarga web vs. suma de generación. Diferencias mayores a 0,5 % se marcan y se investigan.
3. **Detección de desfases:** probar si dos series calzan mejor corridas N horas (delata errores de zona horaria).
4. **Anomalías:** apagón nacional del 25 de febrero de 2025 (desde las 15:16, de Arica a Los Lagos), limitaciones de transmisión que alteran la demanda registrada (como el 26 de junio de 2025), eventos de `energia_no_suministrada`, temporales con cortes masivos, pandemia (2020–2021). Se marcan en una tabla `eventos` y se excluyen del entrenamiento o se modelan aparte; nunca se dejan como días normales ni se usan sus valores como rezagos.
5. **Revisiones:** cada fila guarda `descargado_el`. La evaluación oficial usa solo datos con más de N días de antigüedad; N se fija midiendo cuánto tardan en estabilizarse.
6. **Definición estable:** si se confirma que la carga de baterías entra en la demanda, construir dos series: "demanda del Coordinador" (la que se compara con el oficial) y "consumo final" (sin baterías), y modelar la segunda más el componente de baterías.
7. **Reporte automático** (`make data-report`): cobertura por recurso, huecos, valores imposibles, retraso de publicación medido.

---

## B.6 Variables (todas con `disponible_desde` y respetando la compuerta)

**Calendario y reloj**
- Hora local, día de la semana, día del año (senos y cosenos), semana del año.
- Tipo de día en 8 clases: laboral, viernes, sábado, domingo, feriado, víspera, día siguiente a feriado, interferiado.
- Fiestas Patrias, Navidad y Año Nuevo como categorías propias con días antes y después.
- Vacaciones escolares por región, ponderadas.
- Horario de verano/invierno; semana posterior a cada cambio.
- Hora de salida y puesta del sol por zona (la iluminación depende del sol, no del reloj).

**Reglas eléctricas (H6)**
- Indicador de período de control de punta vigente ese día y de franja 18–22 h.
- Días desde el inicio del período de punta (el ajuste de los clientes es gradual).

**Demanda pasada (solo lo disponible en la compuerta)**
- Misma hora de D−2, D−7, D−14; promedio de las últimas 4 semanas del mismo tipo de día.
- Perfil completo de D−2 normalizado; nivel medio de los últimos 7 y 28 días.
- Madrugada de D−1 (provisoria) y su diferencia con lo esperado.
- Error de mi propio modelo en los últimos días a la misma hora.

**Clima pronosticado, por zona y ponderado**
- Temperatura, sensación térmica, punto de rocío, nubosidad, radiación, viento, precipitación.
- Grados-hora de calefacción y de enfriamiento con umbrales estimados por zona (no asumir 18 °C).
- Temperatura suavizada de las últimas 24, 48 y 72 h (inercia térmica de los edificios).
- Máxima y mínima del día, y cambio respecto de los días de referencia (el reporte oficial atribuye sus peores días a cambios bruscos de temperatura).
- Interacciones temperatura × hora y temperatura × tipo de día.
- Dispersión entre modelos meteorológicos como medida de incertidumbre del clima.

**Estructura del sistema**
- Capacidad de solar distribuido por zona × radiación pronosticada (H3).
- Capacidad de baterías × radiación (aproximación de la carga del mediodía).
- Tendencia de data centers y de clientes libres.
- Mantenciones programadas de grandes consumos y de centrales.

**Rival (solo en la versión "con el oficial")**
- Pronóstico oficial para D y su error de los últimos días a la misma hora.

---

## B.7 Modelos

### Nivel 0 — pisos y rival
- Ingenuo estacional con compuerta: misma hora del mismo tipo de día de la semana anterior.
- Promedio de las últimas 4 semanas del mismo tipo de día.
- **Pronóstico oficial del Coordinador.**

### Nivel 1 — baselines serios
- "Vanilla benchmark" de Tao Hong: regresión con tendencia, mes, día × hora y temperatura cúbica en interacción con hora y mes. Variante con efecto de "recencia" (temperaturas rezagadas y promedios móviles).
- MSTL / ETS con estacionalidades múltiples (`statsforecast`).
- LightGBM mínimo (calendario + rezagos con compuerta + temperatura de un punto): es la réplica justa del repo público.

### Nivel 2 — núcleo propio
- **GAM adaptativo (H4).** GAM con términos suaves de temperatura, hora, día del año e interacciones, un modelo por hora del día. Sus coeficientes se actualizan con filtro de Kalman (variantes estática, dinámica y con cambio brusco de varianza). Implementar en Python con `pygam` + filtro de Kalman propio, partiendo por la variante dinámica; la referencia es el paquete R `viking` (seguimiento variacional de varianzas) de de Vilmarest.
- **LightGBM completo**, directo por horizonte, con todas las variables de B.6; objetivo MAE y cuantiles.
- **Modelos por componente (H3):** regulado por zona (GAM + boosting), industrial (nivel + eventos), solar distribuido, baterías. Reconciliación con MinT (`hierarchicalforecast`).

### Nivel 3 — familias distintas
- **N-HiTS** con covariables futuras (`neuralforecast`); es más liviano que TFT.
- **Chronos-2** con covariables futuras, primero sin entrenar y después con ajuste fino, como experto del ensamble. TabPFN-TS queda fuera salvo que sobre tiempo.
- Similar-day / k-vecinos: buscar días históricos parecidos (clima + calendario) y promediar sus perfiles. Es transparente y suele ayudar en feriados raros.

### Nivel 4 — combinación y corrección
- **Agregación de expertos en línea (H5)** por hora del día, con actualización diaria que respete el retraso con que llegan los datos reales. Referencia: paquete `opera` (R, con versión en Python), algoritmos BOA y ML-Poly.
- **Modelos dedicados de días atípicos (H9) y de caídas industriales (H10)**, que entran como expertos y como correcciones.
- **Corrector del oficial:** modelo simple (autorregresivo + calendario + clima) sobre los errores pasados del pronóstico del Coordinador.
- Ajuste final para días especiales (feriados, eventos) con modelos dedicados entrenados solo en esos días.

### Nivel 5 — incertidumbre
- Regresión cuantílica sobre residuos, en línea.
- Calibración conformal adaptativa con **ACI**.
- Escenarios de clima: correr el modelo con cada miembro de un ensamble meteorológico para propagar la incertidumbre del tiempo.

### Nivel 6 — horizonte corto (extensión)
- Actualización intradía: corregir el resto del día con el error de las horas ya observadas.

**Cómputo:** GAM, Kalman, LightGBM y la agregación corren en CPU en segundos o minutos. N-HiTS y el ajuste fino de Chronos-2 andan mejor con GPU: entrenar en **Kaggle** (gratis) y dejar la inferencia diaria en CPU.

---

## B.8 Validación

**Esquema temporal**
- Entrenamiento inicial: 2018–2022.
- Validación walk-forward día a día, con actualización en línea: 2023–2024.
- **Prueba final intocable: 2025 y 2026.**
- En vivo: desde que se encienda el registro.
- El backtest fiel con clima pronosticado solo es posible desde 2024 (archivos de Open-Meteo). Antes de esa fecha se reporta "clima perfecto" y se dice. Estimar la degradación típica con el período donde existen ambos.

**Métricas puntuales**
- MAPE con la misma fórmula del reporte oficial (para que los números sean comparables), MAE en MWh/h, RMSE, sesgo.
- Los tres indicadores de la norma técnica: RMSE, MAE y BIAS del error horario dividido por la demanda máxima horaria del período.
- **Skill** contra el ingenuo y contra el oficial: `1 − MAE_modelo / MAE_rival`.
- Test de Diebold-Mariano contra el oficial, global y por bloque horario.

**Desgloses (los mismos del reporte oficial y más)**
- Por hora; por bloque (madrugada 00–08, día 08–18, noche 18–24); por tipo de día; por mes y estación.
- Días de cambio brusco de temperatura; olas de calor y de frío; feriados y vísperas; días con caída industrial.
- Distribución del error diario: mediana, percentil 90 y peor día del mes (el oficial tiene colas de 5–10 %).
- Dentro y fuera del período de control de punta.
- Por zona, contra `demanda_programada_barra`.

**Peaks y rampas**
- Error en la magnitud y en la hora del máximo diario; error en la rampa de la tarde (MW/h).

**Probabilísticas**
- Pinball loss por cuantil, CRPS, cobertura real de los intervalos de 80 % y 95 %, ancho medio.
- Cobertura condicional: ¿se mantiene en invierno, en feriados, en horas punta?

**Valor económico (opcional)**
- Costo aproximado del error usando la diferencia entre costo marginal real y programado en las horas con mayor desvío.

**Ablaciones que se publican**
Clima perfecto vs. pronosticado (H2) · total directo vs. componentes (H3) · estático vs. Kalman (H4) · mejor modelo solo vs. agregación (H5) · con y sin reglas locales (H6) · con y sin nowcast (H7) · con y sin el oficial como experto.

**Auditoría de fuga de datos específica de este proyecto**
- Test de compuerta: ninguna variable del pronóstico para D puede tener `disponible_desde` posterior a las 08:00 de D−1.
- El clima usado en backtest debe ser una corrida publicada antes de la compuerta, no la observación.
- Los retiros por cliente no pueden usarse con menos de 2 meses de rezago.
- Los datos provisorios se usan tal como estaban ese día, no en su versión corregida posterior (guardar las versiones).
- Los pesos de la agregación solo se actualizan con datos que ya habrían llegado.

---

## B.9 Operación en vivo y mejora continua

**Workflows de GitHub Actions**
- `collect` (varias veces al día): demanda real más reciente, demanda neta, generación, pronóstico oficial, pronóstico del tiempo. Todo con `descargado_el`.
- `forecast` (diario, antes de las 08:00 hora local): genera el pronóstico de mañana → `predictions/AAAA-MM-DD.json` → commit. **Ese commit es el sello.**
- `score` (diario): compara ayer contra el dato provisorio, mío y del oficial. Se recalcula cuando el dato se estabiliza. Dos marcadores: provisorio y definitivo.
- `adapt` (diario): actualiza Kalman, cuantiles y pesos de la agregación.
- `retrain` (mensual: boosting; trimestral: redes y ajuste fino; anual: revisión completa).
- `monthly-report` (día 1): reporte propio con el mismo formato que el del Coordinador, para comparar lado a lado cuando salga el oficial.

**Monitoreo**
- Error móvil de 7 y 30 días contra el oficial; cobertura de intervalos; sesgo por bloque horario.
- Deriva del nivel base y de la forma del mediodía (baterías y solar).
- Alertas: fuente caída, datos faltantes, error fuera de rango.

**Ciclo de mejora (champion / challenger)**
1. Ficha de experimento con hipótesis y métrica.
2. Backtest walk-forward en validación.
3. Si mejora con significancia → entra como experto nuevo a la agregación en modo sombra.
4. Tras 30 días en vivo, si aporta, pasa al modelo oficial y se anota en la bitácora.
5. Revisión mensual de los 10 peores días: ¿clima mal pronosticado, evento, variable faltante o cambio estructural?

---

## B.10 Criterios de éxito

Referencia: el oficial ronda 2,5 % de MAPE anual, con ~2 % en verano y 3–3,8 % en invierno (B.1.5).

| Nivel | Criterio (prueba final + en vivo, con compuerta y clima pronosticado) |
|---|---|
| Bronce | Reproduzco el MAPE mensual de los reportes oficiales con error menor a 0,2 puntos (prueba de que mido lo mismo) y mi modelo supera al ingenuo y al LightGBM mínimo con significancia |
| Plata | MAPE anual igual o menor que el del oficial; intervalos de 90 % con cobertura real entre 88 % y 92 % |
| Oro | **Versión independiente** con MAE al menos 10 % menor que el oficial en 12 meses, con Diebold-Mariano significativo, mejor en los meses de invierno y con peores días menos graves (percentil 90 del error diario más bajo) |
| Platino | Lo anterior sostenido 6 meses en vivo con registro sellado, más el desglose por zona y componentes publicado |

Criterio aparte para la versión que usa el oficial como experto: debe mejorar al oficial en al menos 15 % de MAE para considerarse un aporte, porque parte con ventaja.

Los umbrales se revisan una sola vez, al terminar la fase B3, cuando tenga la serie completa del error oficial; después quedan fijos.

**Si no le gano al oficial:** el marcador público, el análisis de dónde falla cada uno y el pronóstico probabilístico (que el oficial no publica) siguen siendo un resultado valioso y honesto.

---

## B.11 Fases

| Fase | Entregable | Hecho cuando… |
|---|---|---|
| B0 | Repo, clave de la API, **recolectores diarios encendidos** (demanda, pronóstico oficial, generación, clima pronosticado) | Guardan solos y con `descargado_el` |
| B1 | Cliente de la API robusto; mapa de qué recursos existen, cuánto histórico tienen y con qué retraso llegan | Documento `docs/fuentes.md` con todo verificado |
| B2 | Serie objetivo 2018–hoy limpia, en UTC, con eventos marcados y validación cruzada | Reporte de calidad sin alertas abiertas |
| B3 | Histórico del pronóstico oficial + tabla `mape_oficial.csv` extraída de los reportes 2020–2026 + **reproducción de esos MAPE con mis datos** + respuesta a la pregunta de las baterías | Mis números coinciden con los oficiales. **Primer post de LinkedIn:** radiografía del pronóstico oficial |
| B4 | Clima (observado, archivado y en vivo), calendario, horas punta, tabla de variables con compuerta | Test de compuerta pasando |
| B5 | Baselines + LightGBM completo | Tabla comparativa reproducible con `make eval` |
| B6 | GAM adaptativo con Kalman (H4) | Supera al LightGBM en los períodos de cambio |
| B7 | Agregación de expertos (H5), versión independiente y versión con el oficial | Evaluada en validación |
| B8 | Cuantiles, conformal y métricas de peak (H8) | Cobertura correcta en validación |
| B9 | Componentes: retiros por zona y tipo de cliente, solar distribuido, baterías, reconciliación (H3) | Ablación hecha |
| B10 | Días atípicos (H9), caídas industriales (H10); N-HiTS y Chronos-2 como expertos | Cada uno entra solo si aporta en validación |
| B11 | **Evaluación en prueba final (una sola vez)** + auditoría independiente | Informe firmado en la bitácora |
| B12 | En vivo + web + reporte mensual propio | Un mes completo de pronósticos sellados y liquidados |
| B13 | Extensiones: intradía, demanda neta (demanda menos solar y eólica), costo marginal | Según interés |

---

## B.12 Extensiones con valor profesional

- **Demanda neta** (demanda menos generación solar y eólica): es lo que de verdad determina qué centrales se encienden y dónde hay vertimiento. Mismo marco, más variables de clima.
- **Costo marginal:** pronóstico de precios por barra, con las buenas prácticas de la literatura de precios (comparar contra ingenuo y LASSO, Diebold-Mariano).
- **Pronóstico por barra o zona** para estudios de congestión.
- **Detección temprana de cambios estructurales** (entrada de un data center, nueva batería) a partir de los residuos.

Cualquiera de estas convierte el proyecto en algo directamente presentable a una generadora, una comercializadora o al propio Coordinador.

---

## 2. Interfaz web (una sola, con dos secciones)

**Arquitectura:** sitio estático. Los workflows escriben archivos JSON en `web/public/data/` y el sitio se reconstruye y publica solo (**GitHub Pages**, gratis y en el mismo repo). Sin servidor ni base de datos: nada que mantener ni pagar. Se puede colgar de mi dominio `tomasjarufe.site`.

**Stack:** **Astro** + TypeScript + Tailwind + **ECharts**. Claude Code debe usar la skill **taste-skill** (`design-taste-frontend`) para que el diseño tenga identidad propia y no parezca plantilla. Modo claro y oscuro, móvil primero, textos en español y en primera persona. Pie de cada página: "Hecho por Tomás Jarufe · tjarufe@usm.cl".

**Páginas de fútbol:**
1. **Próxima jornada:** cada partido con mis probabilidades, las del mercado, la diferencia, el valor justo y la incertidumbre.
2. **Registro sellado:** todas las predicciones con enlace al commit que las fijó, resultado, cuota tomada, cuota de cierre y CLV.
3. **Modelo vs. mercado:** log-loss y RPS acumulados en el tiempo, curva de calibración interactiva, desglose por liga y rango de cuota.
4. **Saldo de papel:** curva de capital simulada con banda de lo que daría el azar, drawdown, número de apuestas, CLV con su intervalo.
5. **Explorador de equipos:** evolución de ataque y defensa con bandas de incertidumbre, xG vs. goles, aporte de cada jugador.
6. **Ficha de partido:** por qué el modelo dice lo que dice (contribución de cada variable), mapa de tiros, grilla de marcadores probables.
7. **Laboratorio de mercado:** sesgo favorito-longshot por liga, pre-cierre vs. cierre, valor justo desde hándicap asiático.
8. **Versiones y experimentos:** qué cambió en cada versión y qué experimentos no funcionaron.

**Páginas de energía:**
1. **Pronóstico de mañana:** curva de 24 h con bandas de 50 % y 90 %, junto al pronóstico oficial.
2. **Yo vs. el Coordinador:** error acumulado de ambos, por hora y por tipo de día, marcador provisorio y oficial.
3. **Mapa de errores:** hora × día de la semana, hora × mes, calendario anual coloreado por error.
4. **Peaks:** aciertos en hora y magnitud del máximo diario.
5. **Anatomía de la demanda:** descomposición por zona y tipo de cliente, efecto de la temperatura, hundimiento solar del mediodía a lo largo de los años.
6. **Explicador de un día:** elegir una fecha y ver qué empujó el pronóstico hacia arriba o hacia abajo (SHAP).
7. **Calidad de intervalos:** cobertura real vs. nominal.
8. **Horas punta y reglas locales:** efecto del control de punta, del cambio de hora y de los feriados sobre la curva.
9. **Reporte mensual propio**, con el mismo formato que el del Coordinador, lado a lado.
10. **Versiones y experimentos.**

**Herramientas de análisis profundo (para mí, no públicas):** cuadernos en `notebooks/` para análisis de errores, y un panel local en **Streamlit** para cortar resultados por cualquier dimensión sin tocar el sitio público.

---

## 3. Subagentes y modelos en Claude Code

Tengo tokens y prefiero calidad: uso los modelos caros donde un error cuesta caro (diseño estadístico, auditoría) y los rápidos donde el trabajo es mecánico y voluminoso.

**Sesión principal:** `fable` (Claude Fable 5.2). Orquesta, decide el diseño, escribe los modelos centrales y redacta las fichas de experimento.

**Subagentes** (archivos en `.claude/agents/<nombre>.md`; en el encabezado van `model:` — `fable`, `opus`, `sonnet`, `haiku`, `inherit` o un ID completo — y `effort:` — `low`, `medium`, `high`, `xhigh` o `max`, según el modelo):

| Subagente | Modelo | Herramientas | Cuándo se usa |
|---|---|---|---|
| `auditor-leakage` | `fable` | Solo lectura + ejecutar tests | **Antes de aceptar cualquier resultado.** Recibe el código y la tabla de variables sin haber visto cómo se construyeron, y su único trabajo es encontrar fuga de datos, errores de alineación temporal y trampas de evaluación. Es el uso más valioso de un modelo caro: un revisor que no participó en el trabajo |
| `revisor-estadistico` | `fable` | Solo lectura | Revisa cada ficha de experimento terminada: ¿la conclusión se sigue de los números?, ¿hay comparaciones múltiples?, ¿el IC está bien hecho? |
| `modelador` | `opus` | Todas | Implementa un modelo ya diseñado (Dixon-Coles, estados, LightGBM cuantílico) con sus tests |
| `ingeniero-datos` | `sonnet` | Todas | Clientes de API, scrapers, limpieza, mapeo de nombres, workflows. Trabajo largo y mecánico |
| `investigador` | `opus` | Web + lectura | Lee papers y documentación (por ejemplo la guía de la API SIP o `notes.txt`) y devuelve un resumen con lo que afecta al plan |
| `frontend` | `opus` | Todas + skill `design-taste-frontend` (taste-skill) | Construye y pule la web |
| `explorador` | `haiku` | Solo lectura | Búsquedas rápidas en el repo |

**Cuándo paralelizar con subagentes:** ingestas independientes (una fuente por subagente), barridos de experimentos que no comparten estado, y la web mientras se entrena un modelo. **Cuándo no:** el diseño de la validación, la definición de variables con `disponible_desde` y la decisión de mirar la prueba final. Eso va en la sesión principal, en serie y conmigo presente.

**Regla de verificación:** ningún número llega a la web, a la bitácora o a LinkedIn sin pasar por `auditor-leakage`. Si el auditor encuentra algo, el resultado se invalida y se repite.

**Capa de noticias (fase A8):** extraer bajas y rotaciones de noticias es clasificación de texto en volumen: `haiku` alcanza. Parto corriéndola dentro de Claude Code en mi computador, que usa mi plan; si quiero que corra solo en GitHub Actions necesita una clave de API (costo bajo a esa escala). Decidirlo al llegar a esa fase.

**Esfuerzo de razonamiento (`effort`):** `xhigh` para `auditor-leakage` y `revisor-estadistico`; `high` para `modelador`, `investigador` y `frontend`; `medium` para `ingeniero-datos`; `low` para `explorador`.

**Orden en que Claude Code elige el modelo de un subagente:** el que se pasa al invocarlo, luego el `model:` de su definición, luego la variable `CLAUDE_CODE_SUBAGENT_MODEL`, y si nada de eso existe, el modelo de la sesión principal. No definir esa variable de entorno, para que cada subagente use el suyo.

**Ejemplo de definición:**

```markdown
---
name: auditor-leakage
description: Audita fuga de datos y errores de alineación temporal antes de aceptar cualquier resultado. Úsalo siempre que haya una métrica nueva.
tools: Read, Glob, Grep, Bash
model: fable
effort: xhigh
---
Eres un auditor independiente. No participaste en construir este código.
Tu único objetivo es encontrar razones por las que el resultado podría ser falso:
variables que usan información posterior al instante de predicción, particiones
mal hechas, datos de prueba usados para elegir modelos, cuotas o clima que no
estaban disponibles a esa hora. Entrega una lista de hallazgos con archivo, línea
y una prueba concreta para confirmar cada uno. Si no encuentras nada, di qué revisaste.
```

---

## 3.1 Skills

Una skill es una carpeta con un `SKILL.md` que le enseña a Claude Code un procedimiento. Las del proyecto van en `.claude/skills/<nombre>/SKILL.md` y se versionan con el repo. Se invocan con `/nombre` o las carga Claude solo cuando la descripción calza con la tarea.

Busqué skills existentes (catálogo de Anthropic, directorio de plugins y colecciones de la comunidad) y las evalué con un criterio: **¿hace algo que el plan no cubre ya, sin imponer otra estructura ni meter código de terceros sin revisar?** Quedaron pocas.

### Skills externas que sí uso

| Skill | Origen | Para qué en este proyecto | Instalación |
|---|---|---|---|
| **taste-skill** (`design-taste-frontend`) | Comunidad (Leonxlnx/taste-skill); la prefiero a `frontend-design` de Anthropic | Que la web tenga dirección visual propia y no parezca hecha por IA (sección 2). Está pensada sobre todo para landing pages y portafolios: en las páginas de datos, pedirle sobriedad y que los gráficos manden | `/plugin marketplace add Leonxlnx/taste-skill` y `/plugin install taste-skill@taste-skill`, o `npx skills add https://github.com/Leonxlnx/taste-skill --skill "design-taste-frontend"` |
| `pdf` | Anthropic (`document-skills`) | Leer los ~80 reportes mensuales del Coordinador, cuyos MAPE están en gráficos y tablas (fase B3) | `/plugin marketplace add anthropics/skills` y `/plugin install document-skills@anthropic-agent-skills` |
| `webapp-testing` | Anthropic (`example-skills`) | Probar la web local con Playwright: que cada página cargue, que los gráficos tengan datos, capturas en móvil y escritorio | `/plugin install example-skills@anthropic-agent-skills` **(verificar que venga en ese paquete)** |
| `skill-creator` | Anthropic | Escribir y probar mis propias skills (las de abajo) | Mismo paquete **(verificar)** |
| `dataviz` | Anthropic | Gráficos coherentes y legibles en la web y en los posts (paleta, ejes, modo claro y oscuro) | Usarla si aparece disponible en Claude Code **(verificar)** |
| `/code-review`, `/verify`, `/debug` | Incluidas en Claude Code | Revisar cada cambio, comprobar que la app corre de verdad y depurar con método | Ya vienen |

### Skills que evalué y descarté

| Skill o plugin | Qué ofrece | Por qué no |
|---|---|---|
| Probabl Skills (de la empresa de scikit-learn) | Construir, evaluar y auditar pipelines de ML con `skrub` y `skore` | Es seria, pero impone su propio stack y estructura de carpetas, y su control de validación está pensado para estimadores de scikit-learn. Mis modelos centrales (espacio de estados, Kalman, agregación en línea, backtest de apuestas) no calzan. Tomo la idea de la lista de verificación previa y de las condiciones de parada para mis propias skills |
| Plugin Data (Anthropic) | SQL, exploración y dashboards sobre bodegas de datos | Orientado a análisis de negocio con SQL; no cubre pronóstico, backtest ni fuga de datos |
| oryxflow | Reejecución verificada cuando cambian datos o código | Se superpone con mi `Makefile` + DuckDB y agrega una dependencia y hooks propios |
| Claude Science | Análisis científico, revisión de literatura, figuras | Pensado para datos de laboratorio; para los papers basta el subagente `investigador` |
| Skills genéricas de "time series forecasting" o "data scientist" (varias colecciones de la comunidad) | Recetas generales: ARIMA, EDA, tests | Menos específicas que este plan; ocupan contexto sin aportar |
| Colecciones grandes de skills científicas (100+ skills de librerías) | Referencia de uso de librerías de Python | El modelo ya conoce esas librerías; instalar cien skills encarece cada sesión |

**Regla de seguridad:** una skill puede ejecutar código en mi computador. Solo instalo las de Anthropic, las que escribo yo y taste-skill, que elegí a propósito e instalo desde su repo original (`Leonxlnx/taste-skill`), no desde copias. Cualquier otra se lee completa antes (el `SKILL.md` y sus scripts), y nunca se instala desde un sitio agregador.

### Skills propias (las más útiles)

Las reglas de este plan solo sirven si se aplican siempre igual. Estas skills las convierten en procedimientos:

| Skill | Se invoca | Qué hace |
|---|---|---|
| `experimento` | `/experimento <nombre>` | Crea `docs/experimentos/NNN-nombre.md` con hipótesis, métrica, criterio de éxito y qué se haría con cada resultado, **antes** de correr nada. Al terminar completa resultado y decisión |
| `auditar` | `/auditar <resultado>` (corre en el subagente `auditor-leakage`) | Lista de verificación de fuga de datos: `disponible_desde`, particiones temporales, compuerta de energía, instante de decisión en fútbol, clima pronosticado vs. observado, datos de prueba usados para elegir. Devuelve hallazgos con archivo y línea |
| `evaluar` | `/evaluar <modelo>` | Corre el protocolo estándar de A.7 o B.8 y entrega siempre la misma tabla: métricas, intervalos de confianza, comparación con baselines y con el rival, desgloses |
| `nueva-fuente` | `/nueva-fuente <nombre>` | Pasos para agregar una fuente: módulo de ingesta, crudo con fecha de descarga, caché, pausas, test de esquema, fila en `docs/fuentes.md` con histórico, retraso y términos de uso |
| `prueba-final` | Solo yo, con `/prueba-final` | Compuerta para tocar la prueba final intocable: exige ficha de experimento cerrada y auditoría aprobada, y registra la mirada en la bitácora |
| `bitacora` | `/bitacora` al cerrar la sesión | Actualiza `docs/BITACORA.md`: qué se hizo, qué se decidió, en qué fase quedé y qué sigue |
| `publicar` | `/publicar <tema>` | Borrador de post de LinkedIn a partir de un informe: solo números auditados, incluye lo que no funcionó, enlace al repo y a la web |

Ejemplo de definición:

```markdown
---
name: prueba-final
description: Compuerta para evaluar un modelo en el conjunto de prueba final. Solo se usa cuando yo lo pido de forma explícita.
disable-model-invocation: true
argument-hint: [modelo]
---
Antes de evaluar $ARGUMENTS en la prueba final, comprueba y muéstrame:
1. Que existe una ficha en docs/experimentos/ con hipótesis y criterio de éxito escritos antes.
2. Que `/auditar` aprobó este modelo y no hay hallazgos abiertos.
3. Cuántas veces se ha mirado ya la prueba final (docs/BITACORA.md).
Si falta algo, detente y dime qué falta. Si está todo, pide mi confirmación,
ejecuta la evaluación una sola vez, y registra fecha, modelo, versión y
resultado en la bitácora. No ajustes nada del modelo después de ver el resultado.
```

Para `auditar`, el encabezado lleva `context: fork` y `agent: auditor-leakage`, así la revisión corre en el subagente independiente y no en la sesión que escribió el código.

---

## 4. Qué publico (LinkedIn y portafolio)

1. Fútbol, post 1 (tras A3): "Medí qué tan eficiente es el mercado de apuestas de fútbol con más de una década de cuotas de cierre". Sesgo favorito-longshot, pre-cierre vs. cierre, 1X2 vs. hándicap.
2. Energía, post 1 (tras B3): "¿Qué tan bueno es el pronóstico oficial de demanda eléctrica de Chile?".
3. Fútbol, post 2 (tras A6): el modelo de tres capas y cómo le fue contra el cierre, incluido lo que no funcionó.
4. Energía, post 2 (tras B11): modelo vs. Coordinador, con el efecto del clima pronosticado y del solar distribuido.
5. Posts de seguimiento con el registro en vivo.

Cada post enlaza a la web y al repo. Lo que no funcionó se cuenta igual: es lo que hace creíble al resto.

---

## 5. Primeros pasos concretos

**Si parto por fútbol:**
1. Crear el repo `futbol-prediccion` con la estructura de la sección 1 y copiar este plan.
2. Crear `.claude/agents/` con los subagentes de la sección 3 y `.claude/skills/` con las skills propias de la sección 3.1; instalar las skills externas elegidas.
3. Leer `notes.txt` y la página de datos de Football-Data; fijar el diccionario de columnas y medir la cobertura de cada casa por temporada (en especial Pinnacle y Betfair Exchange).
4. Crear cuenta gratuita en un proveedor de cuotas y **encender `odds-snapshot`**.
5. Bajar top 5 ligas 2005–hoy, construir la tabla maestra y el reporte de calidad.
6. Mercado sin margen (Shin) + Elo + Dixon-Coles + marco de evaluación.

**Si parto por energía:**
1. Crear el repo `demanda-sen` con la misma estructura, subagentes y skills.
2. Registrarme en `portal.api.coordinador.cl` y obtener la `user_key`.
3. Confirmar en el portal las rutas vigentes (v2 y v3) de demanda real, demanda programada, demanda neta, generación y retiros; anotar histórico disponible y retraso de cada una en `docs/fuentes.md`.
4. **Encender `collect`** (demanda real, pronóstico oficial, demanda neta, generación y clima pronosticado, todo con fecha de descarga).
5. Bajar demanda real y demanda programada del sistema 2018–hoy; descargar los reportes mensuales del pronóstico centralizado y armar la tabla de MAPE oficial.
6. Reproducir el MAPE oficial de dos meses conocidos (diciembre de 2024: 1,9 %; agosto de 2025: 3,3 %). Si coinciden, tengo las series correctas.
7. Resolver la pregunta de las baterías (B.1.4) antes de entrenar nada.
8. Confirmar la hora de emisión del oficial, fijar la compuerta (08:00 de D−1 por defecto) y construir el ingenuo estacional con compuerta.

En ambos casos el primer día se encienden los recolectores, porque son los únicos datos que no se pueden recuperar después.

---

## 6. Riesgos y cómo los manejo

| Riesgo | Mitigación |
|---|---|
| Fuga de datos que infla resultados | Test de `disponible_desde`, auditor independiente, desconfianza ante resultados demasiado buenos |
| Sobreajuste por probar muchas ideas | Fichas de experimento escritas antes, prueba final intocable, nichos declarados de antemano |
| Una fuente cambia o desaparece (pasó con FBref) | Guardar todo lo crudo con fecha; un módulo por fuente; el modelo debe degradar bien si falta una capa |
| La API SIP cambia rutas o limita | Cliente con reintentos; planilla mensual como respaldo; verificar rutas al inicio |
| No hay edge en fútbol | Resultado válido y publicable; los niveles bronce y plata siguen teniendo valor |
| El proyecto se vuelve infinito | Fases con criterio de "hecho"; no pasar de fase sin cerrar la anterior; primero A0–A3 y B0–B3, que ya dan dos posts |
| Límites de GitHub Actions o del scraping | Repo público, caché, pausas, horarios espaciados |
| Pinnacle ya no está en los datos gratuitos desde 2025/26 | Jerarquía de cierre de referencia (A.7); recolector propio; resultados separados con y sin Pinnacle |
| Términos de uso de Football-Data | Sin redistribuir datos crudos, descargas mínimas, cita de la fuente; proveedor de pago si algún día es comercial |
| El pronóstico oficial mejora (blanco móvil) | Comparación siempre en el mismo período y en vivo; mi modelo también se adapta a diario |
| La demanda "real" cambia de definición o se revisa | Guardar versiones con fecha de descarga; dos marcadores (provisorio y definitivo); resolver la pregunta de las baterías antes de entrenar |
| Los reportes oficiales tienen erratas | Usarlos como referencia y recalcular todo con datos |

---

## 7. Referencias

**Fútbol**
- Datos: `https://www.football-data.co.uk/data.php` (cobertura, aviso sobre Pinnacle y términos de uso) · `https://www.football-data.co.uk/notes.txt` (columnas) · `https://github.com/dcaribou/transfermarkt-datasets` · `https://understat.com` · `http://clubelo.com` · `https://github.com/statsbomb/open-data`
- Librerías: `https://soccerdata.readthedocs.io` · `https://penaltyblog.readthedocs.io`
- Dixon & Coles (1997), *Modelling Association Football Scores and Inefficiencies in the Football Betting Market*.
- Karlis & Ntzoufras (2003), Poisson bivariado.
- Constantinou & Fenton (2013), *Determining the level of ability of football teams by dynamic ratings…*, Journal of Quantitative Analysis in Sports 9(1) (pi-ratings).
- Berrar, Lopes & Dubitzky (2019), Berrar ratings; Berrar et al. (2024), marco DeepFoot.
- Yeung et al. (2023), *Evaluating Soccer Match Prediction Models* — `https://arxiv.org/abs/2309.14807`; código: `https://github.com/calvinyeungck/Soccer-Prediction-Challenge-2023`
- Bunker, Yeung & Fujii (2024), *Machine Learning for Soccer Match Result Prediction* — `https://arxiv.org/abs/2403.07669`
- Holmes & McHale (2024), *Forecasting football match results using a player rating based model*, International Journal of Forecasting.
- Kaunitz, Zhong & Kreiner (2017), *Beating the bookies with their own numbers* — `https://arxiv.org/abs/1710.02824`; código: `https://github.com/Lisandro79/BeatTheBookie`
- Hegarty & Whelan (2025), *Forecasting soccer matches with betting odds: A tale of two markets*, International Journal of Forecasting 41(2) (84.230 partidos, 2011/12–2021/22).
- Walsh & Joshi (2024), *Machine learning for sports betting: should model selection be based on accuracy or calibration?* — `https://arxiv.org/abs/2303.06021`
- Štrumbelj (2014), sobre el método de Shin para quitar el margen.

**Energía**
- Coordinador: portal de la API `https://portal.api.coordinador.cl` · guía de la API SIP (2022) `https://www.coordinador.cl/wp-content/uploads/2023/08/CEN-Guia-Usuario-Api-SIP-2022-11.pdf` · diccionario de datos `https://www.coordinador.cl/wp-content/uploads/2022/11/B43-DIN-04-Diccionario-de-Datos-Web-SIP.pdf`
- Reportes mensuales del pronóstico centralizado de demanda, por año (2020–2026): `https://www.coordinador.cl/mercados/documentos/pronostico-centralizado-de-generacion-y-demanda-2/pronostico-centralizado-de-demanda/reportes-mensuales-de-desempeno` (ej. diciembre de 2024: `https://www.coordinador.cl/wp-content/uploads/2025/03/Reporte_mensual_demanda_202412.pdf`)
- Norma Técnica de Coordinación y Operación, capítulo de programación de la operación (plazos del programa diario, proyección centralizada de demanda): `https://www.cne.cl/wp-content/uploads/2025/04/2025.03-PROGRAMACION-DE-LA-OPERACION.pdf`
- CNE (2026), estudio "Determinación del período de control de punta en el SEN".
- Ejemplos de uso de la API: `https://github.com/NicolasPozo/Mapa-coordinador-electrico-nacional` · `https://github.com/Crisvela67/pronostico-demanda-chile` · `https://github.com/electricitymaps/electricitymaps-contrib/pull/8942`
- Clima: `https://open-meteo.com/en/docs/historical-weather-api` · `https://open-meteo.com/en/docs/historical-forecast-api` · `https://open-meteo.com/en/docs/previous-runs-api` · `https://open-meteo.com/en/docs/single-runs-api` · servicios web de la DMC `https://climatologia.meteochile.gob.cl`
- de Vilmarest & Goude (2022), *State-Space Models for Online Post-Covid Electricity Load Forecasting Competition* — `https://arxiv.org/abs/2110.00334` (método ganador; paquete R `viking`). Agregación de expertos: paquete `opera` (`https://github.com/Dralliag/opera`).
- Obst, de Vilmarest & Goude (2021), *Adaptive Methods for Short-Term Electricity Load Forecasting During COVID-19 Lockdown in France* — `https://arxiv.org/abs/2009.06527`
- de Vilmarest, Browell, Fasiolo, Goude & Wintenberger (2023), *Adaptive Probabilistic Forecasting of Electricity (Net-)Load* — `https://arxiv.org/abs/2301.10090`
- Ziel (2022), *Smoothed Bernstein Online Aggregation for Day-Ahead Electricity Demand Forecasting* — `https://arxiv.org/abs/2107.06268`
- Farrokhabadi et al. (2022), *Day-Ahead Electricity Demand Forecasting Competition: Post-COVID Paradigm*, IEEE OAJPE.
- Hong, Pinson et al. (2016), GEFCom2014; Hong, Xie & Black (2019), GEFCom2017; Wang, Liu & Hong (2016), efecto de recencia.
- Ziel (2019), regresión cuantílica en GEFCom2017 — `https://arxiv.org/abs/1809.03561`; Haben & Giasemidis (2016) — `https://arxiv.org/abs/1610.05183`
- Kazmi & Tao (2022), precisión de los pronósticos de operadores europeos, Applied Energy; *Enhancing Energy System Models Using Better Load Forecasts* — `https://arxiv.org/abs/2302.11017` (corregir el pronóstico del operador con sus errores pasados).
- Ansari et al. (2025), *Chronos-2: From Univariate to Universal Forecasting* — `https://arxiv.org/abs/2510.15821`; comparativas de modelos fundacionales en carga: `https://arxiv.org/abs/2410.09487`, `https://arxiv.org/abs/2610.07232`, `https://arxiv.org/abs/2611.07784`
- Nixtla: `https://nixtlaverse.nixtla.io` (statsforecast, mlforecast, neuralforecast, hierarchicalforecast).
- Claude Code, subagentes: `https://code.claude.com/docs/en/sub-agents` · skills: `https://code.claude.com/docs/en/skills` · skills de Anthropic: `https://github.com/anthropics/skills` · taste-skill: `https://github.com/Leonxlnx/taste-skill`
