# 008 — Combinador (A6) y declaración del modelo puro para Bronce

- Escrita: 2026-12-13 (hora de Chile), antes del código. El diseño pasó por `revisor-estadistico`
  antes del commit (acepta con reservas; sus cambios están incorporados). El commit y el push de
  esta ficha son la prueba.
- Fase: A6
- Estado: cerrada (prueba final mirada una vez: Bronce, confirmado con la versión corregida S-log-r3)

## Contexto y advertencia
Ningún modelo propio se distingue de DC-005 de forma robusta (fichas 003–006). El mejor punto es
DC-tiros, −0,0005. Bronce exige ganarle a los cuatro baselines congelados en la prueba final, con
una potencia de ≈ 0,0035 contra DC-005. **Lo más probable es que Bronce no se alcance.** Esta ficha
existe para hacer la mejor combinación honesta de lo que ya tengo, declarar un modelo puro y medirlo
**una sola vez**, no para buscar hasta que algo pase.

**Validación no ciega.** Todos los insumos se diseñaron mirando 2019/20–2023/24. Lo que se elige
aquí, se elige en validación (A.7 lo permite: "aquí se elige todo"), y la única medida limpia es la
prueba final.

**Desviación declarada de la ficha 006.** La 006 cerró con dos cosas: "DC-tiros no pasa a ser
candidato a modelo puro" y "usar tiros en el combinador exige una ficha propia". Esta es esa ficha
propia. Me desvío de la 006 al admitir DC-tiros como declarable, y lo decido después de ver su
validación (0,98782, el menor log-loss conocido de un modelo puro). En la práctica, la selección
queda así: S-log o S-cb si bajan de 0,98782; si no, DC-tiros, salvo que H1-tiros (0,98815) le gane,
lo que no ocurre.

## Hipótesis
Los modelos base cometen errores en parte distintos: Dixon-Coles con historia larga, el filtro de
estados y los ratings con boosting. Una combinación aprendida fuera de muestra baja el log-loss
frente al mejor modelo individual.

## Insumos (ya existen, walk-forward y sin fuga, 2014/15–2023/24)
- Probabilidades 1X2 de cuatro modelos, cada uno generado con información anterior a su decisión:
  **DC-005**, **DC-tiros** (ficha 006), **H1-tiros** (ficha 003) y **CatBoost + pi** (A2).
- Contexto del instante de decisión:
  - `no_crowd`;
  - `rest_diff`, recortado a ±14, con NaN imputados en 0;
  - `promoted_home` y `promoted_away`: el equipo no jugó en esa liga la temporada anterior, con
    la misma regla que `dc_fair.predict`. En 2014/15 se compara con 2013/14, que está en la tabla
    maestra.
- **Capa de jugadores:** la 008 **no se corre hasta cerrar la ficha 007**. Si la 007 cumple, sus
  seis variables (`dv`, `dv_nan`, `aus_local`, `aus_visita`, `roja_local`, `roja_visita`, tal como
  las define la 007) entran a S-log y a S-cb, y nada más. Si no cumple, no entran. Lo decido ahora,
  antes de ver la 007.
  - Si entran, el mismo comando ajusta y congela también la variante **sin H2** de cada candidato
    (con nombre propio, p. ej. `S-log-sinH2`). La usa el vivo, porque Transfermarkt no tiene
    2026/27. Nunca se imputa H2 en el modelo con H2.
- **Prohibido:** cualquier variable de mercado, pre o cierre. El modelo puro decide a las 12:00 UTC
  del día de la decisión.
- **Hiperparámetros en muestra (declarado):**
  - Los hiperparámetros de DC-005, DC-tiros y H1 (y la señal c₁, c₂ de 2005/06–2018/19) se ajustaron
    en 2014/15–2018/19, así que sus predicciones de esas temporadas están "en muestra" respecto de
    los hiperparámetros, aunque los parámetros sí se reestiman walk-forward.
  - No es fuga de evaluación, porque las predicciones del apilador en validación y prueba siguen
    fuera de muestra. Puede inflar los pesos de esos modelos frente a CatBoost + pi, lo que juega en
    contra del propio apilador.
  - No cambio el esquema: entrenar solo desde 2017 no lo resuelve y abriría otro sendero.

