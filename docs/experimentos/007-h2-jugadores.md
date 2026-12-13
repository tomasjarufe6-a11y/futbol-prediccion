# 007 — H2: valor y disponibilidad del once probable (Transfermarkt)

- Escrita: 2026-12-13 (hora de Chile), antes de construir las variables y antes de mirar cualquier
  métrica con ellas. Pasa por `revisor-estadistico` antes del commit; el commit y el push son la
  prueba.
- Fase: A5
- Estado: cerrada (no cumple el criterio)

## Contexto
- Es la **primera señal que no se ha mirado en validación**: ninguna ficha anterior usó datos de
  jugadores. Por eso esta validación sí es ciega para la señal, aunque no lo es para DC-005, que es
  su base.
- Datos: ingesta de Transfermarkt (`make tm`, commit `a1aab7c`; CC0). Cobertura de apariciones y
  titulares de ~100 % desde 2013/14, con SP1 2018/19 al 87 % en alineaciones.
- **Limitación para el vivo:** el dataset no se actualiza desde julio de 2026 y no tiene 2026/27.
  Si H2 entra:
  - la 008 ajusta y congela en el mismo comando la variante **sin H2** de cada candidato;
  - el vivo usa esa variante, con nombre propio, y nunca imputa H2 en el modelo con H2;
  - Bronce se reclama con el modelo declarado: Transfermarkt cubre la prueba final (apariciones
    hasta 2026-06-28, valoraciones hasta 2026-06-12).

## Hipótesis
El marcador y los tiros no ven quién juega. Dos cosas que se conocen en el instante de decisión
deberían agregar información a DC-005:
1. el **valor de mercado del once probable** de cada equipo, que es un prior de calidad
   independiente de los resultados y pesa sobre todo en ascendidos y a inicio de temporada;
2. las **ausencias** de titulares habituales y las expulsiones del partido anterior (suspensión).

## Variables (fijadas ahora; ninguna otra)
Por equipo y fecha de decisión (día C):
- **Datos que se pueden usar:**
  - apariciones de `tm_appearances` con `disponible_desde` ≤ C (partido del día D: D + 1 ≤ C);
  - valoraciones con `disponible_desde` ≤ C;
  - `is_starter` se lee **solo** de `tm_appearances`, nunca de `tm_lineups`, cuyo
    `disponible_desde` = D admitiría el partido predicho cuando D = C.
- **Ventana:** solo los partidos de liga del equipo **en esa liga**, de la temporada actual y de la
  inmediatamente anterior.
- **Once probable:** los 11 jugadores con más minutos en los últimos 5 partidos de la ventana.
  - Desempate: más minutos en el más reciente; después, `player_id` menor.
  - Si el equipo tiene menos de 5 partidos en la ventana, uso los que haya. Con 0 (ascendido en su
    primer partido, ≈ 14 equipos-partido por temporada), `v` = NaN y `aus` = 0.
  - No hay respaldo con otras ligas: la ingesta solo tiene las 5 grandes, y ninguno de los
    ascendidos jugó en otra de ellas la temporada anterior. La hipótesis "pesa en ascendidos" se
    prueba desde su segundo partido.
- **`v` = log(1 + valor del once en millones de euros).** El valor de cada jugador es su última
  valoración con `disponible_desde` ≤ C, sin tope de antigüedad.
  - Si la ventana tiene < 11 jugadores distintos, `v` = log(1 + 11 × media de los disponibles).
  - Con < 7 jugadores, `v` = NaN.
  - Jugadores sin valoración: llevan la mediana de los que sí tienen. Con < 7 valorados, `v` = NaN.
- **`aus`** = número de jugadores con ≥ 3 titularidades en los últimos 5 partidos de la ventana que
  **no** fueron titulares en el más reciente. Es una medida aproximada de lesión o rotación.
  - Un partido con `is_starter` nulo no cuenta como titularidad ni como "el más reciente": se usa el
    anterior que tenga el dato.
  - Con < 3 partidos con dato, `aus` = 0 por construcción.
- **`roja`** = jugadores con `red_cards` ≥ 1 **o** `yellow_cards` = 2 (doble amarilla, codificada
  aparte en Transfermarkt) en el último partido de liga del equipo **de la misma temporada**. En la
  fecha 1, `roja` = 0.
