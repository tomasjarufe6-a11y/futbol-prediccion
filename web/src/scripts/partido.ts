// Ficha de partido: carga en el cliente el JSON de una temporada y liga.
import { dateEs, esc, fmt, fmtSigned, getJson, p3, pct, RES, RES_LABEL, triBar, triNums, type P3 } from './ui';

interface FileRef { season: number; label: string; split: string; league: string; name: string; file: string; n: number | null }
interface Cfg { base: string; files: FileRef[]; teams: Record<string, string> }
type HdAd = { hd: number; ad: number };
interface Match {
  id: string; date: string; kickoff_utc?: string; home: string; away: string; score: [number, number] | null; result: string | null;
  p_model: P3; inputs?: Record<string, P3>; lambda?: { h: number; a: number } | null; rho?: number | null; grid?: string;
  top_scores?: [number, number, number][]; p_market_pre?: P3 | null; market_pre_usable?: boolean; p_close?: P3 | null; close_src?: string | null;
  logloss?: { model: number | null; close: number | null } | null;
  explain?: { logit: HdAd; intercept: HdAd; families: Record<string, HdAd>; combined?: Record<string, HdAd> } | null;
}
interface Family { key: string; label: string; vars?: string[] }
interface FileData {
  season: number; label: string; split: string; league: string; league_name: string;
  families: Family[]; combined?: { key: string; label: string; families: string[] }[]; inputs: Record<string, string>; matches: Match[]; note?: string | null; reserva?: string | null;
}


