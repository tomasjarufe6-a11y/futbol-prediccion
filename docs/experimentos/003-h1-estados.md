# 003 — H1: fuerza de equipo como proceso latente alimentado por tiros

- Escrita: 2026-12-10 15:55 (hora de Chile), antes de escribir el código del modelo. El commit de
  esta ficha es la prueba.
- Fase: A4
- Estado: abierta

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
(Completar después, sin tocar lo de arriba.)

## Decisión

## Revisión estadística
