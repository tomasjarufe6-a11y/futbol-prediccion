// Gráficos ECharts. Se cargan al entrar en pantalla y se repintan al cambiar el tema.
import type { EChartsType } from 'echarts/core';

export type Kind = 'cumulative' | 'calibration' | 'forest' | 'equity' | 'bands' | 'lines';
type Tone = 'model' | 'market' | 'third' | 'muted' | 'ink';
interface BandSeries { name: string; tone: Tone; y: (number | null)[]; lo?: (number | null)[]; hi?: (number | null)[]; dashed?: boolean }

interface CumPoint { date: string; model: number | null; market: number | null; n: number }
interface CalBin { x: number; y: number; n: number; lo: number; hi: number }
interface FlbRow { label: string; group: string; slope: number; lo: number | null; hi: number | null }
interface EqPoint { x: string; y: number; lo: number | null; hi: number | null; tip?: string }

const MINUS = '−';
const nf = (d: number) => new Intl.NumberFormat('es-CL', { minimumFractionDigits: d, maximumFractionDigits: d });
const fmt = (x: number | null | undefined, d = 4): string => {
  if (x == null || !Number.isFinite(x)) return '—';
  const s = nf(d).format(Math.abs(x));
  return x < 0 ? MINUS + s : s;
};
const pct = (x: number, d = 0) => `${fmt(x * 100, d)} %`;

