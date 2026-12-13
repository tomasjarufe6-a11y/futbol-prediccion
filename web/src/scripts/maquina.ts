// Máquina del tiempo: carga en el cliente una temporada de replay/.
import { paint, unpaint as charts_dispose } from './charts';
import { dateEs, esc, fmt, fmtSigned, getJson, p3, RES, RES_LABEL, triBar, triNums } from './ui';

interface SeasonRef { season: number; label: string; role: string; file: string }
interface Cfg { base: string; seasons: SeasonRef[]; leagues: { code: string; name: string }[] }
interface Summary { n: number; logloss: { model: number | null; dc005: number | null; pre: number | null; close: number | null }; n_pre?: number; hits?: { model: number; close: number } }
interface RMatch { league: string; date: string; home: string; away: string; score: string; result: string; p_model: number[]; p_dc005: number[]; p_close: number[] }
interface RDate extends Summary { date: string; leagues: Record<string, Summary>; matches: RMatch[] }
interface Cum { dates: string[]; n: number[]; model: (number | null)[]; dc005: (number | null)[]; close: (number | null)[] }
interface SeasonData { season: number; label: string; role: string; reserva?: string | null; summary: Summary; cumulative: Record<string, Cum>; dates: RDate[] }


const isFinal = (role: string) => /prueba/i.test(role);

