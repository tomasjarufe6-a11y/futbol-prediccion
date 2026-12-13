# Sitio web (Astro + TypeScript + Tailwind + ECharts)

Sitio estático de la predicción de fútbol. Se publica en GitHub Pages con
`.github/workflows/pages.yml`.

## En local

```bash
cd web
npm ci
npm run dev             # http://localhost:4321/futbol-prediccion/ con los JSON de public/data/
npm run dev:fixtures    # lo mismo con datos INVENTADOS de src/fixtures/ (aviso visible en cada página)
npm run build           # astro check (tipos) + build a dist/
npm run preview         # sirve dist/
```

Requiere Node 22.23 o superior (el workflow usa Node 24).

## De dónde salen los datos

Todo número viene de `public/data/*.json`, que escribe `python -m futbol.export.web_data`
(workflows `predict` y `settle`). El contrato está en `public/data/SCHEMA.md`.

- `upcoming.json` → Próxima jornada y portada
- `record.json` → Registro sellado, log-loss acumulado, calibración, desglose por liga, CLV
- `metrics.json` → Modelo vs. mercado (vivo y validación), Laboratorio de mercado, Saldo de papel (bloque `paper` cuando exista)
- `experiments.json` → Versiones y experimentos
- `teams/index.json` + `teams/{id}.json` → Explorador de equipos (`/equipos` y una página estática por equipo, `/equipos/{id}`)
- `matches/{temporada}_{liga}.json` → Ficha de partido (`/partido?s=&l=&id=`; se carga en el navegador, una liga y temporada a la vez; del índice solo se lee en build la lista de archivos)
- `replay/index.json` + `replay/{temporada}.json` → Máquina del tiempo (`/maquina-del-tiempo?t=&l=&d=`; carga en el navegador)
- `paper.json` → Saldo de papel

Los JSON se leen **al construir** (`src/lib/data.ts`): el sitio se reconstruye cada vez que cambian.
Si un archivo falta, está vacío o no es JSON válido, la página muestra un estado vacío que explica
por qué y nunca falla el build. La web solo deriva lo que es aritmética directa de esos archivos
(promedios acumulados, bins de calibración con IC de Wilson); no estima nada nuevo.

Variables de entorno:

| Variable | Para qué |
|---|---|
| `BASE_PATH` | Ruta base (por defecto `/futbol-prediccion/`; `/` para un dominio propio) |
| `SITE_URL` | URL del sitio (por defecto `https://tomasjarufe6-a11y.github.io`) |
| `DATA_DIR` | Carpeta de datos alternativa (por ejemplo, una vacía para revisar los estados vacíos) |
| `USE_FIXTURES=1` | Usa `src/fixtures/` (solo desarrollo; nunca en producción) |

## Estructura

- `src/pages/`: una página por sección del plan (sección 2), más `maquina-del-tiempo` y `glosario`.
- `src/lib/site.ts`: navegación agrupada por pregunta; `src/lib/glossary.ts`: definiciones que usan el glosario y los "?" (`components/Term.astro`).
- `src/scripts/partido.ts`, `src/scripts/maquina.ts`: las dos páginas que leen JSON en el cliente.
- `src/components/`: tarjeta de partido, sello, tablas, gráficos, estados vacíos.
- `src/lib/`: lectura de datos, formato es-CL (coma decimal, IC entre corchetes), tablas.
- `src/scripts/charts.ts`: gráficos ECharts (se cargan al entrar en pantalla y se repintan al cambiar el tema).
