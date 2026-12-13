// Lectura de los JSON en tiempo de build. Nunca lanza: si un archivo falta,
// está vacío o no se puede leer, devuelve data = null y el motivo.
import fs from 'node:fs';
import path from 'node:path';
import type {
  ByDate, Experiment, FileStatus, FinalComparison, FinalTest, Interval, LiveMetrics, Loaded, Metrics, Outcome, Probs,
  RecordRow, Upcoming, UpcomingMatch,
} from './types';

/** Modo de desarrollo con datos inventados (USE_FIXTURES=1). Nunca en producción. */
export const USING_FIXTURES = process.env.USE_FIXTURES === '1';

function dataDir(): string {
  if (USING_FIXTURES) return path.resolve(process.cwd(), 'src/fixtures');
  if (process.env.DATA_DIR) return path.resolve(process.cwd(), process.env.DATA_DIR);
  return path.resolve(process.cwd(), 'public/data');
}

export function readJson(file: string): { value: unknown; status: FileStatus } {
  const full = path.join(dataDir(), file);
  let text: string;
  try {
    text = fs.readFileSync(full, 'utf8');
  } catch {
    return { value: null, status: 'missing' };
  }
  if (text.trim() === '') return { value: null, status: 'empty' };
  try {
    const value: unknown = JSON.parse(text.replace(/^﻿/, ''));
    if (value === null) return { value: null, status: 'empty' };
    if (Array.isArray(value) && value.length === 0) return { value, status: 'empty' };
    if (typeof value === 'object' && !Array.isArray(value) && Object.keys(value as object).length === 0) {
      return { value, status: 'empty' };
    }
    return { value, status: 'ok' };
  } catch {
    return { value: null, status: 'invalid' };
  }
}

// ---------- normalizadores ----------
const isObj = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);

export function num(v: unknown): number | null {
  if (typeof v === 'number') return Number.isFinite(v) ? v : null;
  if (typeof v === 'string' && v.trim() !== '') {
    const n = Number(v.replace(',', '.'));
    return Number.isFinite(n) ? n : null;
  }
  return null;
}

export function str(v: unknown): string | null {
  if (typeof v === 'string') return v;
  if (typeof v === 'number') return String(v);
  return null;
}

export function probs(v: unknown): Probs | null {
  if (Array.isArray(v) && v.length === 3) {
    const [h, d, a] = v.map(num);
    return h != null && d != null && a != null ? { h, d, a } : null;
  }
  if (!isObj(v)) return null;
  const h = num(v.h ?? v.H ?? v.home), d = num(v.d ?? v.D ?? v.draw), a = num(v.a ?? v.A ?? v.away);
  return h != null && d != null && a != null ? { h, d, a } : null;
}

export function outcome(v: unknown): Outcome | null {
  const s = str(v)?.trim().toLowerCase();
  if (!s) return null;
  if (s === 'h' || s === '1' || s === 'home' || s === 'local') return 'h';
  if (s === 'd' || s === 'x' || s === 'draw' || s === 'empate') return 'd';
  if (s === 'a' || s === '2' || s === 'away' || s === 'visita') return 'a';
  return null;
}

function arr(v: unknown): unknown[] {
  return Array.isArray(v) ? v : [];
}

function normMatch(v: unknown): UpcomingMatch | null {
  if (!isObj(v)) return null;
  const p_model = probs(v.p_model);
  const home = str(v.home), away = str(v.away);
  if (!p_model || !home || !away) return null;
  return {
    match_id: str(v.match_id) ?? `${home}-${away}`,
    league: str(v.league) ?? '',
    kickoff_utc: str(v.kickoff_utc) ?? '',
    home, away, p_model,
    p_market: probs(v.p_market),
    market_source: str(v.market_source),
    market_snapshot_utc: str(v.market_snapshot_utc),
    fair_odds: probs(v.fair_odds),
    lambda_home: num(v.lambda_home),
    lambda_away: num(v.lambda_away),
    diff: probs(v.diff),
  };
}

