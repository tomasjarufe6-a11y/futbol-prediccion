// Contrato de datos de web/public/data/*.json (ver SCHEMA.md si existe).
// Todo es opcional a la hora de leer: el sitio nunca asume que un campo está.

export type Outcome = 'h' | 'd' | 'a';
export interface Probs { h: number; d: number; a: number }

export interface UpcomingMatch {
  match_id: string;
  league: string;
  kickoff_utc: string;
  home: string;
  away: string;
  p_model: Probs;
  p_market: Probs | null;
  market_source: string | null;
  market_snapshot_utc: string | null;
  fair_odds: Probs | null;
  lambda_home: number | null;
  lambda_away: number | null;
  diff: Probs | null;
}

export interface Upcoming {
  generated_utc: string | null;
  decision_utc: string | null;
  window_end_utc: string | null;
  model_version: string | null;
  commit: string | null;
  commit_url: string | null;
  dry_run: boolean;
  matches: UpcomingMatch[];
}

export type RecordStatus = 'pending' | 'settled' | 'no_result';

export interface RecordRow {
  match_id: string;
  /** kickoff_utc (o date en el contrato antiguo). */
  date: string;
  decision_utc: string | null;
  status: RecordStatus;
  home_goals: number | null;
  away_goals: number | null;
  model_version: string | null;
  close_source: string | null;
  logloss_market: number | null;
  rps_market: number | null;
  league: string;
  home: string;
  away: string;
  commit_url: string | null;
  result: Outcome | null;
  p_model: Probs | null;
  p_market_close: Probs | null;
  logloss: number | null;
  rps: number | null;
  clv: number | null;
}

export interface ByDate {
  date: string;
  n: number | null;
  logloss_model: number | null;
  logloss_market: number | null;
  rps_model: number | null;
  rps_market: number | null;
}

export interface LiveMetrics {
  n: number;
  n_with_market: number | null;
  /** Log-loss y RPS del modelo en los mismos partidos que tienen cierre. */
  logloss_model_same: number | null;
  rps_model_same: number | null;
  market_label: string | null;
  logloss_model: number | null;
  logloss_market: number | null;
  rps_model: number | null;
  rps_market: number | null;
  by_date: ByDate[];
}

/** Tabla genérica: filas de objetos planos. */
export type Row = Record<string, unknown>;

export interface Metrics {
  live: LiveMetrics | null;
  validation: Record<string, unknown> | null;
  /** Bloques opcionales (si el exportador los agrega). */
  paper: Record<string, unknown> | null;
  raw: Record<string, unknown>;
}

export interface Experiment {
  numero: string;
  titulo: string;
  estado: string;
  resultado: string;
  file: string | null;
}

/** Estado de cada archivo: para explicar por qué algo está vacío. */
export type FileStatus = 'ok' | 'missing' | 'empty' | 'invalid';

export interface Loaded<T> {
  data: T | null;
  status: FileStatus;
  file: string;
}
