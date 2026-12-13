// Lectura en build de teams/, matches/index.json, replay/index.json y paper.json.
// Igual que data.ts: nunca lanza; si falta algo, data = null y el motivo.
import { num, readJson, str } from './data';
import type { Loaded } from './types';

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v);
const arr = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);
const nums = (v: unknown): (number | null)[] => arr(v).map(num);

// ---------- equipos ----------
export interface TeamSummary {
  id: string; name: string; leagues: string[]; seasons: number[];
  last_date: string; last_season: number | null; last_league: string;
  a: number | null; d: number | null; net: number | null; rank: number | null;
}
export interface TeamsIndex {
  generated_utc: string | null; model: string; leagues: Record<string, string>;
  current: Record<string, string>; teams: TeamSummary[]; seasons: [number, number] | null;
}

export function loadTeamsIndex(): Loaded<TeamsIndex> {
  const file = 'teams/index.json';
  const { value, status } = readJson(file);
  if (status !== 'ok' || !isObj(value)) return { data: null, status: status === 'ok' ? 'invalid' : status, file };
  const teams = arr(value.teams).filter(isObj).map((t) => ({
    id: str(t.id) ?? '', name: str(t.name) ?? '',
    leagues: arr(t.leagues).map(str).filter((s): s is string => !!s),
    seasons: nums(t.seasons).filter((s): s is number => s != null),
    last_date: str(t.last_date) ?? '', last_season: num(t.last_season), last_league: str(t.last_league) ?? '',
    a: num(t.a), d: num(t.d), net: num(t.net), rank: num(t.rank),
  })).filter((t) => t.id && t.name);
  const model = isObj(value.model) ? str(value.model.name) : str(value.model);
  const leagues: Record<string, string> = {};
  if (isObj(value.leagues)) for (const [k, v] of Object.entries(value.leagues)) leagues[k] = str(v) ?? k;
  const current: Record<string, string> = {};
  if (isObj(value.current)) for (const [k, v] of Object.entries(value.current)) { const s = str(v); if (s) current[k] = s; }
  const ss = nums(value.seasons);
  return {
    file, status: teams.length ? 'ok' : 'empty',
    data: { generated_utc: str(value.generated_utc), model: model ?? 'DC-005', leagues, current, teams,
      seasons: ss.length === 2 && ss[0] != null && ss[1] != null ? [ss[0], ss[1]] : null },
  };
}

export interface TeamSeries {
  date: string[]; season: (number | null)[]; league: (string | null)[] | null;
  a: (number | null)[]; d: (number | null)[]; net: (number | null)[];
  sd_a: (number | null)[]; sd_d: (number | null)[]; sd_net: (number | null)[];
}
export interface TeamSeasonRow {
  season: number; label: string; league: string; played: number | null; points: number | null;
  gf_pg: number | null; ga_pg: number | null; sot_for_pg: number | null; sot_against_pg: number | null;
  xs_for_pg: number | null; xs_against_pg: number | null;
}
export interface TeamDetail { id: string; name: string; leagues: string[]; series: TeamSeries; by_season: TeamSeasonRow[] }

export function loadTeam(id: string): Loaded<TeamDetail> {
  const file = `teams/${id}.json`;
  const { value, status } = readJson(file);
  if (status !== 'ok' || !isObj(value) || !isObj(value.series)) return { data: null, status: status === 'ok' ? 'invalid' : status, file };
  const s = value.series;
  const series: TeamSeries = {
    date: arr(s.date).map((x) => str(x) ?? ''),
    season: nums(s.season),
    league: Array.isArray(s.league) ? s.league.map(str) : null,
    a: nums(s.a), d: nums(s.d), net: nums(s.net), sd_a: nums(s.sd_a), sd_d: nums(s.sd_d), sd_net: nums(s.sd_net),
  };
  const b = isObj(value.by_season) ? value.by_season : {};
  const seasons = nums(b.season);
  const col = (k: string) => nums(b[k]);
  const labels = arr(b.label).map(str), leagues = arr(b.league).map(str);
  const [played, points, gf, ga, sf, sa, xf, xa] = ['played', 'points', 'gf_pg', 'ga_pg', 'sot_for_pg', 'sot_against_pg', 'xs_for_pg', 'xs_against_pg'].map(col);
  const by_season: TeamSeasonRow[] = seasons.map((season, i) => season == null ? null : ({
    season, label: labels[i] ?? String(season), league: leagues[i] ?? '',
    played: played![i] ?? null, points: points![i] ?? null, gf_pg: gf![i] ?? null, ga_pg: ga![i] ?? null,
    sot_for_pg: sf![i] ?? null, sot_against_pg: sa![i] ?? null, xs_for_pg: xf![i] ?? null, xs_against_pg: xa![i] ?? null,
  })).filter((r): r is TeamSeasonRow => r !== null);
  return {
    file, status: series.date.length ? 'ok' : 'empty',
    data: { id: str(value.id) ?? id, name: str(value.name) ?? id, leagues: arr(value.leagues).map(str).filter((x): x is string => !!x), series, by_season },
  };
}

// ---------- fichas de partido (solo la estructura, para los selectores) ----------
export interface MatchFileRef { season: number; label: string; split: string; league: string; name: string; file: string; n: number | null }