function css(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function palette() {
  return {
    ink: css('--ink'), muted: css('--muted'), grid: css('--c-grid'), axis: css('--c-axis'),
    model: css('--c-model'), market: css('--c-market'), third: css('--c-third'),
    raised: css('--raised'), line: css('--line-strong'), bg: css('--bg'),
  };
}

let echartsMod: typeof import('./echarts-setup') | null = null;
async function lib() {
  echartsMod ??= await import('./echarts-setup');
  return echartsMod;
}

function baseOption(p: ReturnType<typeof palette>) {
  const mono = getComputedStyle(document.documentElement).getPropertyValue('--font-mono') || 'monospace';
  const sans = getComputedStyle(document.body).fontFamily;
  return {
    animationDuration: 500,
    textStyle: { fontFamily: sans, color: p.muted },
    grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
    tooltip: {
      backgroundColor: p.raised, borderColor: p.line, borderWidth: 1,
      textStyle: { color: p.ink, fontFamily: sans, fontSize: 13 },
      extraCssText: 'box-shadow:none;border-radius:2px;',
    },
    _mono: mono,
  };
}

function axisStyle(p: ReturnType<typeof palette>, mono: string) {
  return {
    axisLine: { lineStyle: { color: p.axis } },
    axisTick: { show: false },
    axisLabel: { color: p.muted, fontFamily: mono, fontSize: 11 },
    splitLine: { lineStyle: { color: p.grid } },
    nameTextStyle: { color: p.muted, fontSize: 12 },
  };
}

function shortDay(iso: string): string {
  const d = new Date(`${iso}T12:00:00Z`);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat('es-CL', { day: 'numeric', month: 'short', timeZone: 'UTC' }).format(d).replace(/\./g, '');
}

function monthYear(iso: string): string {
  const d = new Date(`${iso}T12:00:00Z`);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat('es-CL', { month: 'short', year: '2-digit', timeZone: 'UTC' }).format(d).replace(/\./g, '');
}

function build(kind: Kind, data: unknown, narrow: boolean): Record<string, unknown> {
  const p = palette();
  const b = baseOption(p);
  const mono = b._mono;
  const ax = axisStyle(p, mono);
  const { _mono, ...base } = b;
  void _mono;

  if (kind === 'cumulative') {
    const d = data as { points: CumPoint[]; metric: string };
    return {
      ...base,
      tooltip: {
        ...base.tooltip, trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: p.axis } },
        formatter: (ps: { dataIndex: number }[]) => {
          const pt = d.points[ps[0]?.dataIndex ?? 0];
          if (!pt) return '';
          return `<div style="font-family:${mono};font-size:12px">${shortDay(pt.date)} · n = ${pt.n}</div>`
            + `<div><span style="color:${p.model}">●</span> Modelo ${fmt(pt.model)}</div>`
            + `<div><span style="color:${p.market}">●</span> Mercado ${fmt(pt.market)}</div>`;
        },
      },
      xAxis: { type: 'category', data: d.points.map((x) => shortDay(x.date)), boundaryGap: false, ...ax, splitLine: { show: false } },
      yAxis: { type: 'value', scale: true,
        ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => fmt(v, 3) } },
      series: [
        { name: 'Modelo', type: 'line', data: d.points.map((x) => x.model), showSymbol: d.points.length < 30, symbolSize: 8,
          lineStyle: { width: 2, color: p.model }, itemStyle: { color: p.model, borderColor: p.raised, borderWidth: 2 },
},
        { name: 'Mercado', type: 'line', data: d.points.map((x) => x.market), showSymbol: d.points.length < 30, symbolSize: 8,
          lineStyle: { width: 2, color: p.market }, itemStyle: { color: p.market, borderColor: p.raised, borderWidth: 2 },
},
      ],
      grid: { ...base.grid, right: narrow ? 12 : 24, top: 16 },
    };
  }

  if (kind === 'calibration') {
    const d = data as { model: CalBin[]; market: CalBin[] };
    const whisker = (bins: CalBin[], color: string, dx: number) => ({
      type: 'custom', silent: true, z: 1,
      renderItem: (_: unknown, api: { value: (i: number) => number; coord: (v: number[]) => number[] }) => {
        const x = api.value(0), lo = api.value(1), hi = api.value(2);
        const a = api.coord([x, lo]), c = api.coord([x, hi]);
        return { type: 'line', shape: { x1: (a[0] ?? 0) + dx, y1: a[1], x2: (c[0] ?? 0) + dx, y2: c[1] }, style: { stroke: color, lineWidth: 1.5, opacity: 0.55 } };
      },
      data: bins.map((q) => [q.x, q.lo, q.hi]),
    });
    const maxN = Math.max(1, ...d.model.map((q) => q.n), ...d.market.map((q) => q.n));
    const size = (n: number) => 8 + 14 * Math.sqrt(n / maxN);
    const tip = (name: string, color: string) => (pt: { data: number[] }) => {
      const [x = 0, y = 0, n = 0, lo = 0, hi = 0] = pt.data;
      return `<div><span style="color:${color}">●</span> ${name}</div>`
        + `<div style="font-family:${mono};font-size:12px">dije ${pct(x, 1)} · pasó ${pct(y, 1)}<br>IC 95 % [${pct(lo, 0)}; ${pct(hi, 0)}] · n = ${n}</div>`;
    };
    const pts = (bins: CalBin[]) => bins.map((q) => [q.x, q.y, q.n, q.lo, q.hi]);
    return {
      ...base,
      tooltip: { ...base.tooltip, trigger: 'item' },
      grid: { ...base.grid, top: narrow ? 12 : 28, bottom: narrow ? 8 : 34 },
      xAxis: { type: 'value', min: 0, max: 1, name: narrow ? '' : 'Probabilidad anunciada', nameLocation: 'middle', nameGap: 30,
        ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v) } },
      yAxis: { type: 'value', min: 0, max: 1, name: narrow ? '' : 'Frecuencia observada', ...ax,
        nameTextStyle: { ...ax.nameTextStyle, align: 'left' },
        axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v) } },
      series: [
        { type: 'line', data: [[0, 0], [1, 1]], silent: true, symbol: 'none', lineStyle: { color: p.axis, type: [4, 4], width: 1 }, z: 0 },
        whisker(d.model, p.model, -3), whisker(d.market, p.market, 3),
        { name: 'Modelo', type: 'scatter', data: pts(d.model), symbolSize: (v: number[]) => size(v[2] ?? 1),
          itemStyle: { color: p.model, borderColor: p.raised, borderWidth: 2 }, tooltip: { formatter: tip('Modelo', p.model) }, z: 3 },
        { name: 'Mercado', type: 'scatter', symbol: 'diamond', data: pts(d.market), symbolSize: (v: number[]) => size(v[2] ?? 1),
          itemStyle: { color: p.market, borderColor: p.raised, borderWidth: 2 }, tooltip: { formatter: tip('Mercado al cierre', p.market) }, z: 2 },
      ],
    };
  }

  if (kind === 'forest') {
    const d = data as { rows: FlbRow[]; groups: string[]; ref: number; axis: string; digits: number; signed?: boolean; tones?: string[] };
    const ref = d.ref ?? 1;
    const dg = d.digits ?? 3;
    const f = (x: number) => (d.signed && x > 0 ? '+' : '') + fmt(x, dg);
    const labels = [...new Set(d.rows.map((r) => r.label))];
    const toneColor: Record<string, string> = { model: p.model, market: p.market, third: p.third, muted: p.muted, ink: p.ink };
    const colors = (d.tones ?? ['model', 'market', 'third']).map((t) => toneColor[t] ?? p.ink);
    const n = d.groups.length;
    type Api = { value: (i: number) => number; coord: (v: number[]) => number[]; size: (v: number[]) => number[] };
    const series = d.groups.map((g, gi) => {
      const color = colors[gi % colors.length]!;
      const rows = d.rows.filter((r) => r.group === g);
      void n;
      // desplazamiento vertical solo cuando una fila tiene varias series
      const fracOf = (label: string) => {
        const present = d.groups.filter((gg) => d.rows.some((r) => r.label === label && r.group === gg));
        const k = present.length, i = present.indexOf(g);
        return k > 1 ? (i - (k - 1) / 2) * 0.3 : 0;
      };
      return {
        name: g, type: 'custom', z: 3,
        renderItem: (_: unknown, api: Api) => {
          const yi = api.value(0), x = api.value(1), lo = api.value(2), hi = api.value(3);
          const band = api.size([0, 1])[1] ?? 0;
          const c = api.coord([x, yi]);
          const y = (c[1] ?? 0) + fracOf(labels[yi] ?? '') * band;
          const children: Record<string, unknown>[] = [];
          if (Number.isFinite(lo) && Number.isFinite(hi)) {
            const a = api.coord([lo, yi]), b = api.coord([hi, yi]);
            children.push({ type: 'line', shape: { x1: a[0], y1: y, x2: b[0], y2: y }, style: { stroke: color, lineWidth: 2 } });
          }
          children.push({ type: 'circle', shape: { cx: c[0], cy: y, r: 5 }, style: { fill: color, stroke: p.raised, lineWidth: 2 } });
          return { type: 'group', children };
        },
        encode: { x: [1, 2, 3], y: 0, tooltip: [1] },
        data: rows.map((r) => [labels.indexOf(r.label), r.slope, r.lo ?? NaN, r.hi ?? NaN]),
        tooltip: {
          formatter: (pt: { dataIndex: number }) => {
            const r = rows[pt.dataIndex];
            if (!r) return '';
            return `<div>${r.label}</div><div style="font-family:${mono};font-size:12px"><span style="color:${color}">●</span> ${g}: ${f(r.slope)}`
              + (r.lo != null && r.hi != null ? ` [${f(r.lo)}; ${f(r.hi)}]` : '') + '</div>';
          },
        },
      };
    });
    const allX = d.rows.flatMap((r) => [r.slope, r.lo ?? r.slope, r.hi ?? r.slope]);
    const minX = Math.min(ref, ...allX), maxX = Math.max(ref, ...allX);
    const pad = (maxX - minX) * 0.06;
    return {
      ...base,
      tooltip: { ...base.tooltip, trigger: 'item' },
      grid: { ...base.grid, top: 8, bottom: narrow ? 8 : 34 },
      xAxis: { type: 'value', min: minX - pad, max: maxX + pad, name: narrow ? '' : d.axis, splitNumber: narrow ? 3 : 5,
        nameLocation: 'middle', nameGap: 30, ...ax, axisLine: { show: false },
        axisLabel: { ...ax.axisLabel, hideOverlap: true, showMinLabel: false, showMaxLabel: false, formatter: (v: number) => f(v) } },
      yAxis: { type: 'category', data: labels, inverse: true, ...ax, axisLine: { show: false },
        splitLine: { show: true, lineStyle: { color: p.grid } },
        axisLabel: { ...ax.axisLabel, fontSize: narrow ? 10 : 11, color: p.ink, width: narrow ? 110 : 260, overflow: 'break', lineHeight: 13 } },
      series: [
        ...series,
        { type: 'line', silent: true, symbol: 'none', z: 1,
          markLine: { silent: true, symbol: 'none', label: { show: false }, lineStyle: { color: p.ink, type: [4, 4], width: 1, opacity: 0.6 }, data: [{ xAxis: ref }] },
          data: [] },
      ],
    };
  }

  if (kind === 'bands' || kind === 'lines') {
    const d = data as { x: string[]; series: BandSeries[]; ref?: number; digits?: number; mark?: number | null; xFormat?: 'month' | 'day' };
    const dg = d.digits ?? 2;
    const tone: Record<Tone, string> = { model: p.model, market: p.market, third: p.third, muted: p.muted, ink: p.ink };
    const xLabel = (iso: string) => d.xFormat === 'month' ? monthYear(iso) : shortDay(iso);
    const series: Record<string, unknown>[] = [];
    d.series.forEach((s, i) => {
      const color = tone[s.tone] ?? p.ink;
      if (kind === 'bands' && s.lo && s.hi) {
        const lo = s.lo, hi = s.hi;
        series.push({ name: `_lo${i}`, type: 'line', stack: `b${i}`, stackStrategy: 'all', data: lo, symbol: 'none', lineStyle: { opacity: 0 }, silent: true, tooltip: { show: false } });
        series.push({ name: `_band${i}`, type: 'line', stack: `b${i}`, stackStrategy: 'all', symbol: 'none', lineStyle: { opacity: 0 }, silent: true,
          data: lo.map((l, k) => (l != null && hi[k] != null ? (hi[k] as number) - l : null)), areaStyle: { color, opacity: 0.16 } });
      }
      series.push({ name: s.name, type: 'line', data: s.y, symbol: 'none', z: 3, connectNulls: false,
        lineStyle: { width: 2, color, type: s.dashed ? [5, 4] : 'solid' }, itemStyle: { color } });
    });
    const marks: Record<string, unknown>[] = [];
    if (d.ref != null) marks.push({ yAxis: d.ref, lineStyle: { color: p.ink, type: [4, 4], width: 1, opacity: 0.55 } });
    if (d.mark != null && d.mark >= 0) marks.push({ xAxis: d.mark, lineStyle: { color: p.ink, type: 'solid', width: 1, opacity: 0.5 } });
    if (marks.length) series.push({ type: 'line', silent: true, symbol: 'none', data: [], z: 1, markLine: { silent: true, symbol: 'none', label: { show: false }, data: marks } });
    return {
      ...base,
      tooltip: {
        ...base.tooltip, trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: p.axis } },
        formatter: (ps: { dataIndex: number }[]) => {
          const i = ps[0]?.dataIndex ?? 0;
          const head = `<div style="font-family:${mono};font-size:12px">${d.x[i] ?? ''}</div>`;
          return head + d.series.map((s) => {
            const v = s.y[i];
            const band = kind === 'bands' && s.lo && s.hi && s.lo[i] != null && s.hi[i] != null ? ` <span style="color:${p.muted}">[${fmt(s.lo[i], dg)}; ${fmt(s.hi[i], dg)}]</span>` : '';
            return `<div><span style="color:${tone[s.tone]}">●</span> ${s.name} ${fmt(v, dg)}${band}</div>`;
          }).join('');
        },
      },
      grid: { ...base.grid, right: narrow ? 12 : 24 },
      xAxis: { type: 'category', data: d.x.map(xLabel), boundaryGap: false, ...ax, splitLine: { show: false },
        axisLabel: { ...ax.axisLabel, hideOverlap: true } },
      yAxis: { type: 'value', scale: true, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => fmt(v, dg > 2 ? 3 : 1) } },
      series,
    };
  }

  // equity
  const d = data as { points: EqPoint[]; xName?: string };
  const hasBand = d.points.some((q) => q.lo != null && q.hi != null);
  return {
    ...base,
    tooltip: {
      ...base.tooltip, trigger: 'axis',
      formatter: (ps: { dataIndex: number }[]) => {
        const q = d.points[ps[0]?.dataIndex ?? 0];
        if (!q) return '';
        return `<div style="font-family:${mono};font-size:12px">${q.tip ?? q.x}</div><div><span style="color:${p.model}">●</span> Saldo ${fmt(q.y, 2)}</div>`
          + (q.lo != null && q.hi != null ? `<div style="color:${p.muted}">Azar: ${fmt(q.lo, 2)} – ${fmt(q.hi, 2)}</div>` : '');
      },
    },
    grid: { ...base.grid, bottom: d.xName && !narrow ? 30 : 8 },
    xAxis: { type: 'category', data: d.points.map((q) => (/^\d{4}-\d{2}-\d{2}$/.test(q.x) ? shortDay(q.x) : q.x)), boundaryGap: false, ...ax, splitLine: { show: false },
      name: narrow ? '' : (d.xName ?? ''), nameLocation: 'middle', nameGap: 28 },
    yAxis: { type: 'value', scale: true, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => fmt(v, 0) } },
    series: [
      ...(hasBand ? [
        { name: 'base', type: 'line', stack: 'band', stackStrategy: 'all', data: d.points.map((q) => q.lo), symbol: 'none', lineStyle: { opacity: 0 }, silent: true },
        { name: 'Banda del azar', type: 'line', stack: 'band', stackStrategy: 'all', data: d.points.map((q) => (q.lo != null && q.hi != null ? q.hi - q.lo : null)),
          symbol: 'none', lineStyle: { opacity: 0 }, areaStyle: { color: p.line, opacity: 0.45 }, silent: true },
      ] : []),
      { name: 'Saldo', type: 'line', data: d.points.map((q) => q.y), symbol: d.points.length < 60 ? 'circle' : 'none', symbolSize: 6,
        itemStyle: { color: p.model, borderColor: p.raised, borderWidth: 1.5 }, lineStyle: { width: 2, color: p.model }, z: 3,
        markLine: { silent: true, symbol: 'none', label: { show: false }, lineStyle: { color: p.ink, type: [4, 4], width: 1, opacity: 0.55 }, data: [{ yAxis: 0 }] } },
    ],
  };
}

