# 003 — H1: fuerza de equipo como proceso latente alimentado por tiros

- Escrita: 2026-12-10 15:55 (hora de Chile), antes de escribir el código del modelo. El commit de
  esta ficha es la prueba.
- Fase: A4
- Estado: resultado registrado para H1-goles y H1-tiros; H1-xG y H1-xG-estado pendientes (Understat)

## Contexto
Understat, la fuente de xG del plan, está en mantenimiento desde el 2026-12-10 ("We will come back
soon", verificado desde dos IP distintas). Por eso divido H1 en etapas que usan el mismo motor. Las
variantes con xG quedan declaradas aquí y se corren tal cual cuando Understat vuelva, sin rediseñarlas.

## Hipótesis
Si el ataque y la defensa de cada equipo son estados latentes que evolucionan en el tiempo (paseo
aleatorio) y el filtro se alimenta, además de los goles, de una señal menos ruidosa del volumen y la
calidad de las ocasiones, la predicción 1X2 es mejor que la de Dixon-Coles con decaimiento, que
trata las fuerzas como casi estáticas dentro de su ventana y solo ve goles.

## Diseño del modelo (fijado antes de ver ningún resultado)
- **Estado:** por equipo, ataque `a` y defensa `d` en escala logarítmica, con covarianza 2×2 por
  equipo (sin correlación entre equipos). Entre partidos, paseo aleatorio con varianza `q · días`.
- **Observaciones de un partido local h vs. visita v**, con log-tasas
  `η_h = μ_liga + hfa_liga + a_h − d_v` y `η_v = μ_liga + a_v − d_h`:
  - goles: verosimilitud de Poisson con peso `w_g`;
  - señal de ocasiones `x` (no entera): cuasi-verosimilitud de Poisson `w_x · (x·η − e^η)` sobre la
    misma log-tasa más un desplazamiento propio por liga.
- **Actualización:** filtro gaussiano aproximado (un paso de Newton / Laplace sobre los
  estados que intervienen: los cuatro de los equipos y los de la liga), secuencial por fecha. Ningún partido actualiza el estado antes de su fecha.
- **Entre temporadas:** encogimiento `a ← φ·a`, `d ← φ·d` y varianza extra `v_temp`. Los ascendidos
  parten en un nivel común `(a₀, d₀)` estimado en el entrenamiento.
- **Predicción:** `λ = exp(η + varianza/2)` y grilla de Dixon-Coles con ρ = −0,10 (el mismo valor
  elegido en 2012/13–2018/19 para A3) → probabilidades 1X2. En cada fecha de decisión el estado
  incluye solo los partidos con fecha anterior al día de la decisión, igual que el baseline.
- **Nivel y ventaja de local por liga** (`μ_liga`, `hfa_liga`, y el desplazamiento de la señal `x`):
  también son estados, con paseo aleatorio lento de varianza `q_liga · días`, para que la ventaja
  de local pueda caer en las temporadas sin público (Dixon-Coles la reestima en cada fecha).
  Parten de los promedios de 2005/06.
- **Hiperparámetros** (`q`, `q_liga`, `w_x`, `φ`, `v_temp`, `a₀`, `d₀`; `w_g` = 1 fijo): se ajustan
  **una sola vez** minimizando el
  log-loss 1X2 un paso adelante en **2014/15–2018/19**, y quedan congelados. En validación el modelo
  solo filtra; no se reajusta nada.

## Variantes (declaradas ahora; no se agregan otras después de ver los números)
| Variante | Señal `x` | Calentamiento | Cuándo |
|---|---|---|---|
| **H1-goles** (control) | ninguna (`w_x` = 0) | desde 2005/06 | ahora |
| **H1-tiros** (principal ahora) | `x = c₁·tiros_al_arco + c₂·tiros_fuera`, con `c₁`, `c₂` de una regresión de Poisson goles ~ tiros en 2005/06–2018/19 | desde 2005/06 | ahora |
| **H1-xG** | xG por partido de Understat | desde 2014/15 | cuando vuelva Understat |
| **H1-xG-estado** | xG de Understat corregido por estado del partido (tiros ponderados según marcador y minuto) | desde 2014/15 | cuando vuelva Understat |

H1-goles sirve para separar dos efectos: cuánto aporta el motor dinámico por sí solo y cuánto aporta
la señal de tiros.

## Qué espero
H1-tiros con log-loss ≈ 0,989 en validación (Dixon-Coles: 0,9918; CatBoost + pi: 0,9906), es decir,
Δ ≈ −0,002 contra Dixon-Coles. H1-goles cerca de Dixon-Coles (|Δ| < 0,001).

## Datos y período
Top 5 ligas. Ajuste de hiperparámetros: 2014/15–2018/19. **Validación: 2019/20–2023/24**, la misma
muestra que la tabla de A2 (n = 8.954 partidos con cierre). Nunca la prueba final (2024/25, 2025/26).

## Métrica principal y comparación
- Principal: Δ log-loss por partido (H1 − Dixon-Coles) sobre los mismos partidos, con IC 95 % por
  bootstrap de jornadas (`block_bootstrap`, 2.000 réplicas).
- Secundarias: Δ RPS contra Dixon-Coles; Δ log-loss contra CatBoost + pi; skill contra el cierre;
  ECE; desglose por liga y temporada.
- Comparaciones múltiples: la familia de prueba es {H1-tiros, H1-xG, H1-xG-estado} contra
  Dixon-Coles, con corrección de Holm (m = 3). Mientras no existan las variantes xG reporto el p sin
  ajustar y el p de Holm suponiendo m = 3 (conservador). H1-goles es diagnóstico y no entra en la
  familia.

## Criterio de éxito
H1 cumple (criterio de "hecho" de A4) si alguna variante de la familia tiene Δ log-loss < 0 contra
Dixon-Coles **con p de Holm < 0,05** (bootstrap unilateral) **y** Δ RPS ≤ 0.

## Decisión según el resultado
- **Si H1-tiros cumple:** el estado filtrado (ataque, defensa y sus desviaciones) pasa a ser feature
  del combinador (A6). Las variantes xG se corren igual cuando haya datos, para medir cuánto agrega
  el xG sobre los tiros.
- **Si no cumple pero H1-goles ≈ Dixon-Coles:** la señal de tiros no aporta; A4 queda abierta hasta
  tener las variantes xG.
- **Si ninguna variante cumple:** es un resultado negativo y se publica. El estado igual se evalúa
  como feature en A6, sin ventaja demostrada.
- Cualquier cambio de diseño después de ver números (otra señal, otro filtro, otra ventana de
  ajuste) es un experimento nuevo con su propia ficha.

---

## Resultado
(2026-12-10. Informes: `reports/h1_validacion.md` (`make h1-eval`, análisis pre-registrado) y
`reports/h1_exploratorio.md` (`make h1-explore`, análisis posteriores). Auditado por
`auditor-leakage`, que reprodujo predicciones, hiperparámetros y la tabla principal, y revisado por
`revisor-estadistico`.)

Hiperparámetros ajustados en 2014/15–2018/19 (`data/features/h1_params_*.json`). El optimizador
fue Nelder-Mead con `maxiter` = 300 y los valores iniciales de `fit()`: no estaban declarados en la
ficha y solo los respalda el commit del código.

| Variante | q (día) | q_liga | w_x | φ | v_temp | a₀ | d₀ | log-loss de ajuste |
|---|---|---|---|---|---|---|---|---|
| H1-goles | ≈ 3e-12 | ≈ 0 | — | 1,000 | 0,0118 | −0,198 | −0,202 | 0,97380 |
| H1-tiros | ≈ 3e-13 | 3,0e-6 | 0,442 | 1,000 | 0,0163 | −0,395 | −0,070 | 0,97276 |

Coeficientes de la señal de tiros (2005/06–2018/19): c₁ = 0,275 por tiro al arco y c₂ = 0,0037 por
tiro fuera.

**Análisis pre-registrado.** Validación 2019/20–2023/24, n = 8.954, 299 bloques (fecha de
decisión). Δ = H1 − referencia; IC 95 % y p unilateral por bootstrap de bloques (2.000 réplicas,
p = (k + 1)/(B + 1); 0 de 2.000 réplicas dieron Δ ≥ 0, así que p está en su mínimo alcanzable):

| Variante | contra | Δ log-loss [IC 95 %] | p | p Holm (m = 3) | Δ RPS [IC 95 %] |
|---|---|---|---|---|---|
| **H1-tiros** | Dixon-Coles | **−0,00363 [−0,00553; −0,00181]** | ≤ 0,0005 | **≤ 0,0015** | −0,00112 [−0,00168; −0,00056] |
| H1-tiros | CatBoost + pi (secundaria, sin ajustar) | −0,00249 [−0,00504; +0,00012] | 0,032 | — | −0,00056 [−0,00126; +0,00022] |
| H1-goles | Dixon-Coles (diagnóstico) | −0,00033 [−0,00281; +0,00203] | 0,38 | — | −0,00005 [−0,00081; +0,00069] |

Contra CatBoost + pi el IC incluye el cero: **no concluyente**. Log-loss: H1-tiros 0,9882 ·
CatBoost + pi 0,9906 · Dixon-Coles 0,9918 · mercado pre 0,9733 · cierre 0,9706. Skill de H1-tiros
contra el cierre: −0,0180 [−0,0213; −0,0146]; cierra cerca del 17 % de la brecha entre Dixon-Coles y
el cierre. ECE 0,0122. Lo esperado era Δ ≈ −0,002; salió −0,0036.

**Análisis posteriores (exploratorios, sin corrección por multiplicidad, `make h1-explore`).**
1. **Dependencia entre jornadas.** Con bloques liga × temporada (25): IC [−0,00534; −0,00208]. Con
   los 5 Δ por temporada: t = −2,84, p unilateral = 0,023 (Holm × 3 ≈ 0,07). El veredicto depende
   del supuesto de independencia entre jornadas: con q ≈ 0, la discrepancia sobre un equipo dura
   toda la temporada. Es una cota tosca, con 4 grados de libertad, pero hay que tenerla presente.
2. **No hay dinámica dentro de la temporada.** El ajuste llevó q ≈ 0 y φ ≈ 1. Dentro de la temporada,
   el H1 ajustado es **más estático que Dixon-Coles** (ξ = 0,0018/día). Es un acumulado bayesiano de
   goles y tiros cuya varianza se reabre entre temporadas, con un prior común para los ascendidos;
   **no** hay encogimiento entre temporadas (φ = 1). Como Nelder-Mead paró por `maxiter` con
   parámetros escapados en direcciones planas, la dinámica queda **ni respaldada ni refutada**. Con
   los valores iniciales sin ajustar, Δ = −0,0008 (p = 0,25): el resultado depende del ajuste.
3. **Recién ascendidos** (equipo que no jugó en esa liga la temporada anterior). En el 26 % de los
   partidos que tienen uno está el 93 % de la ganancia: Δ = −0,0129 [−0,0177; −0,0079], n = 2.357.
   Sin ascendido, Δ = −0,0003 [−0,0020; +0,0014], n = 6.597, indistinguible de cero. **No** es el
   pseudo-equipo del baseline: con 0–5 partidos previos del ascendido Δ = −0,0035 [−0,021; +0,014],
   y con 6 o más Δ = −0,0147 [−0,0197; −0,0097]. Hipótesis sin comprobar: Dixon-Coles estima al
   ascendido sin encogimiento, con pocos partidos en su ventana de 3 años, mientras que H1 parte de un
   prior común y acumula.
4. **Aporte de los tiros con hiperparámetros iguales.** Con la dinámica de tiros, tiros − sin tiros
   = −0,0019 [−0,0029; −0,0008]; con la dinámica de goles, −0,0014 [−0,0025; −0,0003]. Fuera de los
   ascendidos: −0,0017 [−0,0029; −0,0004] y −0,0010 [−0,0024; +0,0003]. El aporte parece real y
   explica cerca de la mitad de la ganancia; el resto viene de los estados de liga y los
   hiperparámetros. H1-goles no lo aísla porque tiene hiperparámetros propios: sus estados de liga
   quedaron congelados y no adaptan la ventaja de local en 2020/21.
5. **Sensibilidad a `P0_NEW`** (varianza inicial de un equipo nuevo, constante no declarada que
   gobierna a los ascendidos; medida por el auditor): con 0,05, Δ = −0,0041; con 0,2, Δ = −0,0027.
   El efecto debe citarse como un rango de −0,003 a −0,004.

**Diferencias de implementación con la ficha:**
- optimizador y valores iniciales no declarados;
- centrado de a y d al cambiar de temporada;
- constantes `P0_NEW` = 0,10 y `LEAGUE_V0` = 0,01 (sin efecto);
- el desplazamiento de la señal parte en 0;
- regresión de tiros con enlace identidad;
- solo se guarda la diagonal de la covarianza de liga;
- la comparación usa `paired` (mismo algoritmo y semilla que `block_bootstrap`);
- el baseline Dixon-Coles **no** tiene hiperparámetros ajustados, mientras que H1 ajusta 7 sobre la
  misma métrica.

El motivo de diseño de los estados de liga (temporadas sin público) usa conocimiento general del
período de validación, no sus datos.

**Pre-registro.** El commit prueba el orden: ficha 15:53:55, modelo 15:56:59, informes 17:05:57. No
prueba que el código se escribiera después, y la ficha no estaba subida al remoto. Fe de erratas: la
ficha dice "8.954 partidos con cierre"; el único partido excluido lo es por no tener cuota pre.

**Correcciones tras la auditoría** (commit `bf65f8a`):
- p bootstrap nunca 0;
- guarda en `prepare`;
- lista de equipos externa para el vivo;
- tests de ventanas.

**Incumplimiento abierto de la regla 1:** los tiros no tienen `disponible_desde`. Football-Data
actualiza unas dos veces por semana; retrasando los tiros hasta 7 días, Δ = −0,00354, así que no
afecta al backtest. Hay que declararlo antes de A6/A7.

## Decisión
- **Se cumple el criterio pre-registrado** con H1-tiros (Holm ≤ 0,0015; Δ RPS < 0). El "hecho cuando"
  de A4 queda cumplido con la variante de tiros. **La ingesta de Understat y las variantes xG siguen
  pendientes**: corrijo A.10 en el plan. De la hipótesis, la dinámica no queda respaldada y el aporte
  de los tiros solo tiene apoyo exploratorio.
- **Frase pública** (solo validación, no prueba final): "En validación (2019/20–2023/24, cinco
  ligas), un modelo bayesiano que acumula goles y tiros al arco, sin dinámica dentro de la temporada
  y con un prior común para los ascendidos, le gana a mi Dixon-Coles de referencia
  (Δ log-loss = −0,0036 [−0,0055; −0,0018]). Casi toda la ventaja está en los partidos con un recién
  ascendido; en el resto no se distingue. Contra CatBoost + pi no es concluyente y queda 1,8 % por
  debajo del cierre."
