// @ts-check
import { defineConfig } from 'astro/config';
import tailwindcss from '@tailwindcss/vite';

// GitHub Pages sirve el sitio en /futbol-prediccion/. Para un dominio propio
// (p. ej. tomasjarufe.site) basta con SITE_URL=https://tomasjarufe.site y BASE_PATH=/
const site = process.env.SITE_URL ?? 'https://tomasjarufe6-a11y.github.io';
const rawBase = process.env.BASE_PATH ?? '/futbol-prediccion/';
const base = rawBase.endsWith('/') ? rawBase : `${rawBase}/`;

export default defineConfig({
  site,
  base,
  trailingSlash: 'ignore',
  build: { format: 'directory' },
  vite: {
    plugins: [tailwindcss()],
    // ECharts va en un chunk aparte que solo se descarga en páginas con gráficos (~180 kB gzip).
    build: { chunkSizeWarningLimit: 700 },
  },
});
