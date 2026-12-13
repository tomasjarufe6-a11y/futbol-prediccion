// Lectura flexible de los bloques de validación: `validation` es una copia de las tablas de los
// informes auditados (claves en español, intervalos como texto). Aquí solo se formatea.
import { num, str } from './data';
import { fmt, fmtInt, fmtSigned, leagueName } from './format';

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v);
const MINUS = '−';

export interface FoundTable { path: string[]; rows: Obj[]; notes: [string, string][] }

/** Recorre un objeto y devuelve toda lista de objetos planos como tabla. */
export function findTables(v: unknown, path: string[] = [], parent: unknown = null): FoundTable[] {
  if (Array.isArray(v)) {
    const rows = v.filter(isObj);
    return rows.length && rows.length === v.length ? [{ path, rows, notes: scalars(parent) }] : [];
  }
  if (!isObj(v)) return [];
  return Object.entries(v).flatMap(([k, x]) => findTables(x, [...path, k], v));
}

/** Escalares sueltos de un objeto (period, n, note…). */
export function scalars(v: unknown): [string, string][] {
  if (!isObj(v)) return [];
  return Object.entries(v)
    .filter(([, x]) => typeof x === 'string' || typeof x === 'number')
    .map(([k, x]) => [k, typeof x === 'number' ? cell(k, x) : String(x)]);
}

/** Listas de texto (p. ej. `sources`). */
export function stringLists(v: unknown): [string, string[]][] {
  if (!isObj(v)) return [];
  return Object.entries(v)
    .filter(([, x]) => Array.isArray(x) && x.length > 0 && x.every((y) => typeof y === 'string'))
    .map(([k, x]) => [k, x as string[]]);
}

const pick = (r: Obj, keys: string[]): unknown => {
  for (const k of keys) if (r[k] !== undefined && r[k] !== null) return r[k];
  return undefined;
};

const NUM_RE = /[+\-−]?\d+(?:\.\d+)?(?:e[+-]?\d+)?/gi;

