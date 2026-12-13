// Utilidades compartidas por las páginas que cargan datos en el cliente.
export const MINUS = '−';
export function fmt(x: number | null | undefined, d = 2): string {
  if (x == null || !Number.isFinite(x)) return '—';
  const s = new Intl.NumberFormat('es-CL', { minimumFractionDigits: d, maximumFractionDigits: d }).format(Math.abs(x));
  return (x < 0 && Number(s.replace(/\./g, '').replace(',', '.')) !== 0 ? MINUS : '') + s;
}
export function fmtSigned(x: number | null | undefined, d = 2): string {
  if (x == null || !Number.isFinite(x)) return '—';
  const s = fmt(x, d);
  return x > 0 && !/^0(,0+)?$/.test(s) ? `+${s}` : s;
}
export const pct = (p: number | null | undefined, d = 0) => (p == null || !Number.isFinite(p) ? '—' : `${fmt(p * 100, d)} %`);
export function esc(s: unknown): string {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]!));
}
export function dateEs(iso: string, opts: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'short', year: 'numeric' }): string {
  const d = new Date(`${iso.slice(0, 10)}T12:00:00Z`);
  return Number.isNaN(d.getTime()) ? iso : new Intl.DateTimeFormat('es-CL', { ...opts, timeZone: 'UTC' }).format(d).replace(/\./g, '');
}
export type P3 = { h: number; d: number; a: number };
export function p3(v: unknown): P3 | null {
  if (Array.isArray(v) && v.length === 3 && v.every((x) => typeof x === 'number')) return { h: v[0] as number, d: v[1] as number, a: v[2] as number };
  if (v && typeof v === 'object') {
    const o = v as Record<string, unknown>;
    if (typeof o.h === 'number' && typeof o.d === 'number' && typeof o.a === 'number') return { h: o.h, d: o.d, a: o.a };
  }
  return null;
}
export const RES: Record<string, 'h' | 'd' | 'a'> = { H: 'h', D: 'd', A: 'a' };
export const RES_LABEL = { h: 'Local', d: 'Empate', a: 'Visita' } as const;

/** Tri-barra (local / empate / visita) con el resultado marcado. */
export function triBar(p: P3, res: 'h' | 'd' | 'a' | null, label: string): string {
  const t = p.h + p.d + p.a || 1;
  const seg = (k: 'h' | 'd' | 'a', cls: string) =>
    `<span class="relative block h-full first:rounded-l-[2px] last:rounded-r-[2px] ${cls}" style="width:${((p[k] / t) * 100).toFixed(2)}%">${res === k ? '<span class="absolute inset-x-0 -bottom-1.5 h-0.5 bg-accent"></span>' : ''}</span>`;
  return `<div class="flex h-2.5 w-full gap-[2px]" role="img" aria-label="${esc(label)}: local ${pct(p.h)}, empate ${pct(p.d)}, visita ${pct(p.a)}">${seg('h', 'bg-seg-1')}${seg('d', 'bg-seg-2')}${seg('a', 'bg-seg-3')}</div>`;
}

/** Tres números alineados bajo la tri-barra; el del resultado en negrita. */
export function triNums(p: P3, res: 'h' | 'd' | 'a' | null): string {
  const c = (k: 'h' | 'd' | 'a', align: string) => `<span class="${align} ${res === k ? 'font-semibold text-ink' : ''}">${pct(p[k])}</span>`;
  return `<p class="num mt-1.5 flex justify-between text-xs text-muted">${c('h', '')}${c('d', 'text-center')}${c('a', 'text-right')}</p>`;
}

export async function getJson<T>(url: string): Promise<T> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${r.status} ${url}`);
  return (await r.json()) as T;
}