- El estado filtrado de H1-tiros (a, d y sus desviaciones) pasa como feature **candidata** al
  combinador de A6.
- **Variantes xG:** se corren literalmente como están declaradas (mismo optimizador, `maxiter`,
  valores iniciales y constantes); si algo cambia, quedan fuera de la familia. No pueden cambiar el
  veredicto, porque el p de Holm de H1-tiros es como mucho 3 × p ≤ 0,0015 salga lo que salga. Para
  medir cuánto agrega el xG sobre los tiros declaro ahora un control: **H1-tiros con calentamiento
  desde 2014/15**, mismo ajuste.
- **Experimentos nuevos, cada uno con su ficha:**
  - *Baseline justo:* Dixon-Coles con ξ ajustado en 2014/15–2018/19 con el mismo criterio y con
    encogimiento de ascendidos. Si H1 no le gana, la frase pública cambia a "H1 empata con un
    Dixon-Coles bien ajustado" y la ventaja se atribuye al tratamiento de los ascendidos, no a H1.
  - *Dinámica:* perfilar q en 2014/15–2018/19 (log-loss de ajuste en una grilla de q, con el resto
    reajustado), sin gastar validación.

## Revisión estadística
`revisor-estadistico` (2026-12-10): **acepta con reservas**. El criterio se cumple tal como estaba
escrito. Las reservas eran:
- la frase pública decía "con encogimiento entre temporadas", que es falso;
- "A4 hecha" decía más que el entregable;
- faltaba robustez a la dependencia entre jornadas;
- el baseline no estaba ajustado;
- los análisis post hoc no tenían ni comando ni rótulo.

Todas quedan atendidas arriba: frase corregida, plan corregido, `make h1-explore` con robustez y
análisis exploratorios rotulados, y la ficha del baseline justo pendiente.

## Nota posterior (2026-12-10, ficha 004)
La frase pública de arriba **queda reemplazada** por la de la ficha 004. Frente a DC-justo (ajustado
y con encogimiento), H1-tiros sigue ganando (Δ = −0,0025, p = 0,002). Pero un Dixon-Coles con
ventana de 8 años y λ propio para ascendidos, elegido solo con datos de ajuste, no se distingue de
H1 en validación (Δ = −0,0002 [−0,0017; +0,0013]; post hoc, exploratorio). El aporte de los tiros
dentro de H1 (−0,0014 a −0,0019) también es exploratorio.
