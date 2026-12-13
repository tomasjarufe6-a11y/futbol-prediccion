// Genera fixtures INVENTADOS (equipos ficticios, números aleatorios con semilla).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const dir = path.dirname(fileURLToPath(import.meta.url));
let seed = 7;
const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
const r4 = (x) => Math.round(x * 10000) / 10000;

const teams = {
  E0: ['Atlético Ficticio', 'Real Muestra', 'Sporting Ejemplo de Prueba', 'Unión Inventada', 'Deportivo Maqueta', 'Club Borrador'],
  SP1: ['Racing Simulado', 'Olímpico Falso', 'CD Hipotético', 'Juventud Ensayo'],
  D1: ['FC Plantilla', 'SV Provisorio', 'TSV Ejemplo', 'Rot-Weiß Ficticio'],
};
function probs() {
  const h = 0.25 + rnd() * 0.4, d = 0.2 + rnd() * 0.1;
  const a = Math.max(0.08, 1 - h - d);
  const s = h + d + a;
  return { h: r4(h / s), d: r4(d / s), a: r4(a / s) };
}
function jitter(p) {
  const h = Math.max(0.05, p.h + (rnd() - 0.5) * 0.08), d = Math.max(0.05, p.d + (rnd() - 0.5) * 0.04), a = Math.max(0.05, p.a + (rnd() - 0.5) * 0.08);
  const s = h + d + a;
  return { h: r4(h / s), d: r4(d / s), a: r4(a / s) };
}

const matches = [];
let k = 0;
for (const [lg, ts] of Object.entries(teams)) {
  for (let i = 0; i < ts.length; i += 2) {
    const pm = probs();
    const pk = k === 2 ? null : jitter(pm);
    matches.push({
      match_id: `FX-${lg}-${i}`, league: lg,
      kickoff_utc: new Date(Date.UTC(2026, 11, 19 + (k % 3), 12 + (k % 4) * 2, 30)).toISOString(),
      home: ts[i], away: ts[i + 1], p_model: pm, p_market: pk, market_source: pk ? 'FIXTURE (inventado)' : null,
      fair_odds: { h: r4(1 / pm.h), d: r4(1 / pm.d), a: r4(1 / pm.a) },
      lambda_home: r4(0.8 + rnd() * 1.2), lambda_away: r4(0.6 + rnd() * 1.0),
      diff: pk ? { h: r4(pm.h - pk.h), d: r4(pm.d - pk.d), a: r4(pm.a - pk.a) } : null,
    });
    k++;
  }
}
const upcoming = {
  _fixture: 'DATOS INVENTADOS para desarrollo',
  generated_utc: '2026-12-18T12:04:00Z', decision_utc: '2026-12-18T12:00:00Z',
  model_version: 'fixture-0.0', commit: '0000000fixture', dry_run: true, matches,
};

const record = [];
const all = Object.entries(teams).flatMap(([lg, ts]) => ts.map((t) => [lg, t]));
for (let w = 0; w < 10; w++) {
  for (let j = 0; j < 6; j++) {
    const [lg, home] = all[(w * 3 + j) % all.length];
    const away = teams[lg][(teams[lg].indexOf(home) + 1 + w) % teams[lg].length];
    if (away === home) continue;
    const pm = probs(); const pk = jitter(pm);
    const u = rnd(); const res = u < pk.h ? 'H' : u < pk.h + pk.d ? 'D' : 'A';
    const key = res.toLowerCase();
    const o = { h: [1, 0, 0], d: [0, 1, 0], a: [0, 0, 1] }[key];
    const rps = ((pm.h - o[0]) ** 2 + (pm.h + pm.d - o[0] - o[1]) ** 2) / 2;
    const date = new Date(Date.UTC(2026, 9, 2 + w * 4 + (j % 2))).toISOString().slice(0, 10);
    const status = w === 9 && j > 3 ? 'pending' : w === 8 && j === 5 ? 'no_result' : 'settled';
    const hg = Math.floor(rnd() * 4), ag = res === 'D' ? hg : res === 'H' ? Math.max(0, hg - 1 - Math.floor(rnd() * 2)) : hg + 1;
    record.push({
      match_id: `FX-R-${w}-${j}`, league: lg, kickoff_utc: `${date}T15:00:00+00:00`, home, away,
      decision_utc: `${date}T12:00:00+00:00`, model_version: 'fixture-0.0', commit: '0000000fixture', commit_kind: 'seal',
      commit_url: 'https://github.com/tomasjarufe6-a11y/futbol-prediccion/commit/0000000fixture', dry_run: false,
      status,
      result: status === 'settled' ? { home_goals: res === 'H' ? Math.max(hg, ag + 1) : hg, away_goals: ag, outcome: res } : null,
      p_model: pm, p_market_close: pk, close_source: 'FIXTURE',
      logloss: status === 'settled' ? r4(-Math.log(pm[key])) : null, rps: status === 'settled' ? r4(rps) : null,
      logloss_market_close: status === 'settled' ? r4(-Math.log(pk[key])) : null, rps_market_close: null,
      clv: j % 3 === 0 && status === 'settled' ? r4((rnd() - 0.48) * 0.08) : null,
    });
  }
}