- **Entran al modelo seis variables:**
  - `dv` = v_local − v_visita, con NaN imputado en 0;
  - `dv_nan` = +1 si falta `v_local`, −1 si falta `v_visita`, 0 si no falta ninguno o faltan los dos;
  - `aus_local`, `aus_visita`, `roja_local` y `roja_visita`.
- **Limitaciones declaradas:**
  - solo se ven partidos de liga de las 5 grandes: no copas, Europa ni selecciones, ni suspensiones
    por acumulación de amarillas;
  - el valor de mercado puede tener revisiones retroactivas que no puedo verificar con una sola foto
    de 2026;
  - `club_id_at_valuation` parece ser el club actual o final, no el de la fecha: queda **prohibida**,
    igual que `estado_actual_*`;
  - una fila con 0 minutos cuenta como aparición;
  - los umbrales (5, 11, 7, ≥ 3, temporada anterior) están fijados sin mirar resultados, y
    `make h2-features` no lee la columna de resultado.

## Diseño de la prueba (aislar la señal)
- **C-log (control):** regresión logística multinomial sobre log(p_h/p_d) y log(p_a/p_d) de DC-005.
  Es una recalibración de DC-005, sin información nueva.
- **P-log (con jugadores):** las mismas dos variables, más las seis de H2.
- Ambas son logísticas multinomiales con L2, `C` = 1, variables estandarizadas con el
  entrenamiento, `lbfgs` y `max_iter` 1.000.
- **Walk-forward por temporada:** para predecir la temporada s, entreno con las filas de 2014/15
  a s − 1 que tienen resultado y predicción de DC-005; un ajuste por temporada antes de su primera
  decisión.
- **Δ = P-log − C-log**, sobre los mismos partidos: aísla la señal de jugadores de cualquier efecto
  de recalibración.
- **Test de fuga:**
  - mutante: alterar apariciones, valoraciones o expulsiones con `disponible_desde` > C no cambia
    las variables de esa decisión;
  - control de poder: alterar las de un partido con D + 1 = C sí las cambia;
  - verificación de que ningún dato de alineación del partido predicho entra (las titularidades
    del propio partido, con D = C, no se usan);
  - solo temporadas ≤ 2018/19.

- `preds_dc005` de 2014/15–2018/19 es walk-forward, con hiperparámetros en muestra (lo declara la
  ficha 008). No es fuga de evaluación en validación.

## Selección: ninguna
- No hay hiperparámetros que ajustar: las variables, el `C` y los umbrales quedan fijados arriba.
- **No hay compuerta en ajuste:** se cruza directo a validación con un solo cálculo.
- En 2014/15–2018/19 solo reporto, de forma descriptiva, los coeficientes de P-log y su SE en el
  último ajuste (2018/19), y la cobertura de cada variable.
- **Potencia, antes de cruzar:** SE del Δ pareado (P-log − C-log) fuera de muestra en
  2016/17–2018/19, con ambos esquemas, escalado a n = 8.954. MDE = 2,8·SE. Se anota en esta ficha
  con commit y push antes de `make h2-eval`. No es compuerta.

## Validación (2019/20–2023/24, n = 8.954, un solo cruce)
- **Criterio:** H2 cumple si
  - el IC 95 % de Δ log-loss (P-log − C-log) está entero bajo cero con bloques de fecha de decisión
    **y** con liga × temporada (percentil, B = 10.000, semilla 0);
  - **y** Δ RPS ≤ 0.
- **Secundario, descriptivo:**
  - P-log − DC-005 crudo;
  - Δ por temporada;
  - Δ con y sin ascendido;
  - Δ en las fechas 1–5 de la temporada contra el resto;
  - coeficientes por temporada;
  - P-log solo con `dv` y `dv_nan`, para saber si `aus` y `roja` entrarían a la 008 como ruido.
    No cambia la decisión: entran las seis o ninguna.
- **Redacción escrita de antemano** (la de la 006, con el mismo manejo de los esquemas):
  - Cumple: "En validación, el once probable (valor y ausencias) baja el log-loss sobre DC-005
    recalibrado (Δ [IC])."
  - IC bajo cero en ambos esquemas pero Δ RPS > 0: "… baja el log-loss (Δ [IC]) pero no el RPS;
    no cumple el criterio."
  - IC sobre cero en ambos esquemas: "… empeora el log-loss (Δ [IC])."
  - Solo un esquema excluye el cero: "… el IC de [esquema] excluye el cero y el de [otro] no; no
    cumple el criterio y no se distingue de forma robusta."
  - Signos opuestos: "… los dos esquemas excluyen el cero con signos opuestos; no cumple."
  - En otro caso: "… no se distingue de DC-005 recalibrado (Δ [IC]); no es un empate demostrado."

  Todas terminan con: "La señal de jugadores no se había mirado antes en esta validación."

