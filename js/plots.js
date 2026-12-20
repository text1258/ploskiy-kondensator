// Графики: C̄(1/d̄) для опыта 1 и C̄(x̄) для опыта 2 — точки из журнала и прямая метода парных точек.
import { rows } from './records.js';

const W = 560, H = 340, M = { l: 64, r: 16, t: 28, b: 48 };
const fmt = (v, d) => v.toFixed(d).replace('.', ',');

function niceTicks(lo, hi, n = 6) {
  const span = hi - lo || Math.abs(hi) || 1;
  const raw = span / n;
  const p = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw);
  const t0 = Math.ceil(lo / step) * step;
  const out = [];
  for (let v = t0; v <= hi + step * 1e-6; v += step) out.push(+v.toFixed(10));
  return { ticks: out, dec: Math.max(0, -Math.floor(Math.log10(step) + 1e-9)) };
}

function chart({ title, xLabel, yLabel, pts, line, color }) {
  if (pts.length < 2) return `<div><h3>${title}</h3><p class="note">Нужно хотя бы 2 записанные точки.</p></div>`;
  const xs = pts.map((p) => p.X), ys = pts.map((p) => p.Y);
  let x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const px = (x1 - x0) * 0.06 || 1, py = (y1 - y0) * 0.08 || 1;
  x0 -= px; x1 += px; y0 -= py; y1 += py;
  const sx = (x) => M.l + ((x - x0) / (x1 - x0)) * (W - M.l - M.r);
  const sy = (y) => H - M.b - ((y - y0) / (y1 - y0)) * (H - M.t - M.b);
  const tx = niceTicks(x0, x1), ty = niceTicks(y0, y1);
  const grid = [
    ...tx.ticks.map((v) => `<line x1="${sx(v)}" x2="${sx(v)}" y1="${M.t}" y2="${H - M.b}" stroke="var(--line)" stroke-width="1"/>
      <text x="${sx(v)}" y="${H - M.b + 18}" text-anchor="middle">${fmt(v, tx.dec)}</text>`),
    ...ty.ticks.map((v) => `<line x1="${M.l}" x2="${W - M.r}" y1="${sy(v)}" y2="${sy(v)}" stroke="var(--line)" stroke-width="1"/>
      <text x="${M.l - 8}" y="${sy(v) + 4}" text-anchor="end">${fmt(v, ty.dec)}</text>`),
  ].join('');
  let lineSvg = '';
  if (line) {
    const f = (x) => line.k * x + line.b;
    lineSvg = `<line x1="${sx(x0)}" y1="${sy(f(x0))}" x2="${sx(x1)}" y2="${sy(f(x1))}" stroke="${color}" stroke-width="2" opacity="0.85"/>`;
  }
  const dots = pts.map((p) => `<circle cx="${sx(p.X)}" cy="${sy(p.Y)}" r="4.5" fill="${p.full ? color : 'none'}" stroke="${color}" stroke-width="1.6"><title>${fmt(p.X, 3)}; ${fmt(p.Y, 2)}</title></circle>`).join('');
  const clip = `clip-${Math.random().toString(36).slice(2)}`;
  return `<div><h3>${title}</h3>
    <svg class="plot" viewBox="0 0 ${W} ${H}" role="img" aria-label="${title}">
      <defs><clipPath id="${clip}"><rect x="${M.l}" y="${M.t}" width="${W - M.l - M.r}" height="${H - M.t - M.b}"/></clipPath></defs>
      ${grid}
      <rect x="${M.l}" y="${M.t}" width="${W - M.l - M.r}" height="${H - M.t - M.b}" fill="none" stroke="var(--mute)" stroke-width="1"/>
      <g clip-path="url(#${clip})">${lineSvg}</g>${dots}
      <text x="${(M.l + W - M.r) / 2}" y="${H - 10}" text-anchor="middle">${xLabel}</text>
      <text transform="translate(16 ${(M.t + H - M.b) / 2}) rotate(-90)" text-anchor="middle">${yLabel}</text>
    </svg>
    ${line ? `<p class="res">Прямая: C = k̄·${line.sym} + C<sub>0</sub>; k̄ = ${line.kText}, C<sub>0</sub> = ${fmt(line.b, 2)} пФ</p>` : ''}</div>`;
}

// Средние по строкам таблицы; строка с одним ходом — по одному значению (полая точка).
function points(exp, toX) {
  return rows(exp).filter((r) => r.f || r.b).map((r) => {
    const both = r.f && r.b;
    const pos = both ? (r.f.pos + r.b.pos) / 2 : (r.f || r.b).pos;
    const C = both ? (r.f.C + r.b.C) / 2 : (r.f || r.b).C;
    return { X: toX(pos), Y: C, full: !!both };
  }).filter((p) => isFinite(p.X) && isFinite(p.Y));
}

export function renderPlots(el, journal, R) {
  if (!el) return;
  const p1 = points(journal.exp1, (d) => (d > 0 ? 1 / d : NaN));                // 1/d̄, мм⁻¹
  const p2 = points(journal.exp2, (x) => x);                                      // x̄, мм
  const l1 = R.exp1 && { k: R.exp1.kMean * 1e15, b: R.exp1.b0 * 1e12, sym: '(1/d̄)', kText: `${fmt(R.exp1.kMean * 1e12, 4)} пФ·м` };
  const l2 = R.exp2 && { k: R.exp2.kMean * 1e9, b: R.exp2.b0 * 1e12, sym: 'x̄', kText: `${fmt(R.exp2.kMean * 1e9, 4)} пФ/мм` };
  el.innerHTML = [
    chart({ title: 'Опыт 1: C̄(1/d̄)', xLabel: '1/d̄, мм⁻¹', yLabel: 'C̄, пФ', pts: p1, line: l1, color: 'var(--acc)' }),
    chart({ title: 'Опыт 2: C̄(x̄)', xLabel: 'x̄, мм', yLabel: 'C̄, пФ', pts: p2, line: l2, color: 'var(--acc2)' }),
  ].join('');
}