const metrics = {
  _fixture: 'DATOS INVENTADOS para desarrollo',
  live: { n: record.length, logloss_model: null, logloss_market: null, rps_model: null, rps_market: null, by_date: [] },
  validation: {
    periodo: 'FIXTURE inventado',
    modelos: [
      { modelo: 'Mercado cierre (fixture)', n: 1234, logloss: 0.9711, rps: 0.1951, skill: 0, ci: null },
      { modelo: 'Modelo de prueba A', n: 1234, logloss: 0.9888, rps: 0.2011, skill: -0.0177, ci: [-0.0211, -0.0141] },
      { modelo: 'Modelo de prueba B', n: 1234, logloss: 0.9901, rps: 0.2019, skill: -0.019, ci: [-0.0229, -0.0150] },
    ],
    a3: {
      flb: [
        { casa: 'ps', momento: 'close', desde: 2012, metodo: 'multiplicative', pendiente: 1.04, ic: [1.01, 1.07] },
        { casa: 'ps', momento: 'close', desde: 2012, metodo: 'shin', pendiente: 1.01, ic: [0.98, 1.04] },
        { casa: 'avg', momento: 'pre', desde: 2012, metodo: 'multiplicative', pendiente: 1.08, ic: [1.05, 1.11] },
        { casa: 'avg', momento: 'pre', desde: 2012, metodo: 'shin', pendiente: 1.03, ic: [1.0, 1.06] },
        { casa: 'b365', momento: 'pre', desde: 2012, metodo: 'multiplicative', pendiente: 1.06, ic: [1.03, 1.09] },
        { casa: 'b365', momento: 'pre', desde: 2012, metodo: 'shin', pendiente: 1.02, ic: [0.99, 1.05] },
      ],
      pre_vs_cierre: [
        { casa: 'ps', n: 999, logloss_pre: 0.97, logloss_close: 0.968, delta: -0.002, ci: [-0.004, -0.001] },
      ],
    },
  },
  paper: {
    n_bets: 20, max_drawdown: 4.5, roi: -0.021, clv_mean: 0.004, clv_ci: [-0.011, 0.019],
    equity: Array.from({ length: 20 }, (_, i) => ({ date: `2026-10-${String(2 + i).padStart(2, '0')}`, value: r4((rnd() - 0.52) * 2 + i * 0.05), lo: -1.2 * Math.sqrt(i + 1), hi: 1.2 * Math.sqrt(i + 1) })),
  },
};
// saldo acumulado
let acc = 0;
for (const p of metrics.paper.equity) { acc += p.value; p.value = r4(acc); p.lo = r4(p.lo); p.hi = r4(p.hi); }

const experiments = [
  { numero: '001', titulo: 'Experimento de prueba: eficiencia del mercado', estado: 'abierta', resultado: 'Texto inventado para probar el diseño.' },
  { numero: '002', titulo: 'Experimento de prueba con un título bastante más largo que los demás para ver cómo envuelve', estado: 'cerrada', resultado: 'Cumple el criterio (inventado).' },
  { numero: '003', titulo: 'Experimento de prueba: no cumple', estado: 'cerrada (no cumple el criterio)', resultado: 'Resultado negativo inventado, con IC [−0,0011; +0,0002].' },
];

const w = (f, v) => fs.writeFileSync(path.join(dir, f), JSON.stringify(v, null, 2) + '\n');
w('upcoming.json', upcoming);
w('record.json', record);
w('metrics.json', metrics);
w('experiments.json', experiments);
console.log('fixtures escritos en', dir);
