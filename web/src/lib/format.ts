// Formato es-CL: coma decimal, signo menos tipográfico, IC entre corchetes.
const MINUS = '−';
const NNBSP = ' ';

export function fmt(x: number | null | undefined, digits = 4): string {
  if (x == null || !Number.isFinite(x)) return '—';
  const s = new Intl.NumberFormat('es-CL', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
    useGrouping: true,
  }).format(Math.abs(x));
  return (x < 0 && Number(s.replace(/\./g, '').replace(',', '.')) !== 0 ? MINUS : '') + s;
}

/** Frases copiadas de informes: "−" tipográfico ante números y nombres de modelo legibles
 *  ("s_log" → "S-log", "s_log_r3" → "S-log-r3"). */
export function typo(s: string | null | undefined): string {
  if (!s) return '';
  return s
    .replace(/\bs_log(?:_(r\d+))?\b/g, (_m, r: string | undefined) => (r ? `S-log-${r}` : 'S-log'))
    .replace(/(^|[\s(\[=;:,])-(?=\d)/g, `$1${MINUS}`);
}

/** Con signo explícito (+/−), para diferencias. */
export function fmtSigned(x: number | null | undefined, digits = 4): string {
  if (x == null || !Number.isFinite(x)) return '—';
  const s = fmt(x, digits);
  return x > 0 && !/^0(,0+)?$/.test(s) ? `+${s}` : s;
}

export function fmtInt(x: number | null | undefined): string {
  if (x == null || !Number.isFinite(x)) return '—';
  return new Intl.NumberFormat('es-CL', { maximumFractionDigits: 0 }).format(x);
}

/** Probabilidad como porcentaje: 0.482 → "48 %". */
export function pct(p: number | null | undefined, digits = 0): string {
  if (p == null || !Number.isFinite(p)) return '—';
  return `${fmt(p * 100, digits)}${NNBSP}%`;
}

/** Diferencia en puntos porcentuales: 0.031 → "+3,1 pp". */
export function pp(x: number | null | undefined, digits = 1): string {
  if (x == null || !Number.isFinite(x)) return '—';
  return `${fmtSigned(x * 100, digits)}${NNBSP}pp`;
}

/** Intervalo de confianza: [−0,0017; +0,0014]. */
export function ci(lo: number | null | undefined, hi: number | null | undefined, digits = 4, signed = true): string {
  if (lo == null || hi == null) return '';
  const f = signed ? fmtSigned : fmt;
  return `[${f(lo, digits)}; ${f(hi, digits)}]`;
}

const TZ = 'America/Santiago';

function toDate(iso: string | null | undefined): Date | null {
  if (!iso) return null;
  const d = new Date(iso.length === 10 ? `${iso}T12:00:00Z` : iso);
  return Number.isNaN(d.getTime()) ? null : d;
}

/** "sáb 13 dic · 12:30" en hora de Chile. */
export function kickoff(iso: string | null | undefined): string {
  const d = toDate(iso);
  if (!d) return '—';
  const day = new Intl.DateTimeFormat('es-CL', { weekday: 'short', day: 'numeric', month: 'short', timeZone: TZ }).format(d);
  const time = new Intl.DateTimeFormat('es-CL', { hour: '2-digit', minute: '2-digit', hour12: false, timeZone: TZ }).format(d);
  return `${day.replace(/\./g, '')} · ${time}`;
}

/** "13 de diciembre de 2026". */
export function longDate(iso: string | null | undefined): string {
  const d = toDate(iso);
  if (!d) return '—';
  return new Intl.DateTimeFormat('es-CL', { day: 'numeric', month: 'long', year: 'numeric', timeZone: TZ }).format(d);
}

/** "13-12-2026". */
const MONTHS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sept', 'oct', 'nov', 'dic'];

/** Mes AAAA-MM → "dic 2024". */
export function monthLabel(ym: string | null | undefined): string {
  const m = /^(\d{4})-(\d{2})$/.exec(ym ?? '');
  if (!m) return '—';
  return `${MONTHS[Number(m[2]) - 1] ?? m[2]} ${m[1]}`;
}

export function shortDate(iso: string | null | undefined): string {
  const d = toDate(iso);
  if (!d) return '—';
  return new Intl.DateTimeFormat('es-CL', { day: '2-digit', month: '2-digit', year: 'numeric', timeZone: TZ }).format(d);
}

/** "13 dic 2026, 09:00 (hora de Chile)". */
export function stamp(iso: string | null | undefined): string {
  const d = toDate(iso);
  if (!d) return '—';
  const s = new Intl.DateTimeFormat('es-CL', {
    day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false, timeZone: TZ,
  }).format(d);
  return s.replace(/\./g, '');
}

export const LEAGUES: Record<string, string> = {
  E0: 'Premier League',
  SP1: 'LaLiga',
  D1: 'Bundesliga',
  I1: 'Serie A',
  F1: 'Ligue 1',
  E1: 'Championship',
  SP2: 'LaLiga 2',
  D2: '2. Bundesliga',
  I2: 'Serie B',
  F2: 'Ligue 2',
};

export function leagueName(code: string): string {
  return LEAGUES[code] ?? code;
}

export const OUTCOME_LABEL = { h: 'Local', d: 'Empate', a: 'Visita' } as const;

export function shortCommit(c: string | null | undefined): string {
  if (!c) return '';
  const m = c.match(/[0-9a-f]{7,40}/i);
  return (m ? m[0] : c).slice(0, 7);
}

/** Etiqueta legible para una clave de JSON: "logloss_model" → "Log-loss modelo". */
export function humanKey(k: string): string {
  const map: Record<string, string> = {
    model: 'Modelo', modelo: 'Modelo', logloss: 'Log-loss', rps: 'RPS', brier: 'Brier', n: 'n',
    skill: 'Skill vs. cierre', ci_low: 'IC inf.', ci_high: 'IC sup.', ci: 'IC 95 %',
    logloss_model: 'Log-loss modelo', logloss_market: 'Log-loss mercado',
    rps_model: 'RPS modelo', rps_market: 'RPS mercado', book: 'Casa', casa: 'Casa',
    slope: 'Pendiente', season: 'Temporada', league: 'Liga', method: 'Método', delta: 'Δ',
    delta_logloss: 'Δ log-loss', p_value: 'p', p: 'p', ece: 'ECE',
  };
  if (map[k]) return map[k];
  const s = k.replace(/_/g, ' ');
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/** "pinnacle" → "Pinnacle", "avg_7" → "promedio de 7 casas". */
export function marketSource(s: string | null | undefined): string {
  if (!s) return 'fuente no indicada';
  const k = s.toLowerCase();
  if (k === 'pinnacle' || k === 'ps') return 'Pinnacle';
  if (k.startsWith('betfair')) return 'Betfair Exchange';
  const m = k.match(/^avg_?(\d+)$/);
  if (m) return `promedio de ${m[1]} casas`;
  if (k === 'avg') return 'promedio de mercado';
  return s;
}
