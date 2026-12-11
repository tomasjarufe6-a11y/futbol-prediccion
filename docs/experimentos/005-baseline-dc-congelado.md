# 005 — Congelar el baseline Dixon-Coles (DC-005)

- Escrita: 2026-12-10 (hora de Chile), antes del código. El diseño pasó por `revisor-estadistico`
  antes del commit (aceptado con reservas; sus cambios están incorporados). El commit y el push de
  esta ficha son la prueba.
- Fase: A4 (cierre del baseline)
- Estado: cerrada

## Rol y advertencia
Esta ficha **no prueba H1**. Su único objetivo es fijar, con datos de ajuste, un Dixon-Coles de goles
con ventana y λ de ascendidos elegidos por grilla, y después no tocarlo más. **No es el mejor
Dixon-Coles posible:** más abajo listo lo que le falta frente a H1.

**No es ciega en validación.** En la ficha 004 el auditor ya cruzó a validación variantes con
ventana de 8 años y λ propio de ascendidos: la mejor dio 0,98838 de log-loss y H1-tiros − esa
variante = −0,0002. Las dos dimensiones nuevas se eligieron mirando diagnósticos de validación, lo
que favorece al baseline.

## Qué espero
- La elegida será la variante del auditor o una vecina. Su log-loss de ajuste será ≤ 0,97543 por
  construcción.
- Log-loss de validación ≈ 0,9884 (lo ya visto) y H1-tiros − DC-005 ≈ −0,0002.

## Diseño (extiende `src/futbol/models/dc_fair.py` sin cambiar su verosimilitud)
- Mismo modelo que DC-justo, con dos parámetros nuevos:
  - **ventana** en días = años × 365; "toda" = sin cota inferior;
  - **λ de ascendidos** propio, `λ_asc = λ × m`, que se aplica a los equipos que no jugaron en la
    liga la temporada anterior a la de la decisión. Los equipos de la ventana que ya no están en la
    liga usan prior (0, 0) y λ.
- **Grilla factorial** (432 combinaciones). Contiene a DC-justo (ξ 0,0018, ventana 3, λ 2, m 1,
  o −0,15) y a la variante del auditor (ξ 0,0018, ventana 8, λ 2, m 4, o −0,15):
  - ξ ∈ {0,00045; 0,0009; 0,0018; 0,0036}
  - ventana ∈ {3; 5; 8 años; toda}
  - λ ∈ {0,5; 2; 8}
  - m ∈ {1; 4; 16}
  - o ∈ {0; −0,15; −0,30}

  "Toda" no es una ventana fija: son 9–13 años en ajuste, 14–18 en validación y 19–20 en la prueba
  final, y la selección no evalúa esos regímenes más largos. En el ajuste, "8 años" y "toda" casi
  coinciden.
- **Constantes** (iguales a la 004):
  - cotas de ρ ±0,3;
  - L-BFGS-B con tolerancias por defecto de scipy y arranque en el prior + (log 1,35; 0,25; −0,05),
    sin arranque en caliente;
  - `MAXG` = 11.
- **No convergencia:**
  - *En la grilla:* un reintento desde el ajuste anterior de esa liga. Si vuelve a fallar, la
    combinación sale de la grilla y lo reporto. Si es DC-justo o la variante del auditor, me detengo.
  - *Con DC-005 ya congelado* (validación, prueba final y vivo): el mismo reintento. Si falla, predigo
    esa fecha con el último ajuste convergido de la liga (los equipos nuevos quedan en su prior) y lo
    cuento en el informe.

## Selección (solo 2014/15–2018/19)
0. **Control, antes de ver el resto de la grilla:**
   - DC-justo debe dar 0,97685 ± 0,00001. Si no, hay un error y me detengo.
   - La variante del auditor debería dar 0,97543. Como su código no está en el repo, si difiere en
     más de 0,0001 reviso solo errores respecto de la definición de esta ficha, lo reporto y sigo. No
     ajusto la implementación para calzar con ese número.
