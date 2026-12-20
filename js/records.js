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

// Коэффициент Стьюдента t(0,68; n) по методичке (Приложение 1, табл. 2).
export function student068(n) {
  const t = { 2: 2.0, 3: 1.4, 4: 1.3, 5: 1.2, 6: 1.2 };
  if (n <= 1) return NaN;
  if (t[n]) return t[n];
  return n >= 100 ? 1.0 : 1.1;
}

function pairs(points, slopeFn) {
  const n = points.length - (points.length % 2);
  const half = n / 2;
  const ks = [];
  for (let i = 0; i < half; i++) ks.push({ i: i + 1, j: i + 1 + half, k: slopeFn(points[i], points[i + half]) });
  const kMean = ks.reduce((s, p) => s + p.k, 0) / ks.length;
  const sum2 = ks.reduce((s, p) => s + (p.k - kMean) ** 2, 0);
  const sigma = ks.length > 1 ? Math.sqrt(sum2 / (ks.length * (ks.length - 1))) : NaN;
  const t = student068(ks.length);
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
function withErrors(r, eps0, relParts, dCpred) {
  const dkInstr = Math.abs(r.kMean) * dCpred / 3;
  const dk = Math.hypot(r.dkRand, dkInstr);
  const delta = Math.sqrt((dk / r.kMean) ** 2 + relParts.reduce((s, v) => s + v * v, 0));
  const dEps = Math.abs(eps0) * delta;
  const diff = Math.abs(eps0 - EPS0);
  return { ...r, eps0, dkInstr, dk, delta, dEps, dev: (eps0 - EPS0) / EPS0, inside: diff <= dEps, nDelta: diff / dEps };
}

/** Опыт 1: метод парных точек по C(1/d). aMm, bMm — стороны пластин; dCpred — относительный предел LCR-метра. */
export function checkExp1(exp, aMm, bMm, dCpred = 0.02) {
  const pts = fullRows(exp).map((p) => ({ inv: 1 / (p.pos * 1e-3), C: p.C * 1e-12 }));
  if (pts.length < 4) return null;
  const r = pairs(pts, (p, q) => (p.C - q.C) / (p.inv - q.inv));
  const eps0 = r.kMean / (aMm * 1e-3 * bMm * 1e-3);
  const da = INSTR.dSidePred / 3;
  return { ...withErrors(r, eps0, [da / aMm, da / bMm], dCpred), n: pts.length };
}

/** Опыт 2: метод парных точек по C(x); d — зазор над Таблицей 2. */
export function checkExp2(exp, aMm, dCpred = 0.02) {
  const pts = fullRows(exp).map((p) => ({ x: p.pos * 1e-3, C: p.C * 1e-12 }));
  if (pts.length < 4 || exp.d == null || exp.d <= 0) return null;
  const r = pairs(pts, (p, q) => (p.C - q.C) / (p.x - q.x));
  const eps0 = (r.kMean * exp.d * 1e-3) / (aMm * 1e-3);
  const da = INSTR.dSidePred / 3, dd = INSTR.dGaugePred / 3;
  return { ...withErrors(r, eps0, [da / aMm, dd / exp.d], dCpred), n: pts.length };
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
    lines.push('Результат (метод парных точек, \u03b1 = 0,68);\u03b5\u2080, 10\u207b\u00b9\u00b2 Ф/м;\u0394\u03b5\u2080, 10\u207b\u00b9\u00b2 Ф/м;\u03b4, %;Табличное значение в интервале');
    for (const [name, r] of res) {
      const rp = roundPair(r.eps0 * 1e12, r.dEps * 1e12);
      lines.push([name, rp.v, rp.e, num(r.delta * 100, 1), r.inside ? 'да' : 'нет'].join(';'));
    }
    lines.push(`\u03b5\u2080 табл. (CODATA 2022);${num(EPS0 * 1e12, 4)}`);
  }
  return '\ufeff' + lines.join('\r\n');
}