## Candidatos (declarados ahora; no se agregan otros)
Detalles comunes a los dos:
- probabilidades recortadas a [1e-12, 1] antes del logaritmo;
- variables estandarizadas con la media y la DE del entrenamiento; una columna constante en el
  entrenamiento (p. ej. `no_crowd` antes de 2019/20) queda en 0.

1. **S-log, apilamiento logístico.**
   - Variables: para cada modelo base, log(p_h/p_d) y log(p_a/p_d) (8 en total), más el contexto
     (4).
   - Regresión logística multinomial de scikit-learn con L2, `C` = 1 fijo y sin búsqueda,
     intercepto, `lbfgs` y `max_iter` = 1.000.
2. **S-cb, apilamiento con CatBoost.**
   - Variables: las mismas, más `league` como categórica.
   - `MultiClass`, 500 iteraciones, profundidad 3, `learning_rate` 0,03, `l2_leaf_reg` 10,
     semilla 0 y `thread_count` 4 (fijo, para reproducir bit a bit). Fijos, sin búsqueda.

**Temperatura (A.6 la hace obligatoria).**
- **Forma:** p_k^(1/T), renormalizada, con T ∈ [0,5; 2], estimada por máxima verosimilitud.
- **Ventana:** expansiva, sobre las predicciones fuera de muestra del mismo candidato desde 2017/18
  hasta s − 1. Para 2019/20 son 2017/18–2018/19. En la prueba final son 2017/18–2023/24 para
  2024/25, y luego se suma 2024/25 para 2025/26.
- **A quién se aplica:** a S-cb. A S-log se la calculo y la informo, pero no la aplico. Los modelos
  individuales no la llevan.
- **Desviación declarada de A.6:** la temperatura no es "obligatoria" para todos. Es redundante para
  la logística, que ya minimiza el log-loss.
- El T puede salir algo alto, porque las primeras predicciones fuera de muestra vienen de ajustes con
  menos datos.

## Entrenamiento walk-forward (sin fuga)
- Hay un reentrenamiento por temporada, antes de su primera decisión. Para predecir la temporada s
  entreno con todas las filas de 2014/15 a s − 1 que tengan resultado y las cuatro predicciones base.
- Ninguna fila de la temporada s entra al ajuste de la temporada s. Las predicciones base de esas
  filas ya fueron fuera de muestra cuando se generaron.
- 2014/15–2016/17 solo sirven de entrenamiento. Para predecir 2017/18 entreno con 2014/15–2016/17,
  y así sucesivamente: así existen predicciones fuera de muestra de 2017/18 y 2018/19 para la
  temperatura de 2019/20.
- **Test de fuga:**
  - alterar el resultado de un partido de la temporada s no cambia ninguna predicción de s;
  - control de poder: alterar uno de s − 1 sí cambia las de s.

## Selección y declaración (en validación, 2019/20–2023/24, n = 8.954)
- Calculo el log-loss de validación de S-log y de S-cb.
- **Modelo puro declarado** = el de menor log-loss entre {S-log, S-cb, DC-tiros, H1-tiros}.
  - Desempate, si la diferencia es menor que 1e-5: el más simple, en el orden DC-tiros, H1-tiros,
    S-log, S-cb.
  - Si gana un modelo individual, ese queda declarado.
- **Informe descriptivo (no ciego):**
  - Δ del declarado contra los cuatro baselines de Bronce, con IC de bloques de fecha (B = 2.000 y,
    al lado, 10.000; semilla 0) y de liga × temporada;
  - Δ RPS, ECE y Δ por temporada;
  - pesos del apilador y T por temporada.
- **Congelado:** `reports/modelo_puro.json`, con commit y push **antes** de la prueba final. Incluye:
  - el nombre del declarado y el commit del código;
  - las especificaciones;
  - el SHA-256 de las predicciones de validación de cada candidato y de cada insumo;
  - los parámetros de H1 (`h1_params_tiros.json`, copiado a `reports/` porque `data/features/` no se
    versiona).

## Preparación de la prueba final (antes de mirarla)
1. **Vía explícita.** Las guardas de todos los módulos pasan a una función central
   `walkforward.dev_limit()`.
   - Devuelve 2023 (sin cambios), salvo dentro de un contexto que solo abre el comando de prueba
     final.
   - El cálculo no cambia. Control: con la vía cerrada, las predicciones 2014/15–2023/24 de los
     cuatro baselines y de los insumos reproducen sus SHA-256 bit a bit.
