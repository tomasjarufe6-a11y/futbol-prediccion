// Derivaciones deterministas de los JSON (sin estimar nada nuevo):
// bins de calibración y promedios acumulados.
import type { ByDate, Outcome, Probs, RecordRow } from './types';

const OUTCOMES: Outcome[] = ['h', 'd', 'a'];

export function lossOf(p: Probs | null, r: Outcome | null): number | null {
  if (!p || !r) return null;
  const q = p[r];
  return q > 0 ? -Math.log(q) : null;
}

export function rpsOf(p: Probs | null, r: Outcome | null): number | null {
  if (!p || !r) return null;
  const o = { h: [1, 0, 0], d: [0, 1, 0], a: [0, 0, 1] }[r];
  const c1 = p.h - o[0]!;
  const c2 = p.h + p.d - o[0]! - o[1]!;
  return (c1 * c1 + c2 * c2) / 2;
}

export interface CalBin { x: number; y: number; n: number; lo: number; hi: number }

/** Calibración en bins de ancho `width` sobre las tres salidas apiladas. */
export function calibration(rows: RecordRow[], which: 'model' | 'market', width = 0.1): CalBin[] {
  const k = Math.round(1 / width);
  const acc = Array.from({ length: k }, () => ({ sp: 0, sy: 0, n: 0 }));
  for (const r of rows) {
    const p = which === 'model' ? r.p_model : r.p_market_close;
    if (!p || !r.result) continue;
    for (const o of OUTCOMES) {
      const i = Math.min(k - 1, Math.floor(p[o] / width));
      const b = acc[i]!;
      b.sp += p[o];
      b.sy += r.result === o ? 1 : 0;
      b.n += 1;
    }
  }
  return acc.filter((b) => b.n > 0).map((b, idx) => {
    const y = b.sy / b.n;
    // Intervalo de Wilson al 95 % para la frecuencia observada del bin.
    const z = 1.96, n = b.n;
    const den = 1 + (z * z) / n;
    const c = (y + (z * z) / (2 * n)) / den;
    const h = (z * Math.sqrt((y * (1 - y)) / n + (z * z) / (4 * n * n))) / den;
    void idx;
    return { x: b.sp / b.n, y, n, lo: Math.max(0, c - h), hi: Math.min(1, c + h) };
  });
}

export interface CumPoint { date: string; model: number | null; market: number | null; n: number }

/** Log-loss promedio acumulado por fecha, desde el registro partido a partido. */
export function cumulativeFromRecord(rows: RecordRow[], metric: 'logloss' | 'rps' = 'logloss'): CumPoint[] {
  const all = rows.filter((r) => r.result).slice().sort((a, b) => a.date.localeCompare(b.date));
  // Si hay cierre en algún partido, comparo solo en los partidos que lo tienen (mismos partidos).
  const anyMarket = all.some((r) => r.p_market_close || r.logloss_market != null);
  const settled = anyMarket ? all.filter((r) => r.p_market_close || r.logloss_market != null) : all;
  const out: CumPoint[] = [];
  let sm = 0, nm = 0, sk = 0, nk = 0, n = 0;
  for (let i = 0; i < settled.length; i++) {
    const r = settled[i]!;
    const lm = metric === 'logloss' ? (r.logloss ?? lossOf(r.p_model, r.result)) : (r.rps ?? rpsOf(r.p_model, r.result));
    const lk = metric === 'logloss' ? (r.logloss_market ?? lossOf(r.p_market_close, r.result)) : (r.rps_market ?? rpsOf(r.p_market_close, r.result));
    if (lm != null) { sm += lm; nm++; }
    if (lk != null) { sk += lk; nk++; }
    n++;
    const next = settled[i + 1];
    const day = r.date.slice(0, 10);
    if (!next || next.date.slice(0, 10) !== day) {
      out.push({ date: day, model: nm ? sm / nm : null, market: nk ? sk / nk : null, n });
    }
  }
  return out;
}

/** Igual, pero desde metrics.live.by_date (promedios por fecha ponderados por n). */
export function cumulativeFromByDate(rows: ByDate[], metric: 'logloss' | 'rps' = 'logloss'): CumPoint[] {
  const out: CumPoint[] = [];
  let sm = 0, sk = 0, n = 0, nk = 0;
  for (const b of rows) {
    const w = b.n ?? 1;
    const m = metric === 'logloss' ? b.logloss_model : b.rps_model;
    const k = metric === 'logloss' ? b.logloss_market : b.rps_market;
    if (m == null) continue;
    sm += m * w; n += w;
    if (k != null) { sk += k * w; nk += w; }
    out.push({ date: b.date.slice(0, 10), model: sm / n, market: nk ? sk / nk : null, n });
  }
  return out;
}

export function mean(xs: number[]): number | null {
  return xs.length ? xs.reduce((s, x) => s + x, 0) / xs.length : null;
}
