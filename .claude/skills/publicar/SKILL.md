---
name: publicar
description: Borrador de post de LinkedIn a partir de un informe auditado.
argument-hint: [tema]
disable-model-invocation: true
---
Escribe un borrador de post sobre $ARGUMENTS en `docs/posts/`:
- Solo números que pasaron por `auditor-leakage` (cita el informe y el commit).
- Incluye lo que no funcionó.
- Primera persona, español, sin exagerar; con IC cuando haya una comparación.
- Enlace al repo y a la web. Máximo ~250 palabras más una figura.