2. **Ensayo general** (`make prueba-final-ensayo`):
   - corre el flujo completo de 008 y 009 con 2022/23–2023/24 como pseudo-prueba, sin leer 2024+
     (la vía cerrada lo garantiza). Para 2022/23 entrena hasta 2021/22; para 2023/24 suma 2022/23,
     según la regla por temporada;
   - sirve para encontrar errores antes de la mirada; sus números son descriptivos;
   - pasa por `auditor-leakage` antes de la fase A.
3. **Fase A** (`make prueba-final-predecir`):
   - genera las predicciones de 2024/25–2025/26 de los cuatro baselines, de los insumos, del
     declarado y de la mezcla de la 009, con el código y los hiperparámetros congelados;
   - el declarado y la mezcla entrenan con hasta 2023/24 para predecir 2024/25, y con hasta 2024/25
     para 2025/26, según su regla por temporada;
   - si la 007 cumple, genera también las seis variables H2 de 2024/25–2025/26 con su código
     congelado (entran al control de SHA y al ensayo);
   - solo hace controles estructurales: filas, suma 1 y conteo de NaN. Los resultados de
     2024/25–2025/26 entran solo como entrenamiento walk-forward de fechas posteriores. No se
     calcula ni se imprime ninguna métrica, comparación ni resumen contra resultados;
   - commit y push de los SHA-256;
   - si la fase A falla, se corrige con el auditor y sin decisiones nuevas, y no cuenta como mirada.
4. **Fase B** (`make prueba-final-evaluar`):
   - escribe `reports/prueba_final/miradas.json` (miradas = 1, fecha, declarado, commits), con commit
     y push, **antes** de calcular cualquier métrica;
   - se niega a correr si ya hay una mirada;
   - calcula en un solo paso todo lo de esta ficha y de la 009.

## Prueba final (Bronce; una sola mirada)
- **Autorización:** Tomás me autorizó de forma explícita en la sesión del 2026-12-13 a correrla sin
  consultarlo, si `auditor-leakage` y `revisor-estadistico` aceptan el congelado y el ensayo. Antes de
  la fase B cumplo los puntos de la skill `/prueba-final`:
  - existe una ficha con hipótesis y criterio escritos antes;
  - el auditor aprobó y no hay hallazgos abiertos;
  - el número de miradas previas es 0 (bitácora).
- **Muestra:** 2024/25–2025/26, los partidos con resultado y cierre de referencia (≈ 3.504).
- **Predicción inválida del declarado:** NaN, valores fuera de (0, 1) o suma que se aleja de 1 en
  más de 1e-9.
  - Se reemplaza por (1/3, 1/3, 1/3), con log-loss ln 3, y se cuenta en el informe. No se corrige.
  - Un NaN en un baseline detiene la fase A.
- **Criterio de Bronce** (A.9, sin cambios): contra **cada** uno de los cuatro baselines
  (Dixon-Coles de referencia, DC-justo, DC-005, CatBoost + pi), IC 95 % de Δ log-loss entero bajo
  cero **y** Δ RPS ≤ 0.
  - El IC es bootstrap de bloques de fecha de decisión (`matchweek_block`), percentil, B = 2.000,
    semilla 0, con `metrics.block_bootstrap`.
  - B = 10.000 va al lado, solo descriptivo.
- **Desglose obligatorio, que no cambia el veredicto:** 2024/25 ("con Pinnacle") y 2025/26 ("sin
  Pinnacle").
- **Redacción escrita de antemano:**
  - Si cumple contra los cuatro: "En la prueba final (2024/25–2025/26), [modelo] le gana a los cuatro
    baselines congelados (Δ contra DC-005 [IC]): Bronce."
  - Si no: "En la prueba final, [modelo] no le gana a todos los baselines congelados; no alcanza
    Bronce." Sigue una lista por baseline con Δ [IC], Δ RPS y qué condición falla (IC, RPS o
    ambas). Para cada baseline con IC entero sobre cero: "queda peor que [baseline] (Δ [IC])". Si
    ningún IC queda sobre cero, agrego: "La potencia esperada era ≈ 0,0035 contra DC-005; no concluyo
    que no haya ventaja."