const charts = new Map<HTMLElement, EChartsType>();

async function render(el: HTMLElement): Promise<void> {
  const kind = el.dataset.chart as Kind;
  let data: unknown;
  try { data = JSON.parse(el.dataset.payload ?? 'null'); } catch { return; }
  if (!data) return;
  const { echarts } = await lib();
  el.querySelector('[data-chart-fallback]')?.remove();
  charts.get(el)?.dispose();
  const chart = echarts.init(el, undefined, { renderer: 'svg' });
  const narrow = el.clientWidth < 520;
  chart.setOption(build(kind, data, narrow) as never);
  charts.set(el, chart);
}

let listening = false;
function listen(): void {
  if (listening) return;
  listening = true;
  window.addEventListener('themechange', () => { for (const el of charts.keys()) void render(el); });
  let t: number | undefined;
  window.addEventListener('resize', () => {
    window.clearTimeout(t);
    t = window.setTimeout(() => { for (const el of charts.keys()) void render(el); }, 200);
  });
}

/** Libera un gráfico pintado con paint(). */
export function unpaint(el: HTMLElement): void {
  charts.get(el)?.dispose();
  charts.delete(el);
}

/** Pinta (o repinta) un gráfico con datos cargados en el cliente. */
export async function paint(el: HTMLElement, kind: Kind, payload: unknown): Promise<void> {
  listen();
  el.dataset.chart = kind;
  el.dataset.payload = JSON.stringify(payload);
  if (!charts.has(el)) el.replaceChildren(); // quita el texto de carga o de estado vacío
  await render(el);
}

let mounted = false;
export function mountCharts(): void {
  if (mounted) return;
  mounted = true;
  listen();
  const els = [...document.querySelectorAll<HTMLElement>('[data-chart]')];
  if (!els.length) return;
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (e.isIntersecting) { io.unobserve(e.target); void render(e.target as HTMLElement); }
    }
  }, { rootMargin: '200px' });
  els.forEach((el) => io.observe(el));
}