1. Para cada combinación calculo el log-loss 1X2 un paso adelante en 2014/15–2018/19, agrupado sobre
   las cinco ligas: una sola configuración para todas y los mismos partidos para todas las
   combinaciones.
2. Gana la de **menor log-loss**. Entre las que queden a menos de 1e-6 del mínimo gana la más simple,
   en orden lexicográfico: ventana más corta, m menor, λ menor, |o| menor, ξ mayor.
3. **Bordes, una sola ronda:**
   - Si la elegida queda en un borde de ξ, λ o m, o en o = −0,30, agrego un valor hacia afuera en
     cada dimensión en borde (×2 o ÷2; o = −0,45).
   - Los valores nuevos se cruzan con la grilla completa de las demás dimensiones (y entre sí, si son
     varias), y repito el paso 2 sobre la unión.
   - No hay segunda ronda aunque la nueva elegida quede en otro borde: lo reporto.
   - o = 0 y la ventana (3 o "toda") no se amplían.
4. **Congelado:**
   - `make dc005-grid` carga solo temporadas ≤ 2018/19 y escribe `reports/dc005_params.json` y
     `reports/dc005_grid.csv`, en una ruta versionada porque `data/features/` está en `.gitignore`.
   - Copio los parámetros a esta ficha y hago commit y push.
   - `make dc005-predict` es un comando aparte: no acepta parámetros por línea de comandos y lee solo
     ese JSON.
5. **Una sola configuración cruza a validación.** No se calcula el log-loss de validación de
   ninguna otra combinación.

## Informe en validación (2019/20–2023/24, n = 8.954, mismos bloques que `make eval`)
Todo es **descriptivo**, porque nada de esto es ciego:
- DC-005 − DC-justo y DC-005 − CatBoost + pi: Δ log-loss y Δ RPS con IC 95 %.
- H1-tiros − DC-005, con:
  - los tres esquemas de dependencia;
  - el Δ por temporada;
  - el Δ con y sin recién ascendido.

**Regla:** el IC que va en la frase es el de bloques de fecha de decisión (percentil, B = 2.000,
semilla 0). Liga × temporada y la t sobre las 5 temporadas son robustez y se citan al lado. Sin p.

**Redacción escrita de antemano** (sin "empata": esta muestra no distingue diferencias menores que
±0,0015–0,002):
- Si el IC está entero bajo cero, tanto en bloques de fecha como en liga × temporada: "En
  validación, H1-tiros tiene menor log-loss que el Dixon-Coles congelado (Δ [IC])".
- Si el IC está entero sobre cero: "En validación, el Dixon-Coles congelado tiene menor log-loss que
  H1-tiros (Δ [IC])".
- En otro caso: "En validación, H1-tiros no se distingue del Dixon-Coles congelado (Δ [IC]); no es
  un empate demostrado".

Las tres terminan igual: "Las dimensiones de este baseline se eligieron mirando esta misma
validación, lo que lo favorece; la confirmación queda para la prueba final."

## Cierre del baseline (no se reabre)
- Después de esta ficha, **DC-005 no se toca**. Cualquier mejora a Dixon-Coles es un modelo nuevo
  con su propia ficha, no un baseline.
- Si DC-005 sale en validación peor que la variante del auditor, no vuelvo atrás: queda DC-005.
- Si la auditoría encuentra un error de código después de cruzar a validación, lo corrijo, repito la
  selección completa con esta ficha, sin decisiones nuevas, y reporto las dos versiones. La
  auditoría de fuga usa mutantes o temporadas de ajuste, nunca el log-loss de validación de otras
  configuraciones.
