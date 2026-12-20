// Журнал измерений: хранение, сопоставление прямого и обратного хода, проверочный расчёт, CSV.
import { EPS0 } from './physics.js';

const KEY = 'ploskiy-kondensator.journal.v1';

export function emptyJournal() {
  return {
    exp1: { fwd: [], bwd: [], x: null },  // записи: { pos, C } — pos = d (опыт 1) или x (опыт 2), мм; C, пФ
    exp2: { fwd: [], bwd: [], d: null },
  };
}

export function loadJournal() {
  try {
    const j = JSON.parse(localStorage.getItem(KEY));
    if (j && j.exp1 && j.exp2) return j;
  } catch (e) { /* пусто */ }
  return emptyJournal();
}

export function saveJournal(j) {
  try { localStorage.setItem(KEY, JSON.stringify(j)); } catch (e) { /* без хранилища */ }
}

// Строки таблицы: прямой ход идёт сверху вниз, обратный — снизу вверх.
export function rows(exp) {
  const n = Math.max(exp.fwd.length, exp.bwd.length);
  const out = [];
  for (let i = 0; i < n; i++) {
    const f = exp.fwd[i] || null;
    const bIdx = exp.fwd.length - 1 - i;
    const b = bIdx >= 0 ? exp.bwd[bIdx] || null : exp.bwd[i] || null;
    out.push({ f, b });
  }
  return out;
}

// Доверительные вероятности и коэффициенты Стьюдента t(α, n) — методичка, Приложение 1, табл. 2.
export const ALPHAS = [0.68, 0.90, 0.95, 0.99, 0.999];
const T_TABLE = {
  2: [2.0, 6.3, 12.7, 63.7, 636.6], 3: [1.4, 2.9, 4.3, 9.9, 31.6], 4: [1.3, 2.4, 3.2, 5.8, 12.9],
  5: [1.2, 2.1, 2.8, 4.6, 8.6], 6: [1.2, 2.0, 2.6, 4.0, 6.9], 7: [1.1, 1.9, 2.4, 3.7, 6.0],
  8: [1.1, 1.9, 2.4, 3.5, 5.4], 9: [1.1, 1.9, 2.3, 3.4, 5.0], 10: [1.1, 1.8, 2.3, 3.3, 4.8],
  15: [1.1, 1.8, 2.1, 3.0, 4.1], 20: [1.1, 1.7, 2.1, 2.9, 3.9], 30: [1.1, 1.7, 2.0, 2.8, 3.7],
  50: [1.1, 1.7, 2.0, 2.7, 3.5], 100: [1.0, 1.7, 2.0, 2.6, 3.4],
};
// Нормальное распределение (табл. 1): Δ = ε·σ — для приборных погрешностей.
const EPS_NORMAL = [1.0, 1.65, 2.0, 2.6, 3.3];
const alphaIdx = (alpha) => Math.max(0, ALPHAS.indexOf(alpha));
export function student(alpha, n) {
  if (n <= 1) return NaN;
  const ns = Object.keys(T_TABLE).map(Number).filter((k) => k <= n);
  return T_TABLE[Math.max(...ns)][alphaIdx(alpha)]; // между строками таблицы — ближайшая меньшая n (с запасом)
}
export const epsNormal = (alpha) => EPS_NORMAL[alphaIdx(alpha)];

function pairs(points, slopeFn, alpha) {
  const n = points.length - (points.length % 2);
  const half = n / 2;
  const ks = [];
  for (let i = 0; i < half; i++) ks.push({ i: i + 1, j: i + 1 + half, k: slopeFn(points[i], points[i + half]) });
  const kMean = ks.reduce((s, p) => s + p.k, 0) / ks.length;
  const sum2 = ks.reduce((s, p) => s + (p.k - kMean) ** 2, 0);
  const sigma = ks.length > 1 ? Math.sqrt(sum2 / (ks.length * (ks.length - 1))) : NaN;
  const t = student(alpha, ks.length);
  return { ks, kMean, sigma, t, dkRand: t * sigma };
}

function fullRows(exp) {
  return rows(exp).filter((r) => r.f && r.b).map((r) => ({
    pos: (r.f.pos + r.b.pos) / 2,
    C: (r.f.C + r.b.C) / 2,
  }));
}

// Паспортные пределы и приборные погрешности (Δприб = Δпред / 3, по методичке).
export const INSTR = {
  dSidePred: 0.05,   // мм — стороны пластин a, b (лист у установки)
  dGaugePred: 0.03,  // мм — штангенрейсмас ШРЦ-200-0,01
};