- **Después de la mirada no se ajusta nada.** Las versiones posteriores no reclaman Bronce sobre esta
  muestra.

## Qué espero
- En validación, S-log ≤ DC-tiros por 0,000–0,0010; S-cb, similar o peor (más varianza).
- En la prueba final, Δ contra DC-005 de −0,0005 a −0,0015: **no alcanza Bronce**.

## Contra el jardín de senderos
- Dos candidatos declarados, con hiperparámetros fijos y sin búsqueda. No entran variables nuevas
  después de ver números; las de jugadores, solo por la regla de arriba.
- Una sola prueba final para todo: Bronce aquí, y Plata y Oro en la 009, en la misma fase B.
- **Errores encontrados por la auditoría:**
  - antes de la fase B: los corrijo y repito esta ficha sin decisiones nuevas;
  - después: los corrijo, reporto las dos versiones y **no** reclamo Bronce con la corregida.

---

## Resultado
**Validación** (2026-12-13, `make stack` → `reports/stack_validacion.md`; descriptivo y no ciego).
Sin variables H2: la 007 no cumplió. n = 8.954.

| Modelo | Log-loss | RPS | ECE |
|---|---|---|---|
| **S-log** | **0,98699** | 0,20040 | 0,0092 |
| S-cb | 0,98727 | 0,20061 | 0,0088 |
| DC-tiros | 0,98782 | 0,20102 | 0,0121 |
| H1-tiros | 0,98815 | 0,20101 | 0,0122 |
| DC-005 | 0,98835 | 0,20118 | 0,0100 |
| DC-justo | 0,99061 | 0,20186 | 0,0117 |
| CatBoost + pi | 0,99064 | 0,20157 | 0,0186 |
| Dixon-Coles de referencia | 0,99178 | 0,20214 | 0,0124 |
| Mercado cierre | 0,97064 | 0,19555 | 0,0098 |

- **Modelo puro declarado: S-log**, por la regla de selección: menor log-loss, y todas las
  diferencias superan 1e-5, así que no hubo desempate. Su ventaja sobre S-cb (0,00028) es ruido: es
  la regla puntual pre-registrada, no evidencia de superioridad.
- **S-log contra los baselines** (Δ log-loss con IC de bloques de fecha, B = 2.000):
  - Dixon-Coles de referencia: −0,00479 [−0,00694; −0,00259];
  - DC-justo: −0,00361 [−0,00568; −0,00144];
  - CatBoost + pi: −0,00365 [−0,00603; −0,00124];
  - **DC-005: −0,00136 [−0,00333; +0,00063], no se distingue.**
  - Δ RPS < 0 en los cuatro. Por temporada contra DC-005: +0,0006, −0,0034, +0,0001, −0,0002 y
    −0,0039.
- **Temperatura de S-cb:** 1,03–1,05, aplicada. La de S-log (1,03–1,06) solo se informa.
- **Ensayo general** (`make prueba-final-ensayo`, 2022/23–2023/24 como pseudo-prueba, con la vía
  cerrada):
  - todo el flujo corre;
  - los cuatro baselines y los insumos reproducen sus predicciones de desarrollo con diferencia 0
    (H1: 3e-16);
  - el ensayo es **optimista**, porque esas temporadas son parte de la muestra donde se eligió S-log;
  - S-log − DC-005 = −0,00205 [−0,00468; +0,00072]: Bronce fallaría por el IC contra DC-005;
  - dos corridas del flujo difieren en ≈ 1e-12 (coma flotante de H1 propagada). No cambia ninguna
    cifra informada.
- **Declaraciones:**
  - **Orden de commits:** el congelado de la 008 (`744d97b`) se subió antes que el resultado escrito
    de la 007 (`d9fce17`). El orden de **ejecución** sí respetó la regla: `h2_validacion.md` a las
    10:29:26 y `stack_seleccion.json` a las 10:30:22.
  - S-log usa `LogisticRegression` con `tol` = 1e-4 por defecto (scikit-learn fijado por `uv.lock`),
    que no llega al óptimo exacto (efecto ≈ 2e-5). El modelo declarado es ese procedimiento, y no se
    cambia.
  - El campo `commit_codigo` de `modelo_puro.json` (`486b637`) es el HEAD al momento de congelar. El
    congelado mismo se subió en `744d97b`.

