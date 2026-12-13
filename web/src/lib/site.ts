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
  /** Grupo del menú: qué pregunta responde la página. */
  group: 'hoy' | 'funciona' | 'explorar' | 'proyecto';
  /** Aparece en la barra de escritorio (el resto va en "Más"). */
  primary: boolean;
}

export const GROUPS: Record<NavItem['group'], string> = {
  hoy: 'Qué dice el modelo',
  funciona: '¿Funciona?',
  explorar: 'Explorar',
  proyecto: 'El proyecto',
};

/** Las páginas de fútbol, agrupadas por la pregunta que responden. */
export const FOOTBALL: NavItem[] = [
  { slug: 'jornada', label: 'Próxima jornada', short: 'Jornada', group: 'hoy', primary: true,
    blurb: 'Mis probabilidades para los próximos partidos, las del mercado y la cuota justa.' },
  { slug: 'registro', label: 'Registro sellado', short: 'Registro', group: 'hoy', primary: true,
    blurb: 'Cada predicción en vivo con el commit que la fijó, el resultado y el cierre.' },
  { slug: 'modelo-vs-mercado', label: 'Modelo vs. mercado', short: 'Vs. mercado', group: 'funciona', primary: true,
    blurb: 'Cuánto se equivoca el modelo comparado con el mercado, con intervalos.' },
  { slug: 'maquina-del-tiempo', label: 'Máquina del tiempo', short: 'Máquina del tiempo', group: 'funciona', primary: true,
    blurb: 'Elige una fecha de 2019 a 2026 y mira qué dijo el modelo, qué dijo el cierre y qué pasó.' },
  { slug: 'saldo', label: 'Saldo de papel', short: 'Saldo', group: 'funciona', primary: false,
    blurb: 'Qué habría pasado apostando con dinero de papel, contra la banda del azar.' },
  { slug: 'equipos', label: 'Explorador de equipos', short: 'Equipos', group: 'explorar', primary: true,
    blurb: 'La fuerza de cada equipo en el tiempo, con su incertidumbre, y el ranking actual.' },
  { slug: 'partido', label: 'Ficha de partido', short: 'Partidos', group: 'explorar', primary: true,
    blurb: 'Un partido por dentro: probabilidades, marcadores probables y por qué.' },
  { slug: 'laboratorio', label: 'Laboratorio de mercado', short: 'Laboratorio', group: 'explorar', primary: false,
    blurb: 'Dónde se equivoca el mercado 1X2: sesgo favorito-longshot y pre-cierre contra cierre.' },
  { slug: 'versiones', label: 'Versiones y experimentos', short: 'Versiones', group: 'proyecto', primary: false,
    blurb: 'Qué cambió en cada versión y qué experimentos no funcionaron.' },
  { slug: 'glosario', label: 'Glosario', short: 'Glosario', group: 'proyecto', primary: false,
    blurb: 'Log-loss, RPS, CLV, IC, cierre y walk-forward en una frase cada uno.' },
];