function normRecord(v: unknown): RecordRow | null {
  if (!isObj(v)) return null;
  const home = str(v.home), away = str(v.away);
  if (!home || !away) return null;
  if (v.dry_run === true) return null; // un ensayo nunca es parte del registro
  const res = isObj(v.result) ? v.result : null;
  const result = res ? outcome(res.outcome) : outcome(v.result);
  const st = str(v.status);
  const status: RecordRow['status'] = st === 'pending' || st === 'no_result' || st === 'settled'
    ? st : result ? 'settled' : 'pending';
  return {
    match_id: str(v.match_id) ?? `${home}-${away}`,
    date: str(v.kickoff_utc ?? v.date) ?? '',
    decision_utc: str(v.decision_utc),
    status,
    league: str(v.league) ?? '',
    home, away,
    commit_url: str(v.commit_url),
    result: status === 'settled' ? result : null,
    home_goals: res ? num(res.home_goals) : null,
    away_goals: res ? num(res.away_goals) : null,
    model_version: str(v.model_version),
    close_source: str(v.close_source),
    p_model: probs(v.p_model),
    p_market_close: probs(v.p_market_close),
    logloss: num(v.logloss),
    rps: num(v.rps),
    logloss_market: num(v.logloss_market_close),
    rps_market: num(v.rps_market_close),
    clv: num(v.clv),
  };
}

function normByDate(v: unknown): ByDate | null {
  if (!isObj(v)) return null;
  const date = str(v.date ?? v.decision_utc ?? v.fecha);
  if (!date) return null;
  return {
    date,
    n: num(v.n),
    logloss_model: num(v.logloss_model),
    logloss_market: num(v.logloss_market),
    rps_model: num(v.rps_model),
    rps_market: num(v.rps_market),
  };
}

function normComparison(v: unknown): FinalComparison | null {
  if (!isObj(v)) return null;
  const baseline = str(v.baseline), d = num(v.d), lo = num(v.lo), hi = num(v.hi);
  if (!baseline || d == null || lo == null || hi == null) return null;
  return { baseline, d, lo, hi, d_rps: num(v.d_rps) };
}

function interval(v: unknown): Interval | null {
  if (!Array.isArray(v) || v.length !== 3) return null;
  const [d, lo, hi] = v.map(num);
  return d != null && lo != null && hi != null ? { d, lo, hi } : null;
}

function pair(v: unknown): [number, number] | null {
  if (!Array.isArray(v) || v.length !== 2) return null;
  const [lo, hi] = v.map(num);
  return lo != null && hi != null ? [lo, hi] : null;
}

function normFinalTest(v: unknown): FinalTest | null {
  if (!isObj(v)) return null;
  const verdict = isObj(v.verdict) ? v.verdict : {};
  const bronce = isObj(v.bronce) ? v.bronce : {};
  const plata = isObj(v.plata) ? v.plata : {};
  const oro = isObj(v.oro) ? v.oro : {};
  const ll = isObj(v.logloss) ? v.logloss : {};
  const ph = isObj(v.phrases) ? v.phrases : {};
  const comps = (x: unknown) => arr(x).map(normComparison).filter((c): c is FinalComparison => c !== null);
  const c = isObj(v.corrective) ? v.corrective : null;
  return {
    period: str(v.period) ?? '2024/25–2025/26',
    n: num(v.n),
    declared_model: str(v.declared_model),
    logloss_model: num(ll.declarado),
    logloss_close: num(ll.cierre),
    verdict: { bronce: verdict.bronce === true, plata: verdict.plata === true, oro: verdict.oro === true },
    comparisons: comps(bronce.comparaciones),
    corrective: c ? {
      model: str(c.model) ?? 'corregida', n: num(c.n), confirms: c.confirms === true,
      comparisons: comps(c.comparisons), minus_declared: interval(c.minus_declared), phrase: str(c.phrase),
    } : null,
    gap_close: num(plata.brecha_cierre),
    gap_ci: pair(plata.brecha_ic),
    m1_minus_market: interval(plata.m1_menos_mercado),
    m1_minus_m0: interval(plata.m1_menos_m0),
    bets: num(oro.n),
    clv: num(oro.clv),
    clv_ci: pair(oro.clv_ic),
    phrases: { bronce: str(ph.bronce), plata: str(ph.plata), oro: str(ph.oro) },
    public_phrase: str(v.public_phrase),
    reservation: str(v.reservation),
    sources: arr(v.sources).map(str).filter((s): s is string => s !== null),
  };
}