**Prueba final: única mirada** (2026-12-13).
- Fase A `25f5003`: 3.504 filas por modelo, 0 NaN, 0 ajustes de respaldo.
- Mirada registrada en `c695d4e` a las 14:12:23 UTC, **antes** de calcular métricas.
- Resultado en `46b2e7d`: `reports/prueba_final/informe.md` y `resultado.json`.

n = 3.504 (2024/25 y 2025/26, 1.752 cada una), 113 bloques de fecha y 0 predicciones inválidas.

| S-log contra | Δ log-loss [IC 95 %, B = 2.000] | Δ RPS |
|---|---|---|
| Dixon-Coles de referencia | −0,00623 [−0,00923; −0,00330] | −0,00190 |
| DC-justo | −0,00684 [−0,00969; −0,00392] | −0,00199 |
| **DC-005** | **−0,00515 [−0,00789; −0,00245]** | −0,00150 |
| CatBoost + pi | −0,00445 [−0,00715; −0,00142] | −0,00140 |

- Por temporada, contra DC-005: −0,0058 (2024/25, con Pinnacle) y −0,0045 (2025/26, sin
  Pinnacle).
- **Frase (regla pre-escrita):** "En la prueba final (2024/25–2025/26), s_log le gana a los cuatro
  baselines congelados (Δ contra DC-005 = −0,00515 [−0,00789; −0,00245]): Bronce."

**Auditoría posterior** (`auditor-leakage`, 2026-12-13): **resultado válido con reservas**.
- Mutantes de goles y tiros con fecha ≥ día de la decisión en 2024/25–2025/26 (10 cortes por modelo,
  y 3 cortes globales para CatBoost + pi): ninguna predicción de la decisión cambia; las posteriores
  sí cambian.
- Ratings, contexto y apilador sin fuga.
- Reproducción independiente idéntica, también regenerando S-log (diferencia 0). Con semillas 1–3 y
  con bloques mensuales, el IC contra DC-005 no cambia de signo.
- **Reserva (hallazgo H1 de la auditoría, media):** H1-tiros, uno de los insumos, usa los tiros
  **sin** el rezago de 3 días que la ficha 006 fijó para DC-tiros.
  - Es el incumplimiento de la regla 1 que la ficha 003 dejó declarado como abierto, y que nunca
    corregí en H1.
  - Afecta a los partidos con algún partido de su liga en [C − 2, C − 1]: 685 de 3.504.
  - **Análisis post hoc:** en los 2.819 partidos donde el rezago no altera directamente la
    predicción de H1-tiros, S-log sigue ganándole a los cuatro baselines (detalle en Decisión):
    - DC-005: −0,00436 [−0,00742; −0,00110];
    - Dixon-Coles de referencia: −0,00652;
    - DC-justo: −0,00695;
    - CatBoost + pi: −0,00401.

    Todos con IC bajo cero.
  - En los 685 afectados, Δ = −0,00841 [−0,01451; −0,00206].
- **Por qué el Δ es mayor que en validación** (descriptivo):
  - S-log − DC-005 varía entre temporadas con una DE ≈ 0,0021 (de +0,0006 en 2019 a −0,0044 en
    2018). La prueba se parece a 2018 y 2023; la validación incluía 2020 y 2021 (pandemia), donde
    H1-tiros y CatBoost + pi rindieron peor.
  - En la prueba, H1-tiros − DC-005 = −0,0031 (en validación, −0,0002).
  - El aporte del apilado sobre H1-tiros es parecido: −0,0012 en validación y −0,0020 en la prueba.
    Sobre DC-tiros, el mejor insumo en validación, es −0,0008 en validación.
  - Las cinco ligas quedan entre −0,0042 y −0,0062.

## Decisión
**Declaración tardía (falla de protocolo):** H1-tiros arrastraba el incumplimiento de la regla 1
(tiros sin `disponible_desde`), que la ficha 003 dejó abierto con la indicación "declararlo antes
de A6/A7". No lo declaré ni lo corregí antes de congelar. Esta ficha decía que los insumos eran
"walk-forward y sin fuga", y eso no era del todo cierto para los tiros de H1.

**Bronce del modelo declarado: alcanzado**, según el criterio literal de A.9:
- S-log estaba declarado y congelado antes de la mirada, y hubo una sola mirada;
- los cuatro IC (B = 2.000) quedan bajo cero, con Δ RPS < 0 en los cuatro.