- Ni el auditor ni yo corremos variantes nuevas de baselines en validación sin ficha.
- **Lo que le falta a DC-005 frente a H1**, que dejo fuera a sabiendas:
  1. Señal de tiros: va en una ficha propia ("tiros en Dixon-Coles").
  2. Prior asimétrico de ataque y defensa. Es aceptable: H1-goles ajustó a₀ ≈ d₀ (−0,198 y
     −0,202), y la asimetría solo aparece con tiros.
  3. Nivel y ventaja de local acoplados a la ventana: con ventana larga y ξ bajo quedan más lentos.
     El período de ajuste no tiene ningún shock de localía, así que la grilla no ve ese costo, pero
     la validación (2019/20–2020/21, sin público) sí.
  4. Olvido por escalón entre temporadas, que es la única dinámica que H1 terminó usando
     (`v_temp`). DC solo tiene exp(−ξ·días).
  5. Predicción plug-in. H1 usa exp(η + var/2), lo que pesa en ascendidos y a inicio de temporada.
  6. Grilla gruesa frente al optimizador continuo de H1: el peor caso cuesta ≈ 0,0003, del orden del
     Δ esperado.
  7. Hiperparámetros elegidos en 2014–2018. Si "mi modelo puro" se elige en 2019–2023, la
     comparación de Bronce no es simétrica.

  No son desventajas:
  - λ_asc cubre el equivalente de H1 (`P0_NEW` = 0,10 ≈ λ 5; la grilla da λ·m de 0,5 a 128);
  - ρ se estima, mientras que H1 lo fija;
  - DC conserva la historia del equipo que vuelve a subir.

## Bronce (A.9) — nueva definición
- Mi modelo puro debe ganarle en la prueba final a **todos** los baselines congelados, cada uno
  identificado por commit y archivo de parámetros: Dixon-Coles de referencia, DC-justo, DC-005 y
  CatBoost + pi. En cada caso:
  - IC 95 % de Δ log-loss entero bajo cero (bootstrap de bloques de fecha de decisión, percentil,
    B = 2.000, semilla 0);
  - y Δ RPS ≤ 0.
- Como es una conjunción, no hace falta corrección por multiplicidad.
- **Una sola mirada:** Bronce se decide en la primera y única mirada con el modelo declarado (nombre
  y commit), que declaro antes de `/prueba-final`. Las versiones posteriores no pueden reclamarlo
  sobre la misma muestra.
- **Cambio respecto de A.9:** el IC se exige solo en log-loss; en RPS basta Δ ≤ 0, como en las
  fichas 003 y 004. A cambio, son cuatro baselines en vez de dos.
- **Potencia:** con ≈ 3.500 partidos y la dispersión de H1-tiros en validación, la potencia del 80 %
  exige una diferencia de ≈ 0,0035 contra los Dixon-Coles y de ≈ 0,006 contra CatBoost + pi, y la
  conjunción tiene menos. Si no pasa, reporto los IC y **no** concluyo que no hay ventaja.

## Decisión según el resultado
- DC-005 pasa a ser el baseline estadístico de referencia en A5 y A6, salga lo que salga contra H1.
- Corrijo A.9 del plan con la definición de Bronce de arriba.

---

## Resultado
**Congelado** (2026-12-10, `make dc005-grid`, solo temporadas ≤ 2018/19, 51 min; antes de calcular
cualquier métrica de validación de DC-005; ver Auditoría, punto 1):
- **Control:** DC-justo da 0,976847 (OK) y la variante del auditor 0,975427 (OK; confirma su
  número).
- **Grilla:** 432 combinaciones sin errores de convergencia. La primera elegida (ξ 0,0018, toda,
  λ 0,5, m 16, o −0,15) caía en el borde de λ (mínimo) y de m (máximo). Hice la única ronda de
  ampliación con λ = 0,25 y m = 32, cruzados con la grilla completa, y sobre la unión gana la misma.
  Ya no queda en ningún borde.
- La elegida usa la ventana "toda", que en ajuste difiere de 8 años en solo 0,00002. En validación y
  en la prueba final esa ventana son 14–20 años, un régimen que la selección no evaluó.
- **DC-005 = ξ 0,0018 · ventana toda · λ 0,5 · m 16 (λ de ascendidos = 8) · o −0,15.** Log-loss de
  ajuste 0,975229 (n = 9.130). Archivos: `reports/dc005_params.json` y `reports/dc005_grid.csv`.
