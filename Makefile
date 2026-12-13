PY := uv run python
.DEFAULT_GOAL := help

help: ## Lista los comandos
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

setup: ## Instala dependencias
	uv sync

data: ## Descarga Football-Data (caché) y arma la tabla maestra
	$(PY) -m futbol.ingest.football_data
	$(PY) -m futbol.ingest.master

tm: ## Ingesta Transfermarkt (A5): partidos, apariciones, alineaciones, valoraciones
	$(PY) -m futbol.ingest.transfermarkt

clubelo: ## Descarga ClubElo (nombres + historia por club)
	$(PY) -m futbol.ingest.clubelo

data-report: ## Reporte de calidad y cobertura -> reports/calidad_datos.md
	$(PY) -m futbol.evaluation.data_report

features: ## Mercado sin margen + ratings con disponible_desde
	$(PY) -m futbol.features.market
	$(PY) -m futbol.features.build

baselines: ## Predicciones walk-forward de los baselines (validación)
	$(PY) -m futbol.models.run_baselines

h1: ## H1 modelo de estados: ajuste 2014/15-2018/19 y predicciones (ficha 003)
	$(PY) -m futbol.models.h1

h1-eval: ## Ficha 003: H1 vs Dixon-Coles con IC y Holm -> reports/h1_validacion.md
	$(PY) -m futbol.evaluation.h1_compare
	$(PY) -m futbol.evaluation.run --models freq elo_logit dixon_coles catboost_pi h1_goles h1_tiros

h1-explore: ## Ficha 003: análisis exploratorios -> reports/h1_exploratorio.md
	$(PY) -m futbol.evaluation.h1_explore

dc-justo: ## Ficha 004: Dixon-Coles ajustado con encogimiento (grilla 2014/15-2018/19)
	$(PY) -m futbol.models.dc_fair

dc-justo-eval: ## Ficha 004: H1-tiros vs DC-justo -> reports/dc_justo_validacion.md
	$(PY) -m futbol.evaluation.dc_fair_compare

dc005-grid: ## Ficha 005: grilla solo en 2014/15-2018/19 -> reports/dc005_params.json
	$(PY) -m futbol.models.dc005 grid

dc005-predict: ## Ficha 005: predicciones con los parametros congelados (lee solo el JSON)
	$(PY) -m futbol.models.dc005 predict

dc005-eval: ## Ficha 005: informe descriptivo -> reports/dc005_validacion.md
	$(PY) -m futbol.evaluation.dc005_compare

dc006-grid: ## Ficha 006: w_x solo en 2014/15-2018/19 -> reports/dc006_params.json
	$(PY) -m futbol.models.dc006 grid

dc006-predict: ## Ficha 006: predicciones con los parametros congelados (lee solo el JSON)
	$(PY) -m futbol.models.dc006 predict

dc006-eval: ## Ficha 006: criterio y frase -> reports/dc006_validacion.md
	$(PY) -m futbol.evaluation.dc006_compare

h2-features: ## Ficha 007: variables del once probable (sin resultados) -> h2_features.parquet
	$(PY) -m futbol.features.h2

h2-power: ## Ficha 007: potencia solo con <= 2018/19 -> reports/h2_potencia.json
	$(PY) -m futbol.evaluation.h2_compare power

h2-eval: ## Ficha 007: P-log vs C-log en validación -> reports/h2_validacion.md
	$(PY) -m futbol.evaluation.h2_compare eval

stack: ## Ficha 008: apilador walk-forward, selección del modelo puro (sin --h2 salvo 007 cumple)
	$(PY) -m futbol.models.stack validate $(if $(H2),--h2,)

stack-freeze: ## Ficha 008: congela reports/modelo_puro.json
	$(PY) -m futbol.models.stack freeze

mercado: ## Ficha 009: mezcla M0/M1 y regla H5 en validación (descriptivo)
	$(PY) -m futbol.models.market_layer validate

prueba-final-ensayo: ## Fichas 008/009: ensayo general con 2022/23-2023/24 (vía cerrada)
	$(PY) -m futbol.evaluation.prueba_final ensayo

prueba-final-predecir: ## Fase A: predicciones 2024/25-2025/26 sin métricas
	$(PY) -m futbol.evaluation.prueba_final predecir

prueba-final-evaluar: ## Fase B (UNA vez): registra la mirada, la sube y evalúa
	$(PY) -m futbol.evaluation.prueba_final evaluar --confirmo "abro la prueba final una sola vez"

live-history: ## Vivo: exporta la historia propia para el repo privado (manual)
	$(PY) -m futbol.live.history export

live-predict: ## Vivo: predice y sella la próxima ventana
	$(PY) -m futbol.live.predict

live-settle: ## Vivo: liquida predicciones selladas
	$(PY) -m futbol.live.settle

web-data: ## Exporta los JSON de la web -> web/public/data/
	$(PY) -m futbol.export.web_data

eval: ## Tabla comparativa reproducible (validación 2019/20-2023/24)
	$(PY) -m futbol.evaluation.run

market-study: ## Estudio de eficiencia de mercado (fase A3)
	$(PY) -m futbol.evaluation.market_study

odds-snapshot: ## Guarda cuotas actuales de The Odds API (requiere ODDS_API_KEY)
	$(PY) -m futbol.live.odds_snapshot

test: ## Tests (incluye test_no_leakage)
	uv run pytest -q

lint: ## Ruff
	uv run ruff check src tests

.PHONY: help setup data tm clubelo data-report features baselines h1 h1-eval h1-explore dc-justo dc-justo-eval dc005-grid dc005-predict dc005-eval dc006-grid dc006-predict dc006-eval h2-features h2-power h2-eval stack stack-freeze mercado prueba-final-ensayo prueba-final-predecir prueba-final-evaluar live-history live-predict live-settle web-data eval market-study odds-snapshot test lint