La cláusula "los corrijo, reporto las dos versiones y no reclamo Bronce con la corregida" no le
quita el Bronce al declarado, pero obliga a reportar la versión corregida (abajo).

**Análisis post hoc del auditor** (después de la mirada): partidos sin ningún partido de su liga en
[C − 2, C − 1], es decir, donde el rezago no altera directamente la predicción de H1-tiros. Los pesos
del apilador sí se entrenaron con H1 sin rezago, así que este análisis no aísla del todo el efecto.

| S-log contra | 2.819 partidos "limpios" | 685 partidos afectados |
|---|---|---|
| Dixon-Coles de referencia | −0,00652 [−0,00980; −0,00317] | −0,00502 [−0,01142; +0,00143] |
| DC-justo | −0,00695 [−0,01056; −0,00336] | −0,00640 [−0,01252; +0,00014] |
| DC-005 | −0,00436 [−0,00742; −0,00110] | −0,00841 [−0,01451; −0,00206] |
| CatBoost + pi | −0,00401 [−0,00715; −0,00085] | −0,00624 [−0,01305; +0,00106] |

Δ RPS limpio: −0,0022, −0,0023, −0,0015 y −0,0013. El Δ mayor en los afectados contra DC-005 es
compatible tanto con ruido como con una ventaja por tiros todavía no publicados: no se puede
distinguir.

**Versión corregida, pre-declarada antes de correrla (S-log-r3, sin reclamo):**
- **Especificación:** idéntica a S-log, con un solo cambio. H1-tiros se reemplaza por H1-tiros-r3:
  - un partido del día D aporta sus tiros a H1 solo si D + 3 ≤ C;
  - sus goles siguen con D < C;
  - no cambia ningún hiperparámetro de H1 (`reports/h1_params_tiros.json`).
- **Datos:** el apilador se reentrena con las predicciones de H1-tiros-r3 de 2014/15 en adelante,
  con la misma regla por temporada.
- **Evaluación:** sobre la misma muestra de la prueba (n = 3.504), con el mismo criterio y el mismo
  bootstrap. Se anota en `reports/prueba_final/miradas.json` como "corrida correctiva, sin reclamo".
- **Redacción escrita ahora:**
  - si S-log-r3 queda con IC bajo cero contra los cuatro baselines: "La versión corregida
    (S-log-r3) también le gana a los cuatro baselines (Δ contra DC-005 [IC]); el Bronce queda
    confirmado con insumos disponibles en tiempo real";
  - si algún IC incluye el cero: "Bronce formal del modelo declarado; no confirmado con insumos
    disponibles en tiempo real (S-log-r3: [lista de Δ e IC])".
- La corrida se hace cuando exista el rezago opcional en `h1.run_filter`, que reproduce exactamente
  H1-tiros con el valor por defecto.

**Corrida correctiva S-log-r3** (2026-12-13; código `da9e5d8` subido antes de correr; anotada en
`miradas.json` como "corrida correctiva, sin reclamo"; `reports/prueba_final/correctiva_r3.md`):

| S-log-r3 contra | Δ log-loss [IC 95 %, B = 2.000] | Δ RPS |
|---|---|---|
| Dixon-Coles de referencia | −0,00621 [−0,00919; −0,00327] | −0,00189 |
| DC-justo | −0,00682 [−0,00969; −0,00388] | −0,00199 |
| DC-005 | −0,00513 [−0,00788; −0,00246] | −0,00150 |
| CatBoost + pi | −0,00443 [−0,00713; −0,00145] | −0,00140 |

S-log-r3 − S-log = +0,00002 [−0,00003; +0,00007]: el rezago de tiros casi no cambia nada.

**Frase (redacción escrita antes):** "La versión corregida (S-log-r3) también le gana a los cuatro
baselines (Δ contra DC-005 = −0,00513 [−0,00788; −0,00246]); el Bronce queda confirmado con insumos
disponibles en tiempo real."