- Las cinco mejores quedan a menos de 0,00004 entre sí: la elección es estable dentro de la zona de
  ventana larga, λ bajo y λ de ascendidos alto.


**Validación** (`make dc005-predict` y `make dc005-eval` → `reports/dc005_validacion.md`;
descriptivo y no ciego). n = 8.954, 299 bloques de fecha y 25 de liga × temporada; 0 partidos
predichos con el ajuste de respaldo.

| Modelo | Log-loss | RPS |
|---|---|---|
| H1-tiros | 0,98815 | 0,20101 |
| **DC-005** | **0,98835** | **0,20118** |
| DC-justo | 0,99061 | 0,20186 |
| CatBoost + pi | 0,99064 | 0,20157 |
| Dixon-Coles de referencia | 0,99178 | 0,20214 |
| Mercado cierre | 0,97064 | 0,19555 |

| Comparación | Δ log-loss [IC 95 %] | Δ RPS [IC 95 %] |
|---|---|---|
| DC-005 − DC-justo | −0,00225 [−0,00337; −0,00116] | −0,00068 [−0,00103; −0,00033] |
| DC-005 − CatBoost + pi | −0,00229 [−0,00464; +0,00008] | −0,00039 [−0,00104; +0,00029] |
| H1-tiros − DC-005 | −0,00020 [−0,00169; +0,00141] | −0,00017 [−0,00064; +0,00032] |

**H1-tiros − DC-005:**
- con bloques liga × temporada: [−0,00183; +0,00137]; t sobre las 5 temporadas = −0,24;
- por temporada: −0,0010, +0,0027, +0,0011, −0,0012 y −0,0028;
- con ascendido: −0,0026 [−0,0066; +0,0014]; sin ascendido: +0,0006 [−0,0010; +0,0024].

Lo esperado era ≈ 0,9884 y ≈ −0,0002; salió 0,98835 y −0,00020. No es una predicción confirmada:
reproduce lo que el auditor ya había visto en la 004 con una variante vecina (0,98838; −0,00023).
DC-005 − DC-justo excluye el cero, pero está sesgado a favor de DC-005 (no ciego): no lo cito como
mejora demostrada. El +0,00008 de DC-005 − CatBoost depende de la semilla (error de Monte Carlo
≈ ±0,00005 con B = 2.000).

**Frase (regla pre-escrita):** "En validación, H1-tiros no se distingue del Dixon-Coles congelado
(Δ = −0,0002 [−0,0017; +0,0014]); no es un empate demostrado. Las dimensiones de este baseline se
eligieron mirando esta misma validación, lo que lo favorece; la confirmación queda para la prueba
final."

**Auditoría** (`auditor-leakage`): sin fuga y sin desviaciones de las reglas. Confirmó el orden con
las horas del servidor de GitHub y reprodujo bit a bit los parámetros, las predicciones, DC-justo y
el informe. Hallazgos menores, ya corregidos o declarados:
1. Antes del congelado, `pytest` generó predicciones de 2019/20 con variantes no congeladas, en
   `tests/test_dc_fair.py` y `tests/test_h1.py`. No calculaban log-loss, así que no hubo información
   que pudiera influir. Por eso "antes de generar cualquier predicción de validación" no es literal:
   lo literal es que ninguna métrica de validación se calculó antes. Los tests ahora predicen
   2018/19 (`test_dc_fair.py` y `test_h1.py`). `tests/test_no_leakage_strict.py` sigue prediciendo
   2019/20 con el Dixon-Coles de referencia, un modelo ya congelado y sin métricas. Lo declaro así.
2. El reintento y el respaldo no se ejecutaron nunca (0 fallas). El auditor los forzó en ajuste y
   funcionan. Un matiz: en el respaldo, un ascendido que ya jugó antes en la liga queda con su
   estimación antigua, no con el prior. La redacción "los equipos nuevos quedan en su prior" vale
   solo para los ausentes del último ajuste.