## Qué espero
- Δ entre −0,001 y −0,003, concentrado en los ascendidos y en las primeras fechas.
- Con un IC de ≈ ±0,0015 (el de la 006), ese Δ queda en el borde: **"no se distingue" es
  probable**.
- `aus` y `roja` aportan poco: son medidas ruidosas y el mercado ya las ve. Esa parte sí es dudosa.

## Decisión según el resultado
- **Cumple:** las seis variables H2 entran a los dos candidatos de la ficha 008 (regla ya escrita
  allí).
- **No cumple:** no entran. El resultado negativo se publica y no hay segunda versión de H2 sobre
  esta validación: otro once probable, valor por posición o minutos esperados serían una ficha nueva
  y no ciega.

## Contra el jardín de senderos
- Las variables, los conteos, el modelo y el criterio están fijados antes de construir nada.
- Un solo cruce, con comandos separados:
  - `make h2-features`: construye las variables con `disponible_desde`; commit y push del código
    antes de correrlo;
  - `make h2-eval`: corre la comparación.
- SHA-256 de las variables y de las predicciones.
- Si la auditoría encuentra un error de código después de cruzar, lo corrijo, repito sin decisiones
  nuevas y reporto las dos versiones.

---

## Resultado
**Antes de cruzar** (2026-12-13; `make h2-features` y `make h2-power`, sin ninguna métrica de
validación):
- **Variables:** 18.085 partidos (2014/15–2023/24), construidas en 2 s.
  - Cobertura de `v`: 96,8 % en 2014/15 (faltan valoraciones al inicio en E0 y SP1) y 99,4–99,8 %
    después.
  - `aus` medio ≈ 2,1; `roja` > 0 en ≈ 10 % de los partidos.
  - Anomalía de datos que dejo tal cual, por literalidad: 34 casos con `aus` ≥ 8 vienen de partidos
    con el dato de titular, pero con 0 titulares marcados.
- **Potencia:** SE del Δ (P-log − C-log) fuera de muestra en 2016/17–2018/19 (n = 5.478),
  escalado a n = 8.954: 0,00085 (bloques de fecha) y 0,00072 (liga × temporada).
  - **MDE 80 % ≈ 0,0024.** El Δ esperado (−0,001 a −0,003) queda en su mayor parte bajo el MDE.
- **Lecturas literales del código** (ninguna cambia la ficha):
  - "ventana con < 11 jugadores" = jugadores distintos en los últimos 5 partidos;
  - `dv` se imputa después de la resta;
  - la mediana de los valorados se usa antes de la media de disponibles;
  - `alpha` = 1/C = 1 (el mismo objetivo; `C` está deprecado en scikit-learn 1.10);
  - SE de los coeficientes con la pseudoinversa de la Hessiana;
  - "fechas 1–5" = ambos equipos con ≤ 4 partidos de liga previos en la temporada.
- **SHA-256:**
  - `h2_features.parquet`: 31d5ed2ce500f6b96a0f86e0433555efdb7a5c5ba316c4fd7f4479af0aa70cde
  - `h2_potencia.json`: deea28770536063fc6f512f0db48416941ee947ef55b928803d57f42fd200c17

**Validación** (2026-12-13, un solo cruce, `make h2-eval` → `reports/h2_validacion.md`). n = 8.954,
299 bloques de fecha y 25 de liga × temporada, B = 10.000, semilla 0.

| Modelo | Log-loss | RPS |
|---|---|---|
| DC-005 | 0,98835 | 0,20118 |
| C-log (DC-005 recalibrado) | 0,98903 | 0,20126 |
| P-log (+ seis variables H2) | 0,98850 | 0,20092 |

**Criterio** (P-log − C-log):
- Δ log-loss: −0,00053 [−0,00162; +0,00060] con bloques de fecha, y [−0,00190; +0,00094] con
  liga × temporada.
- Δ RPS: −0,00034 [−0,00067; +0,00001].

**No cumple.**

**Frase (regla pre-escrita):** "En validación, el once probable (valor y ausencias) no se distingue
de DC-005 recalibrado (Δ = −0,00053 [−0,00162; +0,00060]; liga × temporada:
[−0,00190; +0,00094]); no es un empate demostrado. La señal de jugadores no se había mirado antes en
esta validación."