async function main(root: HTMLElement, cfg: Cfg) {
  const $ = <T extends HTMLElement>(s: string) => root.querySelector<T>(s)!;
  const selS = $<HTMLSelectElement>('[data-sel-season]');
  const selL = $<HTMLSelectElement>('[data-sel-league]');
  const selD = $<HTMLSelectElement>('[data-sel-date]');
  const prev = $<HTMLButtonElement>('[data-prev]'), next = $<HTMLButtonElement>('[data-next]');
  const roleEl = $('[data-role]'), sumEl = $('[data-summary]'), chartEl = $('[data-chart-el]'), dayEl = $('[data-day]'), status = $('[data-status]');
  const lname = (c: string) => cfg.leagues.find((l) => l.code === c)?.name ?? c;
  const cache = new Map<number, SeasonData>();
  let data: SeasonData | null = null;

  selS.innerHTML = [...cfg.seasons].sort((a, b) => b.season - a.season)
    .map((s) => `<option value="${s.season}">${esc(s.label)} · ${isFinal(s.role) ? 'prueba final' : 'validación'}</option>`).join('');
  selL.innerHTML = `<option value="all">Las cinco ligas</option>${cfg.leagues.map((l) => `<option value="${esc(l.code)}">${esc(l.name)}</option>`).join('')}`;
  const params = new URLSearchParams(location.search);
  if (cfg.seasons.some((s) => String(s.season) === params.get('t'))) selS.value = params.get('t')!;
  if ([...selL.options].some((o) => o.value === params.get('l'))) selL.value = params.get('l')!;

  async function loadSeason(): Promise<void> {
    const s = Number(selS.value);
    const ref = cfg.seasons.find((x) => x.season === s);
    if (!ref) return;
    status.textContent = `Cargando ${ref.label}…`;
    try {
      data = cache.get(s) ?? await getJson<SeasonData>(`${cfg.base}data/replay/${ref.file}`);
      cache.set(s, data);
      status.textContent = '';
    } catch {
      data = null;
      status.textContent = '';
      dayEl.innerHTML = `<div class="rounded-sm border border-dashed border-line-strong bg-surface/50 p-6"><p class="text-lg font-medium">No pude cargar ${esc(ref.file)}.</p><p class="mt-2 text-muted">Revisa tu conexión y vuelve a elegir la temporada.</p></div>`;
    }
  }

  function datesFor(): RDate[] {
    if (!data) return [];
    const l = selL.value;
    return l === 'all' ? data.dates : data.dates.filter((d) => d.leagues && d.leagues[l]);
  }

  function fillDates(keep?: string | null) {
    const ds = datesFor();
    selD.innerHTML = ds.map((d) => {
      const n = selL.value === 'all' ? d.n : d.leagues[selL.value]?.n ?? 0;
      return `<option value="${d.date}">${dateEs(d.date, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })} · ${n} partido${n === 1 ? '' : 's'}</option>`;
    }).join('');
    if (keep && ds.some((d) => d.date === keep)) selD.value = keep;
    else if (ds.length) selD.selectedIndex = ds.length - 1;
  }

  function renderSeason() {
    if (!data) return;
    const final = isFinal(data.role);
    roleEl.innerHTML = `<div class="flex flex-col gap-1 rounded-sm border ${final ? 'border-ink/80' : 'border-line-strong'} bg-raised px-4 py-3 md:flex-row md:items-baseline md:gap-4">
      <p class="eyebrow ${final ? 'text-ink' : ''}">${esc(data.label)} · ${final ? 'Prueba final' : 'Validación'}</p>
      <p class="text-sm">${final ? 'Una sola mirada: el modelo ya estaba elegido y congelado antes de abrir estas temporadas.' : 'Aquí comparé variantes y elegí el modelo, así que estas cifras son algo optimistas.'}</p></div>
      ${final && data.reserva ? `<p class="mt-3 text-sm leading-relaxed text-muted"><span class="font-medium text-ink">Reserva declarada:</span> ${esc(data.reserva)}</p>` : ''}`;
    const l = selL.value;
    const s: Summary | null = l === 'all' ? data.summary : null;
    const cum = data.cumulative[l];
    const lastIdx = cum ? cum.dates.length - 1 : -1;
    const ll = s ? s.logloss : cum ? { model: cum.model[lastIdx] ?? null, dc005: cum.dc005[lastIdx] ?? null, close: cum.close[lastIdx] ?? null, pre: null } : null;
    const n = s ? s.n : cum ? cum.n[lastIdx] ?? null : null;
    const stat = (label: string, v: string, tone: string, sub = '') => `<div class="border-t border-line-strong pt-3"><p class="flex items-center gap-2 text-sm text-muted">${tone ? `<span class="inline-block size-2.5 rounded-full ${tone}" aria-hidden="true"></span>` : ''}${label}</p><p class="num mt-2 text-[1.75rem] leading-none tracking-tight">${v}</p>${sub ? `<p class="num mt-2 text-xs text-muted">${sub}</p>` : ''}</div>`;
    sumEl.innerHTML = ll ? `<div class="grid grid-cols-2 gap-x-6 gap-y-8 md:grid-cols-4">
      ${stat('Partidos', n != null ? new Intl.NumberFormat('es-CL').format(n) : '—', '', l === 'all' ? 'las cinco ligas' : lname(l))}
      ${stat('Log-loss del modelo', fmt(ll.model, 4), 'bg-model', 'más bajo es mejor')}
      ${stat('Log-loss DC-005', fmt(ll.dc005, 4), 'bg-third', ll.model != null && ll.dc005 != null ? `modelo − DC-005 = ${fmtSigned(ll.model - ll.dc005, 4)}` : '')}
      ${stat('Log-loss del cierre', fmt(ll.close, 4), 'bg-market', ll.model != null && ll.close != null ? `modelo − cierre = ${fmtSigned(ll.model - ll.close, 4)}` : '')}
    </div>` : '<p class="text-muted">Sin resumen para esta liga en esta temporada.</p>';
  }

  function renderChart() {
    if (!data) return;
    const cum = data.cumulative[selL.value];
    if (!cum || !cum.dates.length) { charts_dispose(chartEl); chartEl.innerHTML = '<p class="flex h-full items-center justify-center text-sm text-muted">Sin curva para esta liga en esta temporada.</p>'; return; }
    const mark = cum.dates.indexOf(selD.value);
    void paint(chartEl, 'lines', {
      x: cum.dates, digits: 4, mark: mark >= 0 ? mark : null,
      series: [
        { name: 'Modelo', tone: 'model', y: cum.model },
        { name: 'DC-005', tone: 'third', y: cum.dc005, dashed: true },
        { name: 'Cierre', tone: 'market', y: cum.close },
      ],
    });
  }

  function renderDay() {
    if (!data) return;
    const d = data.dates.find((x) => x.date === selD.value);
    const ds = datesFor();
    const i = ds.findIndex((x) => x.date === selD.value);
    prev.disabled = i <= 0; next.disabled = i < 0 || i >= ds.length - 1;
    if (!d) { dayEl.innerHTML = '<p class="text-muted">No hay partidos en esa fecha para esta liga.</p>'; return; }
    const l = selL.value;
    const ms = l === 'all' ? d.matches : d.matches.filter((m) => m.league === l);
    const s = l === 'all' ? d : d.leagues[l];
    const u = new URL(location.href);
    u.search = new URLSearchParams({ t: String(data.season), l, d: d.date }).toString();
    history.replaceState(null, '', u);
    const hits = s?.hits ? `El modelo acertó el resultado más probable en ${s.hits.model} de ${s.n}; el cierre, en ${s.hits.close}.` : '';
    const head = `<div class="flex flex-col gap-2 border-b border-line-strong pb-4 md:flex-row md:items-end md:justify-between">
      <div><p class="eyebrow">Fecha de decisión</p><h3 class="mt-1 text-[1.5rem] leading-tight md:text-[1.75rem]">${dateEs(d.date, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}</h3></div>
      ${s ? `<p class="num text-sm text-muted md:text-right">log-loss ese día · <span class="text-ink">modelo ${fmt(s.logloss.model, 3)}</span> · DC-005 ${fmt(s.logloss.dc005, 3)} · cierre ${fmt(s.logloss.close, 3)}</p>` : ''}</div>
      <p class="mt-3 text-sm text-muted">${hits} Un día suelto es casi puro ruido; mira la curva de arriba.</p>`;
    const row = (m: RMatch) => {
      const res = RES[m.result] ?? null;
      const pm = p3(m.p_model), pc = p3(m.p_close);
      const [h, a] = m.score.split('-');
      const link = `${cfg.base}partido?${new URLSearchParams({ s: String(data!.season), l: m.league, d: m.date, h: m.home, a: m.away }).toString()}`;
      const who = pm && pc && res ? (pm[res] > pc[res] + 0.005 ? '<span class="text-model">el modelo le dio más</span>' : pc[res] > pm[res] + 0.005 ? '<span class="text-market">el cierre le dio más</span>' : 'casi igual') : '';
      return `<li class="grid gap-3 py-5 md:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)_minmax(0,1.1fr)] md:gap-6">
        <div>
          <p class="num text-xs text-muted">${esc(lname(m.league))} · ${dateEs(m.date, { day: 'numeric', month: 'short' })}</p>
          <p class="mt-1 grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 text-[0.95rem]"><span>${esc(m.home)}</span><span class="num">${esc(h ?? '')}</span><span>${esc(m.away)}</span><span class="num">${esc(a ?? '')}</span></p>
          <p class="mt-1 text-sm text-muted">Pasó: <span class="font-medium text-ink">${res ? RES_LABEL[res] : '—'}</span>${who ? ` · ${who}` : ''}</p>
          <a class="link mt-1 inline-flex min-h-11 items-center text-sm" href="${esc(link)}">Abrir la ficha del partido</a>
        </div>
        <div><p class="mb-1.5 flex items-center gap-2 text-xs text-muted"><span class="inline-block size-2 rounded-full bg-model" aria-hidden="true"></span>Mi modelo</p>${pm ? triBar(pm, res, 'Modelo') + triNums(pm, res) : '—'}</div>
        <div><p class="mb-1.5 flex items-center gap-2 text-xs text-muted"><span class="inline-block size-2 rounded-full bg-market" aria-hidden="true"></span>Mercado al cierre</p>${pc ? triBar(pc, res, 'Cierre') + triNums(pc, res) : '<p class="text-sm text-muted">Sin cierre.</p>'}</div>
      </li>`;
    };
    dayEl.innerHTML = head + `<ul class="divide-y divide-line">${ms.map(row).join('')}</ul>`;
  }

  async function onSeason(keepDate?: string | null) {
    await loadSeason();
    if (!data) return;
    fillDates(keepDate);
    renderSeason(); renderChart(); renderDay();
  }

  selS.addEventListener('change', () => void onSeason());
  selL.addEventListener('change', () => { const k = selD.value; fillDates(k); renderSeason(); renderChart(); renderDay(); });
  selD.addEventListener('change', () => { renderChart(); renderDay(); });
  const step = (k: number) => { const j = selD.selectedIndex + k; if (j >= 0 && j < selD.options.length) { selD.selectedIndex = j; renderChart(); renderDay(); } };
  prev.addEventListener('click', () => step(-1));
  next.addEventListener('click', () => step(1));

  await onSeason(params.get('d'));
}

// Al final: todas las constantes del módulo ya están inicializadas.
const root = document.querySelector<HTMLElement>('[data-maquina]');
const cfgEl = document.getElementById('maquina-cfg');
if (root && cfgEl) void main(root, JSON.parse(cfgEl.textContent ?? '{}') as Cfg);