3. El informe no mostraba el conteo de respaldo ni n y bloques; ahora sí.
4. `predict` acepta `--workers`, que solo reparte procesos; reproducido bit a bit.
5. La tolerancia de desempate (1e-6) es más fina que el ruido del optimizador (2e-6). No influye:
   la ganadora gana por 8,3e-6. En fichas futuras el desempate será ≥ 1e-5.

**DC-justo** queda identificado por el código desde `c2540d6`, que incluye el reintento. Sus
predicciones de 2014–2023 no cambian.

**SHA-256** de los artefactos congelados:
- `preds_dc005.parquet`: 95a71cee47a1fd74f72351f534c7f38545d5926b6c93a76181f10b0656442987
- `dc005_params.json`: b667cdc51f68c8c49659037504c29d1df808f8665ec2f42341278081d71e8414
- `dc005_grid.csv`: 48debb93d40bc1d45cb8f7f1e3df956c2385cd8f80be7ae7d99ea3a9d09f63b2

## Decisión
- **DC-005 es el baseline estadístico de referencia** en A5 y A6, tal como estaba pre-registrado, y
  no se toca más.
- **Baselines congelados para Bronce.** "Congelado" quiere decir código e hiperparámetros fijos; los
  parámetros del modelo se reestiman walk-forward. Código en el commit `abd85d9` (el de DC-005 es
  idéntico al de `4b085c6` salvo un comentario). Para cada uno, el SHA-256 de sus predicciones de
  2014/15–2023/24:

  | Baseline | Función | Hiperparámetros | SHA-256 de las predicciones |
  |---|---|---|---|
  | Dixon-Coles de referencia | `baselines.dixon_coles_predict` | ξ 0,0018, ventana 3 años, `min_matches` 6 (en el código) | 30a58202…2de2cb2 |
  | DC-justo | `dc_fair.predict` | `reports/dc_justo_params.json` (ξ 0,0018, λ 2, o −0,15; ventana 3, m 1) | d3dcf16f…9722870 |
  | DC-005 | `dc005` (`dc_fair.predict`) | `reports/dc005_params.json` | 95a71cee…6442987 |
  | CatBoost + pi | `baselines.catboost_pi_fit_predict` | en el código | 34ef0a68…9071768 |

- Corregí A.9 del plan con la nueva definición de Bronce (anotado en la bitácora, regla 6).
- **Lectura** (interpretación, no resultado): en esta muestra, un Dixon-Coles con historia larga y
  encogimiento fuerte de los ascendidos no se distingue de H1-tiros. El IC admite hasta 0,0017 a
  favor de H1 y hasta 0,0014 a favor de DC-005. Qué dimensión cierra la brecha viene del análisis
  exploratorio de la 004, no de esta ficha. De lo propio de H1 priorizo la señal de tiros, con apoyo
  exploratorio en esta misma validación; los puntos 2–5 de "lo que le falta" siguen sin probar.
- **Siguiente ficha:** tiros en Dixon-Coles, con criterio pre-registrado contra DC-005. Esa validación
  tampoco será ciega.
- **Dato para tener presente:** Bronce exige ganarle a DC-005 por ≈ 0,0035, y hoy H1-tiros está a
  −0,0002. Con los modelos actuales es casi inalcanzable.

## Revisión estadística
Revisión del diseño (2026-12-10, antes del código): acepta con reservas. Bloqueante corregido:
`data/features/` no se versiona, así que el congelado va a `reports/`. También cerré el desempate,
los bordes, la no convergencia, el control, la redacción con su caso faltante, la regla de qué IC
manda, el listado de desventajas, el detalle de Bronce y la potencia.

Revisión final (2026-12-10): **acepta con reservas**. El resultado y la decisión siguen el
pre-registro. Las reservas eran:
- la "Lectura" afirmaba equivalencia ("lo hace igual");
- atribuía causas que esta ficha no puede probar;
- la identificación de los baselines de Bronce estaba incompleta;
- A.9 no decía que el cambio se hizo después de ver validación.

Todo queda corregido arriba y en el plan.