// Погрешность по пункту 10: случайная (t·σ) + приборная (масштаб LCR-метра) → Δk; затем δε0 по степенной формуле.
// Приборные погрешности (σ = Δпред/3) приводятся к выбранной α множителем ε(α) из табл. 1.
function withErrors(r, eps0, relParts, dCpred, alpha) {
  const e = epsNormal(alpha);
  const dkInstr = Math.abs(r.kMean) * e * dCpred / 3;
  const dk = Math.hypot(r.dkRand, dkInstr);
  const delta = Math.sqrt((dk / r.kMean) ** 2 + relParts.reduce((s, v) => s + (e * v) ** 2, 0));
  const dEps = Math.abs(eps0) * delta;
  const diff = Math.abs(eps0 - EPS0);
  return { ...r, eps0, dkInstr, dk, delta, dEps, alpha, dev: (eps0 - EPS0) / EPS0, inside: diff <= dEps, nDelta: diff / dEps };
}

// Свободный член прямой C = k·X + b по точкам (для графиков).
const intercept = (pts, key, k) => pts.reduce((s, p) => s + (p.C - k * p[key]), 0) / pts.length;

/** Опыт 1: метод парных точек по C(1/d). aMm, bMm — стороны пластин; dCpred — относительный предел LCR-метра. */
export function checkExp1(exp, aMm, bMm, dCpred = 0.02, alpha = 0.68) {
  const pts = fullRows(exp).map((p) => ({ inv: 1 / (p.pos * 1e-3), C: p.C * 1e-12 }));
  if (pts.length < 4) return null;
  const r = pairs(pts, (p, q) => (p.C - q.C) / (p.inv - q.inv), alpha);
  const eps0 = r.kMean / (aMm * 1e-3 * bMm * 1e-3);
  const da = INSTR.dSidePred / 3;
  return { ...withErrors(r, eps0, [da / aMm, da / bMm], dCpred, alpha), n: pts.length, b0: intercept(pts, 'inv', r.kMean) };
}

/** Опыт 2: метод парных точек по C(x); d — зазор над Таблицей 2. */
export function checkExp2(exp, aMm, dCpred = 0.02, alpha = 0.68) {
  const pts = fullRows(exp).map((p) => ({ x: p.pos * 1e-3, C: p.C * 1e-12 }));
  if (pts.length < 4 || exp.d == null || exp.d <= 0) return null;
  const r = pairs(pts, (p, q) => (p.C - q.C) / (p.x - q.x), alpha);
  const eps0 = (r.kMean * exp.d * 1e-3) / (aMm * 1e-3);
  const da = INSTR.dSidePred / 3, dd = INSTR.dGaugePred / 3;
  return { ...withErrors(r, eps0, [da / aMm, dd / exp.d], dCpred, alpha), n: pts.length, b0: intercept(pts, 'x', r.kMean) };
}

// Округление по правилам методички: погрешность — 2 значащие цифры, результат — до того же разряда.
export function roundPair(value, err) {
  if (!(err > 0)) return { v: String(value), e: '' };
  const p = Math.floor(Math.log10(err)) - 1;
  const dec = Math.max(0, -p);
  const f = (x) => (Math.round(x / 10 ** p) * 10 ** p).toFixed(dec).replace('.', ',');
  return { v: f(value), e: f(err) };
}

const num = (v, digits = 2) => (v == null || Number.isNaN(v) ? '' : v.toFixed(digits).replace('.', ','));

export function toCsv(j, results = {}) {
  const lines = [];
  lines.push('Таблица 1. Зависимость ёмкости от зазора' + (j.exp1.x != null ? `; x = ${num(j.exp1.x)} мм` : ''));
  lines.push('№;d\u2032, мм;C\u2032, пФ;d\u2033, мм;C\u2033, пФ');
  rows(j.exp1).forEach((r, i) => lines.push([i + 1, num(r.f?.pos), num(r.f?.C), num(r.b?.pos), num(r.b?.C)].join(';')));
  lines.push('');
  lines.push('Таблица 2. Зависимость ёмкости от длины перекрытия' + (j.exp2.d != null ? `; d = ${num(j.exp2.d)} мм` : ''));
  lines.push('№;x\u2032, мм;C\u2032, пФ;x\u2033, мм;C\u2033, пФ');
  rows(j.exp2).forEach((r, i) => lines.push([i + 1, num(r.f?.pos), num(r.f?.C), num(r.b?.pos), num(r.b?.C)].join(';')));
  const res = [['Опыт 1', results.exp1], ['Опыт 2', results.exp2]].filter(([, r]) => r);
  if (res.length) {
    lines.push('');
    lines.push(`Результат (метод парных точек, \u03b1 = ${num(res[0][1].alpha, res[0][1].alpha === 0.999 ? 3 : 2)});\u03b5\u2080, 10\u207b\u00b9\u00b2 Ф/м;\u0394\u03b5\u2080, 10\u207b\u00b9\u00b2 Ф/м;\u03b4, %;Табличное значение в интервале`);
    for (const [name, r] of res) {
      const rp = roundPair(r.eps0 * 1e12, r.dEps * 1e12);
      lines.push([name, rp.v, rp.e, num(r.delta * 100, 1), r.inside ? 'да' : 'нет'].join(';'));
    }
    lines.push(`\u03b5\u2080 табл. (CODATA 2022);${num(EPS0 * 1e12, 4)}`);
  }
  return '\ufeff' + lines.join('\r\n');
}