**Secundarios (descriptivos; no cambian la decisión):**
- P-log − DC-005 crudo: +0,00015 [−0,00128; +0,00160]. Recalibrar DC-005 con una logística lo
  **empeora** (C-log 0,98903 frente a 0,98835).
- Δ por temporada: +0,0024, −0,0017, +0,0001, −0,0013 y −0,0021.
- Con ascendido: +0,0009 [−0,0016; +0,0034]. Sin ascendido: −0,0010 [−0,0024; +0,0003]. La
  hipótesis "pesa en ascendidos" no se ve.
- P-log solo con `dv` y `dv_nan`: −0,00093 [−0,00173; −0,00010] con bloques de fecha.
  - **No es un hallazgo:** es un secundario que ya miré, y la ficha fijó "entran las seis o
    ninguna", sin segunda versión. Además, su IC existe solo con bloques de fecha (no se calculó con
    liga × temporada, así que ni siquiera cumpliría el criterio doble) y es 1 de ≥ 6 secundarios sin
    corrección por multiplicidad.
  - Que `aus` y `roja` sumen ruido (P-log de seis − P-log de dos = +0,00040 [−0,00034; +0,00116]) es
    una pista para una ficha futura, **no ciega** en esta validación.
- Coeficientes: `dv` en el contraste A − D es estable y negativo (−0,18 a −0,26, con SE ≈ 0,05–0,07);
  `aus_visita` y `roja_visita` son positivos en H − D.
- El efecto observado (≈ 0,0005) queda bajo el MDE anotado antes de cruzar (≈ 0,0024).

**Auditoría** (`auditor-leakage`, 2026-12-13): **sin fuga**.
- Orden verificado: ficha → código → variables y potencia → validación.
- Reimplementó las variables con un bucle ingenuo: 0 discrepancias en 18.085 partidos × 8 columnas,
  y el mismo SHA.
- Mutantes propios en 8 cortes: las variables no cambian ante datos posteriores a C, y el control de
  poder sí las cambia.
- `tm_lineups` no se lee.

Hallazgos:
- **H1, numérico:** `LogisticRegression` usa `tol` = 1e-4 por defecto y para antes del óptimo. Al
  óptimo exacto, Δ = −0,00051 [−0,00161; +0,00062] y [−0,00189; +0,00097], con la misma frase. La
  ficha no fijó `tol`, así que no es una desviación. Lo mismo vale para S-log en la ficha 008, que no
  se cambia, porque sería una variante elegida después de ver la validación.
- **H2:** el secundario solo con `dv` no puede entrar a la 008 (ver arriba).
- **H3:** 9 partidos con la fecha de Transfermarkt a ±1 día de la maestra. Ninguno deja entrar un
  partido del mismo día; `h2.py` usa la fecha de la maestra.
- **H4:** un partido emparejado no tiene apariciones (`roja` = 0).

**SHA-256** de las predicciones: en `reports/h2_validacion.md`.

## Decisión
- **Resultado negativo, tal como estaba pre-registrado.** Las variables H2 **no entran** al
  combinador. La ficha 008 se corrió sin capa de jugadores, y no hay segunda versión de H2 sobre
  esta validación.
- **Lectura** (interpretación, no resultado): el valor de mercado del once tiene un coeficiente
  estable, pero en esta muestra no agrega a DC-005 de forma distinguible. Las ausencias y
  expulsiones, tal como las medí, parecen ruido.
- **Pendiente con ficha propia, no ciega:** valor del once como única variable. Tampoco se puede usar
  en vivo mientras Transfermarkt siga detenido.

## Revisión estadística
Revisión del diseño (2026-12-13, antes de construir las variables): **acepta con reservas**.
Bloqueantes incorporados:
- `roja` incluye la doble amarilla (2.267 casos que se perdían);
- la ventana es temporada actual + anterior, sin respaldo de otras ligas;
- `dv_nan` con signo;
- once incompleto y `is_starter` nulo definidos, con `is_starter` leído solo de apariciones;
- variante sin H2 congelada para el vivo.

Menores incorporados:
- `club_id_at_valuation` prohibida;
- limitaciones declaradas;
- potencia antes de cruzar;
- secundario solo con `dv`;
- "sobre DC-005 recalibrado";
- walk-forward de `preds_dc005` declarado.