/** Intervalo desde texto "[a, b]" o lista [a, b]. */
export function parseInterval(raw: unknown): [number, number] | null {
  if (Array.isArray(raw) && raw.length === 2) {
    const lo = num(raw[0]), hi = num(raw[1]);
    return lo != null && hi != null ? [lo, hi] : null;
  }
  if (typeof raw === 'string' && /^\s*[\[(]/.test(raw)) {
    const m = raw.replace(/−/g, '-').match(NUM_RE);
    if (m && m.length === 2) return [Number(m[0]), Number(m[1])];
  }
  return null;
}

export function ciOf(r: Obj, prefix = ''): [number, number] | null {
  return parseInterval(pick(r, [`${prefix}ic`, `${prefix}ic_95`, `${prefix}ci`, `${prefix}ci_95`]));
}

// ---------- nombres legibles ----------
const MODELS: Record<string, string> = {
  mercado_pre: 'Mercado pre-cierre', mercado_cierre: 'Mercado al cierre', dixon_coles: 'Dixon-Coles de referencia',
  dc_justo: 'DC-justo (004)', dc005: 'DC-005 (005)', dc006: 'DC-tiros (006)', catboost_pi: 'CatBoost + pi-ratings',
  h1_tiros: 'H1-tiros (003)', h1_goles: 'H1-goles (003)', elo: 'Elo + logit', freq: 'Frecuencias', frecuencias: 'Frecuencias',
};
const BOOKS: Record<string, string> = {
  ps: 'Pinnacle', pinnacle: 'Pinnacle', avg: 'Promedio', b365: 'Bet365', bfe: 'Betfair Ex.', max: 'Máximo',
};
const MOMENT: Record<string, string> = { close: 'cierre', pre: 'pre-cierre' };
const METHOD: Record<string, string> = { multiplicative: 'Multiplicativo', shin: 'Shin', power: 'Potencia' };

export function modelName(s: string): string { return MODELS[s] ?? s; }
export function bookName(s: string): string { return BOOKS[s.toLowerCase()] ?? s; }
export function momentName(s: string): string { return MOMENT[s.toLowerCase()] ?? s; }
export function methodName(s: string): string { return METHOD[s.toLowerCase()] ?? s; }

/** Reemplaza identificadores de modelos dentro de un texto ("log-loss dc005 − dc_justo"). */
export function prettyText(s: string): string {
  return s.replace(/\b(mercado_pre|mercado_cierre|dixon_coles|dc_justo|dc005|dc006|catboost_pi|h1_tiros|h1_goles)\b/g,
    (m) => MODELS[m]!.replace(/ \(\d+\)$/, ''));
}

const KEYS: Record<string, string> = {
  model: 'Modelo', modelo: 'Modelo', contra: 'Contra', logloss: 'Log-loss', log_loss: 'Log-loss', rps: 'RPS', n: 'n',
  ece: 'ECE', delta: 'Δ', ic: 'IC 95 %', ic_95: 'IC 95 %', 'comparación': 'Comparación', comparacion: 'Comparación',
  medida: 'Medida', esquema: 'Esquema de bootstrap', dlogloss: 'Δ log-loss', ic_logloss: 'IC 95 % log-loss',
  drps: 'Δ RPS', ic_rps: 'IC 95 % RPS', p_unilateral: 'p unilateral', p_holm: 'p de Holm', grupo: 'Grupo',
  casa: 'Casa', momento: 'Momento', desde: 'Desde', metodo: 'Método', pendiente: 'Pendiente',
  rango_cuota: 'Rango de cuota', p_implicita_bruta: 'P implícita (con margen)', frecuencia: 'Frecuencia', roi: 'ROI',
  roi_ic: 'IC 95 % ROI', ll_pre: 'Log-loss pre', ll_cierre: 'Log-loss cierre', dif_pre_menos_cierre: 'Pre − cierre',
  corr_movimiento_residuo: 'Corr. movimiento–residuo', p: 'p', skill: 'Skill vs. cierre',
};
export function colName(k: string): string {
  if (KEYS[k]) return KEYS[k]!;
  if (MODELS[k]) return MODELS[k]!.replace(/ \(\d+\)$/, '');
  const s = k.replace(/_/g, ' ');
  return s.charAt(0).toUpperCase() + s.slice(1);
}

const TITLES: Record<string, string> = {
  models: 'Log-loss y RPS por modelo',
  comparisons: 'Comparaciones',
  dc005: 'DC-005 contra los demás baselines (ficha 005)',
  h1_vs_dc005_dependence: 'H1-tiros contra DC-005 según el esquema de bootstrap',
  dc006_criterion: 'Criterio de la ficha 006: DC-tiros contra DC-005',
  h1: 'H1 contra los baselines (ficha 003)',
  h1_by_league: 'Log-loss por liga',
  h1_by_season: 'Log-loss por temporada',
  market_a3: 'Estudio de mercado A3',
  devig_methods: 'Métodos para quitar el margen',
  flb_slope: 'Pendiente de calibración por casa',
  flb_roi_by_odds: 'ROI de apuesta plana por rango de cuota',
  pre_vs_close: 'Pre-cierre contra cierre',
};
export function titleFromPath(path: string[]): string {
  const last = path[path.length - 1];
  if (last && TITLES[last]) return TITLES[last]!;
  return path.map(colName).join(' · ');
}

// ---------- formato de celdas ----------
function decimalsOf(x: number): number {
  const s = String(x);
  if (/e-/i.test(s)) return 6;
  const i = s.indexOf('.');
  return i < 0 ? 0 : s.length - i - 1;
}

function fmtIntervalText(raw: string, key: string, digits?: number): string {
  const m = raw.replace(/−/g, '-').match(/^\s*([\[(])\s*([^,;]+?)\s*[,;]\s*([^\])]+?)\s*([\])])\s*$/);
  if (!m) return raw;
  const a = m[2]!, b = m[3]!;
  if (Number.isNaN(Number(a)) || Number.isNaN(Number(b))) return raw;
  const signed = /^[+-]/.test(a) || /^[+-]/.test(b) || isDeltaKey(key);
  const dec = (x: string) => x.split('.')[1]?.length ?? 0;
  const d = digits ?? Math.max(dec(a), dec(b));
  const f = (s: string) => (signed ? fmtSigned(Number(s), d) : fmt(Number(s), d));
  return `${m[1]}${f(a)}; ${f(b)}${m[4]}`;
}

function isDeltaKey(k: string): boolean {
  const s = k.toLowerCase();
  return s === 'delta' || s.startsWith('d') && (s === 'dlogloss' || s === 'drps') || s.startsWith('dif') || s === 'roi' || s.startsWith('ic') || s.endsWith('_ic') || s.includes('skill');
}

/** Columnas que no son medidas (conteos, temporadas): no fijan los decimales de la tabla. */
function isCountKey(k: string): boolean {
  return k === 'n' || k.startsWith('n_') || k === 'desde' || k === 'season' || k === 'temporada' || k === 'grupo';
}

/** Decimales comunes de una tabla: los de su medida más fina (entre 2 y 5), para que todos los
 *  números de la misma tabla lleven la misma cantidad. */