async function main(root: HTMLElement, cfg: Cfg) {
  const selS = root.querySelector<HTMLSelectElement>('[data-sel-season]')!;
  const selL = root.querySelector<HTMLSelectElement>('[data-sel-league]')!;
  const selM = root.querySelector<HTMLSelectElement>('[data-sel-match]')!;
  const filter = root.querySelector<HTMLInputElement>('[data-filter]')!;
  const out = root.querySelector<HTMLElement>('[data-card]')!;
  const status = root.querySelector<HTMLElement>('[data-status]')!;
  const prev = root.querySelector<HTMLButtonElement>('[data-prev]')!;
  const next = root.querySelector<HTMLButtonElement>('[data-next]')!;
  const cache = new Map<string, FileData>();
  let current: FileData | null = null;

  const seasons = [...new Set(cfg.files.map((f) => f.season))].sort((a, b) => b - a);
  selS.innerHTML = seasons.map((s) => {
    const f = cfg.files.find((x) => x.season === s)!;
    return `<option value="${s}">${esc(f.label)} · ${f.split === 'prueba_final' ? 'prueba final' : 'validación'}</option>`;
  }).join('');

  const params = new URLSearchParams(location.search);
  const wantS = Number(params.get('s')), wantL = params.get('l'), wantId = params.get('id');
  const wantD = params.get('d'), wantH = params.get('h'), wantA = params.get('a');
  if (seasons.includes(wantS)) selS.value = String(wantS);

  function fillLeagues() {
    const s = Number(selS.value);
    const ls = cfg.files.filter((f) => f.season === s).sort((a, b) => a.name.localeCompare(b.name));
    const keep = selL.value;
    selL.innerHTML = ls.map((f) => `<option value="${esc(f.league)}">${esc(f.name)}</option>`).join('');
    if (ls.some((f) => f.league === keep)) selL.value = keep;
  }
  fillLeagues();
  if (wantL && [...selL.options].some((o) => o.value === wantL)) selL.value = wantL;

  function fillMatches(keepId?: string | null) {
    if (!current) return;
    const term = filter.value.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').trim();
    const list = current.matches.filter((m) => !term || `${m.home} ${m.away}`.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').includes(term));
    selM.innerHTML = list.length
      ? list.map((m) => `<option value="${esc(m.id)}">${dateEs(m.date, { day: '2-digit', month: 'short' })} · ${esc(m.home)} ${m.score ? `${m.score[0]}-${m.score[1]}` : 'vs.'} ${esc(m.away)}</option>`).join('')
      : '<option value="">Ningún partido con ese equipo</option>';
    if (keepId && list.some((m) => m.id === keepId)) selM.value = keepId;
  }

  async function loadFile(): Promise<boolean> {
    const s = Number(selS.value), l = selL.value;
    const ref = cfg.files.find((f) => f.season === s && f.league === l);
    if (!ref) return false;
    status.textContent = `Cargando ${ref.name} ${ref.label}…`;
    out.setAttribute('aria-busy', 'true');
    try {
      let data = cache.get(ref.file);
      if (!data) { data = await getJson<FileData>(`${cfg.base}data/matches/${ref.file}`); cache.set(ref.file, data); }
      current = data;
      status.textContent = '';
      return true;
    } catch {
      current = null;
      out.innerHTML = `<div class="rounded-sm border border-dashed border-line-strong bg-surface/50 p-6"><p class="text-lg font-medium">No pude cargar ${esc(ref.file)}.</p><p class="mt-2 text-muted">Revisa tu conexión y vuelve a elegir la liga. Si el problema sigue, el archivo no se publicó.</p></div>`;
      status.textContent = '';
      return false;
    } finally { out.removeAttribute('aria-busy'); }
  }

  function show() {
    if (!current) return;
    const idx = current.matches.findIndex((m) => m.id === selM.value);
    const m = current.matches[idx];
    const opts = [...selM.options].map((o) => o.value);
    const oi = opts.indexOf(selM.value);
    prev.disabled = oi <= 0; next.disabled = oi < 0 || oi >= opts.length - 1;
    if (!m) { out.innerHTML = '<p class="text-muted">Elige un partido de la lista.</p>'; return; }
    const u = new URL(location.href);
    u.search = new URLSearchParams({ s: String(current.season), l: current.league, id: m.id }).toString();
    history.replaceState(null, '', u);
    out.innerHTML = card(current, m, cfg);
  }

  async function onSeasonOrLeague(keepId?: string | null) {
    if (await loadFile()) { fillMatches(keepId); if (!keepId) selectDefault(); show(); }
  }
  function selectDefault() {
    if (!current || !selM.options.length) return;
    selM.selectedIndex = selM.options.length - 1; // el último partido de la temporada
  }

  selS.addEventListener('change', () => { fillLeagues(); void onSeasonOrLeague(); });
  selL.addEventListener('change', () => void onSeasonOrLeague());
  selM.addEventListener('change', show);
  filter.addEventListener('input', () => { const k = selM.value; fillMatches(k); if (!selM.value || selM.value !== k) show(); });
  prev.addEventListener('click', () => { if (selM.selectedIndex > 0) { selM.selectedIndex--; show(); } });
  next.addEventListener('click', () => { if (selM.selectedIndex < selM.options.length - 1) { selM.selectedIndex++; show(); } });

  if (await loadFile()) {
    let id = wantId;
    const cur = current as FileData | null;
    if (!id && cur && wantH && wantA) {
      id = cur.matches.find((m) => m.home === wantH && m.away === wantA && (!wantD || m.date === wantD))?.id ?? null;
    }
    fillMatches(id);
    if (!id || selM.value !== id) selectDefault();
    show();
  }
}

const CLOSE_SRC: Record<string, string> = { ps: 'Pinnacle', bfe: 'Betfair Exchange', avg: 'promedio de casas' };

function teamLink(name: string, cfg: Cfg): string {
  const id = cfg.teams[name];
  return id ? `<a class="link" href="${cfg.base}equipos/${esc(id)}">${esc(name)}</a>` : esc(name);
}

function probRow(title: string, sub: string, p: P3 | null, res: 'h' | 'd' | 'a' | null, tone: string, empty: string): string {
  return `<div class="grid gap-2 py-4 sm:grid-cols-[13rem_minmax(0,1fr)] sm:gap-6">
    <div><p class="flex items-center gap-2 font-medium"><span class="inline-block size-2.5 rounded-full ${tone}" aria-hidden="true"></span>${esc(title)}</p><p class="mt-0.5 text-xs leading-snug text-muted">${sub}</p></div>
    <div class="self-center">${p ? triBar(p, res, title) + triNums(p, res) : `<p class="text-sm text-muted">${empty}</p>`}</div></div>`;
}

function contribPanel(title: string, hint: string, rows: { label: string; v: number; strong?: boolean; sub?: boolean }[], max: number, detail: string): string {
  const bar = (v: number) => {
    const w = Math.min(50, (Math.abs(v) / max) * 50);
    return `<span class="relative block h-2.5 w-full rounded-[1px] bg-surface" aria-hidden="true"><span class="absolute inset-y-[-3px] left-1/2 w-px bg-line-strong"></span><span class="absolute inset-y-0 block rounded-[1px] ${v >= 0 ? 'bg-model' : 'bg-third'}" style="${v >= 0 ? `left:50%;width:${w}%` : `right:50%;width:${w}%`}"></span></span>`;
  };
  const row = (r: { label: string; v: number; strong?: boolean; sub?: boolean }) =>
    `<li class="grid grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_4rem] items-center gap-3 py-2 ${r.strong ? 'border-t border-line-strong font-medium' : ''}"><span class="text-sm leading-snug ${r.sub ? 'pl-3 text-muted' : ''}">${esc(r.label)}</span>${bar(r.v)}<span class="num text-right text-sm">${fmtSigned(r.v, 2)}</span></li>`;
  return `<div class="rounded-sm border border-line bg-raised p-4 md:p-5"><h3 class="text-lg">${esc(title)}</h3><p class="mt-1 text-sm text-muted">${hint}</p>
    <ul class="mt-3">${rows.map(row).join('')}</ul>${detail}</div>`;
}

function card(f: FileData, m: Match, cfg: Cfg): string {
  const res = m.result ? RES[m.result] ?? null : null;
  const pre = m.market_pre_usable === false ? null : p3(m.p_market_pre);
  const close = p3(m.p_close);
  const fams = f.families ?? [];
  const label = (k: string) => fams.find((x) => x.key === k)?.label ?? k;
  const ex = m.explain;

  // ---- por qué ----
  let why = '<p class="text-muted">Este partido no trae la explicación del modelo.</p>';
  if (ex) {
    const fam = ex.families;
    const comb = ex.combined?.dixon_coles_total ?? fam.dixon_coles_total ?? null;
    const dcTot: HdAd | null = comb ?? (fam.dc005 && fam.dc006 ? { hd: fam.dc005.hd + fam.dc006.hd, ad: fam.dc005.ad + fam.dc006.ad } : null);
    const dcLabel = f.combined?.find((c) => c.key === 'dixon_coles_total')?.label ?? 'Dixon-Coles (goles + tiros)';
    const others = fams.filter((x) => !['dc005', 'dc006', 'dixon_coles_total'].includes(x.key) && fam[x.key]);
    const all = [ex.intercept, ex.logit, ...Object.values(fam), ...(dcTot ? [dcTot] : [])].flatMap((v) => [Math.abs(v.hd), Math.abs(v.ad)]);
    const max = Math.max(0.05, ...all);
    const panel = (k: 'hd' | 'ad', title: string, hint: string) => {
      const rows = [
        { label: 'Punto de partida (ventaja de local media)', v: ex.intercept[k] },
        ...(dcTot ? [{ label: dcLabel, v: dcTot[k] }] : []),
        ...others.map((x) => ({ label: x.label, v: fam[x.key]![k] })),
        { label: 'Total', v: ex.logit[k], strong: true },
      ];
      const detail = fam.dc005 && fam.dc006
        ? `<details class="group mt-3 border-t border-line pt-2"><summary class="inline-flex min-h-11 cursor-pointer items-center gap-2 text-sm text-muted hover:text-ink"><span class="inline-block transition-transform group-open:rotate-90" aria-hidden="true">›</span> Ver Dixon-Coles separado en sus dos versiones</summary>
            <ul class="mt-1">${[{ label: label('dc005'), v: fam.dc005[k], sub: true }, { label: label('dc006'), v: fam.dc006[k], sub: true }].map((r) => `<li class="grid grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_4rem] items-center gap-3 py-2"><span class="pl-3 text-sm leading-snug text-muted">${esc(r.label)}</span><span class="relative block h-2.5 w-full rounded-[1px] bg-surface" aria-hidden="true"><span class="absolute inset-y-[-3px] left-1/2 w-px bg-line-strong"></span><span class="absolute inset-y-0 block rounded-[1px] ${r.v >= 0 ? 'bg-model' : 'bg-third'} opacity-70" style="${r.v >= 0 ? `left:50%;width:${Math.min(50, (Math.abs(r.v) / max) * 50)}%` : `right:50%;width:${Math.min(50, (Math.abs(r.v) / max) * 50)}%`}"></span></span><span class="num text-right text-sm">${fmtSigned(r.v, 2)}</span></li>`).join('')}</ul>
            <p class="mt-2 text-xs leading-relaxed text-muted">Estas dos se compensan casi siempre: una empuja hacia un lado y la otra hacia el contrario. Por eso arriba muestro su suma.</p></details>`
        : '';
      return contribPanel(title, hint, rows, max, detail);
    };
    const note = `${f.note ?? 'DC-005 y DC con tiros están muy correlacionados: sus contribuciones individuales se compensan; mirar la combinada.'} Por eso muestro su suma y dejo las dos por separado en un desplegable. La contribución de una familia no es "su opinión", sino cuánto mueve el resultado dada la presencia de las demás.`;
    why = `<div class="grid gap-4 lg:grid-cols-2">
      ${panel('hd', `${m.home} gana vs. empate`, 'Verde empuja hacia la victoria local; naranjo, hacia el empate.')}
      ${panel('ad', `${m.away} gana vs. empate`, 'Verde empuja hacia la victoria visitante; naranjo, hacia el empate.')}
    </div>
    <p class="mt-4 max-w-[78ch] rounded-sm border-l-2 border-warn bg-warn-soft px-4 py-3 text-sm leading-relaxed text-ink"><span class="font-medium">Ojo al leer esto.</span> ${esc(note)}</p>
    <p class="mt-3 max-w-[78ch] text-xs leading-relaxed text-muted">Unidades: log-razón de probabilidades frente al empate. El total pasa por un softmax para dar las probabilidades del modelo.</p>`;
  }

  // ---- marcadores ----
  const ts = m.top_scores ?? [];
  const tsMax = Math.max(0.01, ...ts.map((t) => t[2]));
  const scores = ts.length ? `<ol class="space-y-1.5">${ts.map(([h, a, p]) => {
    const hit = m.score && m.score[0] === h && m.score[1] === a;
    return `<li class="grid grid-cols-[3.5rem_minmax(0,1fr)_3.5rem] items-center gap-3 ${hit ? 'font-semibold' : ''}"><span class="num text-lg">${h}-${a}</span><span class="block h-2 rounded-[1px] ${hit ? 'bg-accent' : 'bg-seg-2'}" style="width:${((p / tsMax) * 100).toFixed(1)}%"></span><span class="num text-right text-sm">${pct(p, 1)}</span></li>`;
  }).join('')}</ol>
    <p class="mt-3 text-sm text-muted">${m.score ? (ts.some((t) => t[0] === m.score![0] && t[1] === m.score![1]) ? `El marcador real (${m.score[0]}-${m.score[1]}) está marcado en verde.` : `El marcador real (${m.score[0]}-${m.score[1]}) no estaba entre los seis más probables.`) : ''} Grilla ${m.grid === 'poisson_aprox' ? 'aproximada (Poisson independiente)' : 'exacta de Dixon-Coles'}${m.lambda ? `, con ${fmt(m.lambda.h, 2)} goles esperados del local y ${fmt(m.lambda.a, 2)} de la visita` : ''}.</p>` : '<p class="text-muted">Sin grilla de marcadores para este partido.</p>';

  // ---- insumos ----
  const inputs = m.inputs ? Object.entries(m.inputs) : [];
  const inputsTable = inputs.length ? `<details class="group mt-6 border-t border-line pt-2"><summary class="inline-flex min-h-11 cursor-pointer items-center gap-2 text-sm text-muted hover:text-ink"><span class="inline-block transition-transform group-open:rotate-90" aria-hidden="true">›</span> Ver lo que dijo cada uno de los cuatro modelos que combino</summary>
    <div class="mt-2 overflow-x-auto"><table class="data-table"><thead><tr><th>Modelo</th><th class="r">Local</th><th class="r">Empate</th><th class="r">Visita</th></tr></thead><tbody>${inputs.map(([k, p]) => `<tr><td>${esc(label(k) || f.inputs[k] || k)}</td><td class="r num">${pct(p.h, 1)}</td><td class="r num">${pct(p.d, 1)}</td><td class="r num">${pct(p.a, 1)}</td></tr>`).join('')}</tbody></table></div></details>` : '';

  const ll = m.logloss;
  const llLine = ll && ll.model != null && ll.close != null
    ? `<p class="mt-3 text-sm text-muted"><a class="link" href="${cfg.base}glosario#log-loss">Log-loss</a> de este partido: modelo <span class="num text-ink">${fmt(ll.model, 3)}</span>, cierre <span class="num text-ink">${fmt(ll.close, 3)}</span>. ${ll.model < ll.close ? 'Aquí el modelo le dio más probabilidad que el cierre a lo que pasó.' : ll.model > ll.close ? 'Aquí el cierre le dio más probabilidad que el modelo a lo que pasó.' : 'Empate exacto.'} Un partido suelto no dice nada; lo que vale es el promedio de miles.</p>` : '';

  const reserva = f.reserva && f.split === 'prueba_final'
    ? `<p class="mt-6 max-w-[78ch] text-sm leading-relaxed text-muted"><span class="font-medium text-ink">Reserva declarada:</span> ${esc(f.reserva)}</p>` : '';

  const scoreTxt = m.score ? `${m.score[0]} – ${m.score[1]}` : 'sin resultado';
  return `
  <article aria-label="Ficha del partido">
    <header class="border-b border-line-strong pb-6">
      <p class="eyebrow">${esc(f.league_name)} · ${esc(f.label)} · ${dateEs(m.date, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })} · ${f.split === 'prueba_final' ? 'prueba final' : 'validación'}</p>
      <div class="mt-3 grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-baseline gap-3 md:gap-6">
        <h2 class="text-[1.5rem] leading-tight md:text-[2.25rem]">${teamLink(m.home, cfg)}</h2>
        <p class="num text-[1.75rem] leading-none md:text-[2.75rem]" aria-label="Resultado">${scoreTxt}</p>
        <h2 class="text-right text-[1.5rem] leading-tight md:text-[2.25rem]">${teamLink(m.away, cfg)}</h2>
      </div>
      ${res ? `<p class="mt-2 text-sm text-muted">Resultado: <span class="font-medium text-ink">${RES_LABEL[res]}</span>. La rayita verde bajo cada barra marca lo que pasó.</p>` : ''}
    </header>

    <section class="mt-8" aria-labelledby="pf-prob"><h3 id="pf-prob" class="text-xl">Probabilidades: modelo, mercado antes y mercado al cierre</h3>
      <div class="mt-2 divide-y divide-line">
        ${probRow('Mi modelo', 'Fijado el día de la decisión, solo con partidos anteriores.', m.p_model, res, 'bg-model', '')}
        ${probRow('Mercado pre', 'Promedio de casas sin margen, tomado unas 6 h después de la decisión del modelo.', pre, res, 'bg-seg-2', 'Sin cuota pre utilizable para este partido.')}
        ${probRow('Mercado al cierre', `Justo antes del partido, sin margen (${esc(CLOSE_SRC[m.close_src ?? ''] ?? m.close_src ?? 'fuente no indicada')}). La vara más difícil.`, close, res, 'bg-market', 'Sin cierre para este partido.')}
      </div>${llLine}
    </section>

    <section class="mt-12 max-w-[40rem]" aria-labelledby="pf-scores"><h3 id="pf-scores" class="text-xl">Los seis marcadores más probables</h3><div class="mt-4">${scores}</div></section>
    <section class="mt-12" aria-labelledby="pf-why"><h3 id="pf-why" class="text-xl">Por qué el modelo dice lo que dice</h3><p class="mt-1 mb-4 text-sm text-muted">Cuánto empujó cada familia de variables, en las dos comparaciones que usa el modelo.</p>${why}</section>
    ${inputsTable}${reserva}
  </article>`;
}

// Al final: todas las constantes del módulo ya están inicializadas.
const root = document.querySelector<HTMLElement>('[data-partido]');
const cfgEl = document.getElementById('partido-cfg');
if (root && cfgEl) void main(root, JSON.parse(cfgEl.textContent ?? '{}') as Cfg);