// ---------- cargadores públicos ----------
export function loadUpcoming(): Loaded<Upcoming> {
  const file = 'upcoming.json';
  const { value, status } = readJson(file);
  if (status !== 'ok' || !isObj(value)) return { data: null, status: status === 'ok' ? 'invalid' : status, file };
  const matches = arr(value.matches).map(normMatch).filter((m): m is UpcomingMatch => m !== null)
    .sort((x, y) => x.kickoff_utc.localeCompare(y.kickoff_utc));
  return {
    file,
    status: matches.length ? 'ok' : 'empty',
    data: {
      generated_utc: str(value.generated_utc),
      decision_utc: str(value.decision_utc),
      window_end_utc: str(value.window_end_utc),
      model_version: str(value.model_version),
      commit: str(value.commit),
      commit_url: str(value.commit_url),
      dry_run: value.dry_run === true,
      matches,
    },
  };
}

export function loadRecord(): Loaded<RecordRow[]> {
  const file = 'record.json';
  const { value, status } = readJson(file);
  // Acepta lista directa o {matches|rows|record: [...]}
  const list = Array.isArray(value) ? value
    : isObj(value) ? arr(value.matches ?? value.rows ?? value.record) : [];
  if (status !== 'ok') return { data: null, status, file };
  const rows = list.map(normRecord).filter((r): r is RecordRow => r !== null)
    .sort((x, y) => y.date.localeCompare(x.date));
  return { file, status: rows.length ? 'ok' : 'empty', data: rows.length ? rows : null };
}

export function loadMetrics(): Loaded<Metrics> {
  const file = 'metrics.json';
  const { value, status } = readJson(file);
  if (status !== 'ok' || !isObj(value)) return { data: null, status: status === 'ok' ? 'invalid' : status, file };
  let live: LiveMetrics | null = null;
  if (isObj(value.live)) {
    const l = value.live;
    const n = num(l.n) ?? 0;
    live = {
      n,
      n_with_market: num(l.n_with_market),
      logloss_model_same: num(l.logloss_model_same_matches),
      rps_model_same: num(l.rps_model_same_matches),
      market_label: str(l.market),
      logloss_model: num(l.logloss_model),
      logloss_market: num(l.logloss_market),
      rps_model: num(l.rps_model),
      rps_market: num(l.rps_market),
      by_date: arr(l.by_date).map(normByDate).filter((b): b is ByDate => b !== null)
        .sort((x, y) => x.date.localeCompare(y.date)),
    };
    if (n === 0 && live.by_date.length === 0) live = null;
  }
  const validation = isObj(value.validation) && Object.keys(value.validation).length ? value.validation : null;
  const paperRaw = value.paper ?? value.bankroll ?? value.saldo;
  const paper = isObj(paperRaw) && Object.keys(paperRaw).length ? paperRaw : null;
  const final_test = normFinalTest(value.final_test);
  return { file, status: live || validation || paper || final_test ? 'ok' : 'empty', data: { live, validation, final_test, paper, raw: value } };
}

export function loadExperiments(): Loaded<Experiment[]> {
  const file = 'experiments.json';
  const { value, status } = readJson(file);
  const list = Array.isArray(value) ? value : isObj(value) ? arr(value.experiments ?? value.items) : [];
  if (status !== 'ok') return { data: null, status, file };
  const rows = list.filter(isObj).map((e) => ({
    numero: str(e.numero ?? e.number ?? e.id) ?? '',
    titulo: str(e.titulo ?? e.title) ?? '',
    estado: str(e.estado ?? e.status) ?? '',
    resultado: str(e.resultado ?? e.result) ?? '',
    result_from: str(e.result_from),
    file: str(e.file),
  })).filter((e) => e.titulo !== '');
  return { file, status: rows.length ? 'ok' : 'empty', data: rows.length ? rows : null };
}

/** Archivos que existen en public/data (para el enlace "descargar"). */
export function statusLabel(s: FileStatus): string {
  return {
    ok: 'disponible',
    missing: 'todavía no existe',
    empty: 'existe pero está vacío',
    invalid: 'no se pudo leer (JSON inválido)',
  }[s];
}
