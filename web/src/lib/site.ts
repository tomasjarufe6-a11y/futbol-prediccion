export const REPO = 'https://github.com/tomasjarufe6-a11y/futbol-prediccion';

/** Une la base configurada (BASE_PATH) con una ruta interna. */
export function href(path = ''): string {
  const base = import.meta.env.BASE_URL.replace(/\/+$/, '');
  const clean = path.replace(/^\/+/, '');
  return clean ? `${base}/${clean}` : `${base}/`;
}

export interface NavItem {
  slug: string;
  label: string;
  short: string;
  blurb: string;
  ready: boolean;
}

/** Las ocho páginas de fútbol, en el orden del plan (sección 2). */
export const FOOTBALL: NavItem[] = [
  { slug: 'jornada', label: 'Próxima jornada', short: 'Jornada', ready: true,
    blurb: 'Mis probabilidades para cada partido, las del mercado, la diferencia y la cuota justa.' },
  { slug: 'registro', label: 'Registro sellado', short: 'Registro', ready: true,
    blurb: 'Cada predicción con el commit que la fijó, el resultado y el cierre.' },
  { slug: 'modelo-vs-mercado', label: 'Modelo vs. mercado', short: 'Vs. mercado', ready: true,
    blurb: 'Log-loss y RPS acumulados, calibración y desglose por liga.' },
  { slug: 'saldo', label: 'Saldo de papel', short: 'Saldo', ready: true,
    blurb: 'Curva de capital simulada contra la banda del azar, y CLV.' },
  { slug: 'equipos', label: 'Explorador de equipos', short: 'Equipos', ready: false,
    blurb: 'Ataque y defensa de cada equipo en el tiempo, con su incertidumbre.' },
  { slug: 'partido', label: 'Ficha de partido', short: 'Partido', ready: false,
    blurb: 'Por qué el modelo dice lo que dice en un partido concreto.' },
  { slug: 'laboratorio', label: 'Laboratorio de mercado', short: 'Laboratorio', ready: true,
    blurb: 'Sesgo favorito-longshot por casa, pre-cierre contra cierre, hándicap asiático.' },
  { slug: 'versiones', label: 'Versiones y experimentos', short: 'Versiones', ready: true,
    blurb: 'Qué cambió en cada versión y qué experimentos no funcionaron.' },
];