**Frase pública definitiva:** "En la prueba final (2024/25–2025/26, cinco ligas, una sola mirada),
mi modelo puro (un apilamiento de cuatro modelos, sin datos de mercado) tiene menor log-loss que
mis cuatro baselines congelados (contra el mejor, DC-005: Δ = −0,0051 [−0,0079; −0,0024]). La
versión corregida, con todos los insumos disponibles en tiempo real, da lo mismo
(Δ = −0,0051 [−0,0079; −0,0025]). Sigue siendo 1,5 % peor que el cierre del mercado y no muestra
ventaja para apostar (sin Plata ni Oro)." Base: "En la prueba final (2024/25–2025/26, cinco ligas, una sola
mirada), mi modelo puro (un apilamiento de cuatro modelos, sin datos de mercado) tiene menor
log-loss que mis cuatro baselines congelados (contra el mejor, DC-005: Δ = −0,0051
[−0,0079; −0,0024]). Sigue siendo 1,5 % peor que el cierre del mercado y no muestra ventaja para
apostar (sin Plata ni Oro)."

**Otras decisiones:**
- El Δ esperable a futuro es probablemente menor que −0,005. El promedio 2017–2023 fue −0,0020
  [−0,0037; −0,0002].
- Las versiones posteriores no reclaman Bronce sobre esta muestra.
- **En vivo:** el challenger S-log usa H1-tiros-r3.

## Revisión estadística
Revisión del diseño (2026-12-13, antes del código): **acepta con reservas**. Bloqueantes
incorporados:
- desviación de la 006 declarada;
- la 008 espera a la 007, con la regla de entrada de H2 fijada;
- vía explícita, parámetros de H1 versionados y ensayo general;
- prueba final en dos fases, con el contador escrito antes de leer resultados;
- NaN y columnas constantes definidos;
- autorización de Tomás documentada, con los puntos de `/prueba-final`.

Relectura: **acepta con reservas**, sin bloqueantes. Precisé que los resultados de la prueba entran
solo como entrenamiento walk-forward, el entrenamiento del ensayo y las variables H2 en la fase A.

Menores incorporados:
- hiperparámetros en muestra declarados;
- forma, cotas y ventana de T, con la desviación de A.6;
- recorte, intercepto, `thread_count` y ascendidos de 2014/15;
- B = 2.000 de A.9 para el veredicto y 10.000 al lado;
- redacción con "queda peor" y la condición que falla.

Revisión final antes de la mirada (2026-12-13): **acepta con reservas**, sin bloqueantes
estadísticos.
- La selección de S-log siguió la regla.
- No tocar `tol` es correcto.
- Reservas atendidas arriba: Resultado escrito, orden de commits 007/008 declarado, `tol` y
  `commit_codigo` declarados.

**Auditoría previa a la prueba final** (`auditor-leakage`, 2026-12-13): **no apta tal como
estaba**. Sin fuga, pero con dos fallos de protocolo en la fase B que podían quemar la muestra sin
dar resultado. Corregidos sin decisiones nuevas:
- **B1:** un `numpy.bool` rompía el JSON después de registrar la mirada. Ahora los booleanos se
  convierten, y el informe se escribe antes que el JSON.
- **B2:** si el push del registro era rechazado (los bots escriben en `main`), la mirada quedaba
  registrada sin evaluar. Ahora hay reintentos con `pull --rebase`, y si el push no sale se deshace
  el registro, sin haber leído ninguna métrica.
- **M1 y M2:** se agregó una comprobación previa (`preflight`), antes de registrar la mirada:
  - SHA de la fase A y de `base.parquet`;
  - parámetros de la mezcla por temporada;
  - controles estructurales;
  - árbol limpio y HEAD igual al remoto.

  Además, la 2c se lee del manifiesto commiteado.
- **M3:** tests de `prueba_final.py` (`tests/test_prueba_final.py`).
- **L3, L5 y L7:**
  - el manifiesto informa los ajustes de respaldo y el SHA de `base.parquet`;
  - las predicciones de desarrollo se verifican contra `modelo_puro.json` antes de mezclarlas;
  - el informe trae el desglose por temporada.

Revisión del resultado (2026-12-13, después de la mirada): **acepta con reservas**.
- El criterio literal de Bronce se cumple, y la cláusula de errores no le quita el Bronce al
  declarado.
- Faltaba reportar la versión corregida (pre-declarada arriba como S-log-r3) y declarar la falla de
  protocolo.
- La submuestra queda rotulada como post hoc, y la frase pública queda corregida y en espera de la
  corrida correctiva (hecha después, `d031a38`: confirma el Bronce).
