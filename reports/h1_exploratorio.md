# Ficha 003 — análisis exploratorios (posteriores al resultado)

No pre-registrados y sin corrección por multiplicidad. Δ = H1-tiros − Dixon-Coles.

## 1. Robustez a la dependencia entre jornadas

| bloques                          |   n_bloques |    delta | ic                   |   p_unilateral |
|:---------------------------------|------------:|---------:|:---------------------|---------------:|
| jornada (pre-registrado)         |         299 | -0.00363 | [-0.00553, -0.00181] |        0.00050 |
| liga × temporada                 |          25 | -0.00363 | [-0.00534, -0.00208] |        0.00050 |
| temporada (t de Student, gl = 4) |           5 | -0.00364 | t = -2.84            |        0.02340 |

## 2. Recién ascendidos

Recién ascendido = equipo que no jugó en esa liga la temporada anterior. El baseline Dixon-Coles agrupa a los equipos con menos de 6 partidos en la ventana en un pseudo-equipo.

| grupo                              |    n |    delta | ic                   |   aporte_a_la_ganancia |
|:-----------------------------------|-----:|---------:|:---------------------|-----------------------:|
| sin ascendido                      | 6597 | -0.00033 | [-0.00202, +0.00139] |                0.06795 |
| con ascendido                      | 2357 | -0.01286 | [-0.01766, -0.00791] |                0.93205 |
| ascendido con 0–5 partidos previos |  388 | -0.00351 | [-0.02133, +0.01383] |                0.04183 |
| ascendido con 6+ partidos previos  | 1969 | -0.01470 | [-0.01966, -0.00971] |                0.89022 |

## 3. Aporte de los tiros con hiperparámetros iguales

| comparación                              | partidos      |    delta | ic                   |   p_unilateral |
|:-----------------------------------------|:--------------|---------:|:---------------------|---------------:|
| dinámica de tiros: con tiros − sin tiros | todos         | -0.00188 | [-0.00290, -0.00084] |        0.00050 |
| dinámica de tiros: con tiros − sin tiros | sin ascendido | -0.00165 | [-0.00292, -0.00040] |        0.00500 |
| dinámica de goles: con tiros − sin tiros | todos         | -0.00137 | [-0.00246, -0.00026] |        0.00900 |
| dinámica de goles: con tiros − sin tiros | sin ascendido | -0.00103 | [-0.00240, +0.00029] |        0.06147 |
