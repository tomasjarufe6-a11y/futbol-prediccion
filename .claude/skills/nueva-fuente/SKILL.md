---
name: nueva-fuente
description: Pasos para agregar una fuente de datos nueva (módulo de ingesta, caché, test de esquema, fila en docs/fuentes.md).
argument-hint: [nombre]
---
Para agregar $ARGUMENTS:
1. Lee los términos de uso de la fuente y anótalos.
2. Crea `src/futbol/ingest/<fuente>.py`; descarga con `futbol.ingest.http.fetch` (caché,
   pausa ≥ 2 s, `.meta.json` con `descargado_el`). Crudo en `data/raw/<fuente>/`, nunca editado.
3. Normaliza a `data/interim/` con nombres de equipo mapeados en `data/reference/team_map.csv`.
4. Test de esquema en `tests/` (columnas esperadas, tipos, rangos).
5. Fila en `docs/fuentes.md`: URL, cobertura, histórico, retraso de publicación, términos.
6. Target nuevo en el `Makefile` y nota en la bitácora.