export function tableDigits(rows: Obj[], cols: string[]): number {
  let d = 0;
  const see = (x: number) => { if (!Number.isInteger(x)) d = Math.max(d, decimalsOf(x)); };
  for (const r of rows) for (const c of cols) {
    const k = c.toLowerCase();
    if (isCountKey(k)) continue;
    const v = r[c];
    if (typeof v === 'number') see(v);
    else if (Array.isArray(v)) { const iv = parseInterval(v); if (iv) iv.forEach(see); }
    else if (typeof v === 'string' && /^\s*[\[(]/.test(v)) {
      const m = v.replace(/−/g, '-').match(NUM_RE);
      if (m) for (const s of m) { const dd = s.split('.')[1]?.length ?? 0; d = Math.max(d, dd); }
    }
  }
  return Math.min(5, Math.max(2, d));
}

export function cell(key: string, v: unknown, digits?: number): string {
  if (v == null) return '—';
  const k = key.toLowerCase();
  if (Array.isArray(v)) {
    const iv = parseInterval(v);
    return iv ? `[${fmtSigned(iv[0], digits ?? 4)}; ${fmtSigned(iv[1], digits ?? 4)}]` : v.join(', ');
  }
  if (typeof v === 'boolean') return v ? 'sí' : 'no';
  if (typeof v === 'string') {
    if (/^\s*[\[(]/.test(v)) return fmtIntervalText(v, k, digits);
    if (k === 'grupo' && /^[A-Z]{1,3}\d$/.test(v)) return leagueName(v);
    if (k === 'model' || k === 'modelo' || k === 'contra') return modelName(v);
    if (k === 'casa') return bookName(v);
    if (k === 'momento') return momentName(v);
    if (k === 'metodo') return methodName(v);
    // "t = -0.24" y similares: coma decimal y signo menos
    return prettyText(v).replace(/(^|[^\w.])-(\d)/g, `$1${MINUS}$2`).replace(/(\d)\.(\d)/g, '$1,$2');
  }
  const x = num(v);
  if (x == null) return String(v);
  if (k === 'grupo' && Number.isInteger(x) && x > 1900) return `${x}/${String((x + 1) % 100).padStart(2, '0')}`;
  if (k === 'desde' || k === 'season' || k === 'temporada') return String(x);
  if (k === 'n' || k.startsWith('n_')) return fmtInt(x);
  if (k === 'p' || k.startsWith('p_unilateral') || k.startsWith('p_holm')) return x < 0.0001 ? '< 0,0001' : fmt(x, digits ?? 4);
  const d = digits ?? (k === 'pendiente' ? 3 : Math.min(5, Math.max(2, decimalsOf(x))));
  return isDeltaKey(k) ? fmtSigned(x, d) : fmt(x, d);
}

export function isNumericCol(rows: Obj[], key: string): boolean {
  if (key === 'grupo' || key === 'desde') return false;
  return rows.every((r) => r[key] == null || typeof r[key] === 'number' || parseInterval(r[key]) != null)
    && rows.some((r) => r[key] != null);
}

// ---------- gráficos con intervalo ----------
export interface ForestRow { label: string; group: string; slope: number; lo: number | null; hi: number | null }

/** Tabla de pendientes de calibración (FLB) por casa. */
export function findFlb(validation: unknown): ForestRow[] {
  const t = findTables(validation).find((t) => t.rows.some((r) => r.pendiente !== undefined || r.slope !== undefined));
  if (!t) return [];
  const out: ForestRow[] = [];
  for (const r of t.rows) {
    const slope = num(pick(r, ['pendiente', 'slope']));
    if (slope == null) continue;
    const book = str(pick(r, ['casa', 'book'])) ?? '';
    const moment = str(pick(r, ['momento', 'moment'])) ?? '';
    const since = str(pick(r, ['desde', 'since']));
    const method = str(pick(r, ['metodo', 'method'])) ?? 'Pendiente';
    const c = ciOf(r);
    const label = [bookName(book), moment ? momentName(moment) : '', since ? `desde ${since}` : ''].filter(Boolean).join(' · ');
    out.push({ label: label || '—', group: methodName(method), slope, lo: c?.[0] ?? null, hi: c?.[1] ?? null });
  }
  return out;
}

/** Diferencias de log-loss con IC (comparaciones entre modelos), para un gráfico de bosque. */
export function findLoglossDeltas(validation: unknown): ForestRow[] {
  if (!isObj(validation)) return [];
  const cmp = isObj(validation.comparisons) ? validation.comparisons : null;
  if (!cmp) return [];
  const out: ForestRow[] = [];
  const seen = new Set<string>();
  const push = (label: string, group: string, d: number | null, iv: [number, number] | null) => {
    if (d == null || seen.has(label)) return;
    seen.add(label);
    out.push({ label, group, slope: d, lo: iv?.[0] ?? null, hi: iv?.[1] ?? null });
  };
  for (const r of Array.isArray(cmp.h1) ? cmp.h1.filter(isObj) : []) {
    const m = str(r.modelo), c = str(r.contra);
    if (m && c) push(`${modelName(m).replace(/ \(\d+\)$/, '')} − ${modelName(c).replace(/ \(\d+\)$/, '')}`, 'Ficha 003', num(r.dlogloss), parseInterval(r.ic_logloss));
  }
  for (const r of Array.isArray(cmp.dc005) ? cmp.dc005.filter(isObj) : []) {
    const label = str(r['comparación'] ?? r.comparacion);
    if (label && /^log-loss/i.test(label)) push(prettyText(label.replace(/^log-loss\s*/i, '')), 'Ficha 005', num(r.delta), parseInterval(r.ic_95 ?? r.ic));
  }
  for (const r of Array.isArray(cmp.dc006_criterion) ? cmp.dc006_criterion.filter(isObj) : []) {
    const medida = str(r.medida) ?? '';
    const label = str(r['comparación'] ?? r.comparacion);
    if (label && /log-loss/i.test(medida) && /manda/.test(medida)) push(prettyText(label), 'Ficha 006', num(r.delta), parseInterval(r.ic_95 ?? r.ic));
  }
  return out;
}