export function loadMatchFiles(): Loaded<MatchFileRef[]> {
  const file = 'matches/index.json';
  const { value, status } = readJson(file);
  if (status !== 'ok' || !isObj(value)) return { data: null, status: status === 'ok' ? 'invalid' : status, file };
  const out: MatchFileRef[] = [];
  for (const s of arr(value.seasons).filter(isObj)) {
    const season = num(s.season);
    if (season == null) continue;
    for (const l of arr(s.leagues).filter(isObj)) {
      const f = str(l.file), lg = str(l.league);
      if (!f || !lg) continue;
      out.push({ season, label: str(s.label) ?? String(season), split: str(s.split) ?? '', league: lg, name: str(l.name) ?? lg, file: f, n: num(l.n) });
    }
  }
  return { file, status: out.length ? 'ok' : 'empty', data: out.length ? out : null };
}

// ---------- máquina del tiempo (solo el índice de temporadas) ----------
export interface ReplaySeasonRef {
  season: number; label: string; role: string; file: string; n: number | null;
  logloss: { model: number | null; dc005: number | null; pre: number | null; close: number | null };
}
export interface ReplayIndex { leagues: { code: string; name: string }[]; models: Record<string, string>; seasons: ReplaySeasonRef[]; nota_roles: string | null }

export function loadReplayIndex(): Loaded<ReplayIndex> {
  const file = 'replay/index.json';
  const { value, status } = readJson(file);
  if (status !== 'ok' || !isObj(value)) return { data: null, status: status === 'ok' ? 'invalid' : status, file };
  const seasons = arr(value.seasons).filter(isObj).map((s) => {
    const sum = isObj(s.summary) ? s.summary : {};
    const ll = isObj(sum.logloss) ? sum.logloss : {};
    return {
      season: num(s.season) ?? 0, label: str(s.label) ?? '', role: str(s.role) ?? '', file: str(s.file) ?? '', n: num(sum.n),
      logloss: { model: num(ll.model), dc005: num(ll.dc005), pre: num(ll.pre), close: num(ll.close) },
    };
  }).filter((s) => s.file && s.season);
  const leagues = arr(value.leagues).filter(isObj).map((l) => ({ code: str(l.code) ?? '', name: str(l.name) ?? '' })).filter((l) => l.code);
  const models: Record<string, string> = {};
  if (isObj(value.models)) for (const [k, v] of Object.entries(value.models)) models[k] = str(v) ?? k;
  return { file, status: seasons.length ? 'ok' : 'empty', data: { leagues, models, seasons, nota_roles: str(value.nota_roles) } };
}

// ---------- saldo de papel ----------
export interface PaperBet {
  date: string; match: string; bet: string;
  clv: number | null; won: boolean | null; cum_profit: number | null; bank_kelly: number | null;
}
export interface PaperSplit {
  key: string; label: string; n_bets: number | null; bets: PaperBet[]; band_note: string | null; n_note: string | null; n_below_band: number | null;
  curve: { cum_profit: (number | null)[]; lo: (number | null)[]; hi: (number | null)[]; bank_kelly: (number | null)[] };
  summary: { n: number | null; clv: number | null; clv_ci: [number, number] | null; roi_flat: number | null; drawdown_flat: number | null;
    bank_kelly: number | null; drawdown_kelly: number | null; clv_random_percentile: number | null; roi_random_percentile: number | null };
}
export interface Paper { generated_utc: string | null; context: string | null; rule: string | null; band: string | null; splits: PaperSplit[] }

export function loadPaper(): Loaded<Paper> {
  const file = 'paper.json';
  const { value, status } = readJson(file);
  if (status !== 'ok' || !isObj(value)) return { data: null, status: status === 'ok' ? 'invalid' : status, file };
  const splitsRaw = isObj(value.splits) ? value.splits : {};
  const order = ['validacion', 'prueba_final'];
  const keys = Object.keys(splitsRaw).sort((a, b) => (order.indexOf(a) + 99 * +(order.indexOf(a) < 0)) - (order.indexOf(b) + 99 * +(order.indexOf(b) < 0)));
  const splits: PaperSplit[] = keys.map((key) => {
    const s = isObj(splitsRaw[key]) ? splitsRaw[key] as Obj : {};
    const c = isObj(s.curve) ? s.curve : {};
    const m = isObj(s.summary) ? s.summary : {};
    const ci = arr(m.clv_ci).map(num);
    return {
      key, label: str(s.label) ?? key, n_bets: num(s.n_bets), band_note: str(s.band_note), n_note: str(s.n_note), n_below_band: num(s.n_below_band),
      bets: arr(s.bets).filter(isObj).map((b) => ({
        date: str(b.date) ?? '', match: str(b.match) ?? '', bet: str(b.bet) ?? '',
        clv: num(b.clv),
        won: typeof b.won === 'boolean' ? b.won : null, cum_profit: num(b.cum_profit), bank_kelly: num(b.bank_kelly),
      })),
      curve: { cum_profit: nums(c.cum_profit), lo: nums(c.lo), hi: nums(c.hi), bank_kelly: nums(c.bank_kelly) },
      summary: {
        n: num(m.n), clv: num(m.clv), clv_ci: ci.length === 2 && ci[0] != null && ci[1] != null ? [ci[0], ci[1]] : null,
        roi_flat: num(m.roi_flat), drawdown_flat: num(m.drawdown_flat), bank_kelly: num(m.bank_kelly), drawdown_kelly: num(m.drawdown_kelly),
        clv_random_percentile: num(m.clv_random_percentile), roi_random_percentile: num(m.roi_random_percentile),
      },
    };
  });
  return { file, status: splits.length ? 'ok' : 'empty', data: { generated_utc: str(value.generated_utc), context: str(value.context), rule: str(value.rule), band: str(value.band), splits } };
}
