import { createScene } from './scene.js';
import {
  PLATE_MATERIALS, MEDIA, DIELECTRICS, LCR_FREQS, EPS0,
  capacitance, lcrReading, gaugeReading, makeLcrUnit,
} from './physics.js';
import { loadJournal, saveJournal, emptyJournal, rows, checkExp1, checkExp2, toCsv, roundPair, INSTR, ALPHAS } from './records.js';
import { renderPlots } from './plots.js';

const $ = (id) => document.getElementById(id);
const D_MAX = 50;

const st = {
  d: 0, x: 150,
  a: 150, b: 150,
  matU: 'd16t', matL: 'd16t',
  medium: 'air', slab: 'none', t: 1, epsCustom: 4,
  C0: 8, gapErr: 0, edge: false, real: true,
  alpha: 0.68,
  freq: 100000,
  hg: { on: false, zero: 0 },
  cal: { on: false, zero: 0 },
  lcr: { on: false, unit: makeLcrUnit(), last: { text: '', value: NaN } },
};
let journal = loadJournal();
if (journal.lcrUnit) st.lcr.unit = journal.lcrUnit; else journal.lcrUnit = st.lcr.unit; // экземпляр прибора хранится с журналом
let sim;

// ---------- Инициализация списков ----------
function fillSelect(sel, entries, value) {
  sel.innerHTML = entries.map(([k, v]) => `<option value="${k}">${v}</option>`).join('');
  sel.value = value;
}
fillSelect($('pMatU'), Object.entries(PLATE_MATERIALS).map(([k, m]) => [k, m.name]), st.matU);
fillSelect($('pMatL'), Object.entries(PLATE_MATERIALS).map(([k, m]) => [k, m.name]), st.matL);
fillSelect($('pMedium'), Object.entries(MEDIA).map(([k, m]) => [k, `${m.name} (εr = ${m.eps})`]), st.medium);
fillSelect($('pSlab'), [['none', 'нет'], ...Object.entries(DIELECTRICS).map(([k, m]) => [k, k === 'custom' ? m.name : `${m.name} (εr ≈ ${m.eps})`])], st.slab);

// ---------- Физика и приборы ----------
const dMin = () => (st.slab !== 'none' ? st.t : 0);
const slabEps = () => (st.slab === 'custom' ? st.epsCustom : st.slab !== 'none' ? DIELECTRICS[st.slab].eps : 1);

const trueC = () => trueCAt(st.d, st.x);
function trueCAt(dMm, xMm) {
  return capacitance({
    a: st.a * 1e-3,
    x: Math.min(xMm, st.b) * 1e-3,
    d: (Math.max(dMm, dMin()) + st.gapErr) * 1e-3,
    t: st.slab !== 'none' ? st.t * 1e-3 : 0,
    epsSlab: slabEps(),
    epsMedium: MEDIA[st.medium].eps,
    C0: st.C0 * 1e-12,
    edge: st.edge,
  });
}

function sampleLcr() {
  if (!st.lcr.on) { st.lcr.last = { text: '', value: NaN }; return; }
  st.lcr.last = lcrReading(trueC(), { freq: st.freq, realistic: st.real, unit: st.lcr.unit });
}

const hgRead = () => (st.hg.on ? gaugeReading(st.d, st.hg.zero) : null);
const calRead = () => (st.cal.on ? gaugeReading(st.x, st.cal.zero) : null);

function renderInstruments() {
  const h = hgRead(), c = calRead();
  const L = st.lcr;
  setRo('roHeight', h ? h.text : '—', !!h);
  setRo('roCaliper', c ? c.text : '—', !!c);
  setRo('roLcr', L.on ? L.last.text || '…' : '—', L.on);
  if (!sim) return;
  sim.displays.height.drawGauge({ on: !!h, text: h ? h.text : '' });
  sim.displays.caliper.drawGauge({ on: !!c, text: c ? c.text : '' });
  sim.displays.lcr.drawLcr({ on: L.on, text: L.last.text || '----', freqLabel: LCR_FREQS[st.freq].label });
}
function setRo(id, text, on) {
  const el = $(id);
  el.textContent = text;
  el.classList.toggle('off', !on);
}

// ---------- Движение ----------
function setD(v) {
  st.d = Math.min(D_MAX, Math.max(dMin(), Math.round(v * 100) / 100));
  $('dSlider').value = Math.min(st.d, 20);
  sim?.setD(st.d);
  renderInstruments();
}
function setX(v) {
  st.x = Math.min(st.b, Math.max(0, Math.round(v * 100) / 100));
  $('xSlider').value = st.x;
  sim?.setX(st.x);
  renderInstruments();
}

$('dSlider').addEventListener('input', (e) => setD(parseFloat(e.target.value)));
$('xSlider').addEventListener('input', (e) => setX(parseFloat(e.target.value)));
document.querySelectorAll('.steps').forEach((g) => g.addEventListener('click', (e) => {
  const step = parseFloat(e.target.dataset.step);
  if (Number.isNaN(step)) return;
  if (g.dataset.target === 'd') setD(st.d + step); else setX(st.x + step);
}));

document.addEventListener('keydown', (e) => {
  if (e.target.closest('input, select, textarea')) return;
  const fine = e.shiftKey;
  const map = {
    ArrowUp: () => setD(st.d + (fine ? 0.01 : 0.1)),
    ArrowDown: () => setD(st.d - (fine ? 0.01 : 0.1)),
    ArrowRight: () => setX(st.x + (fine ? 0.1 : 1)),
    ArrowLeft: () => setX(st.x - (fine ? 0.1 : 1)),
    Enter: () => record(),
  };
  if (map[e.key]) { e.preventDefault(); map[e.key](); }
});

// ---------- Приборы: питание, ZERO, частота ----------
const randomReading = () => Math.round((Math.random() * 120 - 30) * 100) / 100;
function togglePower(key, btn, pos) {
  const inst = st[key];
  inst.on = !inst.on;
  if (inst.on && key !== 'lcr') inst.zero = pos() - randomReading(); // после включения ноль сбит
  btn.classList.toggle('on', inst.on);
  btn.textContent = inst.on ? 'Выкл' : 'Вкл';
  if (key === 'lcr') sampleLcr();
  renderInstruments();
}
$('hgPower').addEventListener('click', (e) => togglePower('hg', e.currentTarget, () => st.d));
$('calPower').addEventListener('click', (e) => togglePower('cal', e.currentTarget, () => st.x));
$('lcrPower').addEventListener('click', (e) => togglePower('lcr', e.currentTarget));
$('hgZero').addEventListener('click', () => { if (st.hg.on) { st.hg.zero = st.d; renderInstruments(); } });
$('calZero').addEventListener('click', () => { if (st.cal.on) { st.cal.zero = st.x; renderInstruments(); } });
$('lcrFreq').addEventListener('change', (e) => { st.freq = +e.target.value; sampleLcr(); renderInstruments(); renderCheck(); });

// LCR-метр в режиме Slow обновляет показания ~2 раза в секунду.
setInterval(() => { if (st.lcr.on) { sampleLcr(); renderInstruments(); } }, 480);

// ---------- Параметры ----------
function applyParams() {
  st.a = clampNum($('pA'), 50, 200, 150);
  st.b = clampNum($('pB'), 50, 200, 150);
  st.matU = $('pMatU').value;
  st.matL = $('pMatL').value;
  st.medium = $('pMedium').value;
  st.slab = $('pSlab').value;
  st.t = clampNum($('pT'), 0.1, 20, 1);
  st.epsCustom = clampNum($('pEpsCustom'), 1, 100, 4);
  st.C0 = clampNum($('pC0'), 0, 50, 8);
  st.gapErr = clampNum($('pGapErr'), 0, 0.5, 0);
  st.edge = $('pEdge').checked;
  st.real = $('pReal').checked;
  $('xSlider').max = st.b;
  if (sim) {
    sim.setPlateSize(st.a, st.b);
    sim.setPlateMaterial('upper', PLATE_MATERIALS[st.matU]);
    sim.setPlateMaterial('lower', PLATE_MATERIALS[st.matL]);
    const diel = DIELECTRICS[st.slab] || DIELECTRICS.custom;
    sim.setDielectric({ visible: st.slab !== 'none', tMm: st.t, color: diel.color, opacity: diel.opacity });
  }
  setX(st.x);
  setD(st.d);
  sampleLcr();
  renderInstruments();
  recalcJournal();
}

// Пересчёт уже записанных точек под текущие параметры: положения пластин и «случайный» шум каждой точки сохранены,
// меняется только физика (размеры, среда, вкладыш, C0, краевой эффект, экземпляр прибора).
function recalcJournal() {
  for (const exp of [journal.exp1, journal.exp2]) {
    for (const rec of [...exp.fwd, ...exp.bwd]) {
      if (rec.d == null || rec.x == null) continue; // записи старой версии без сохранённого положения
      const r = lcrReading(trueCAt(rec.d, rec.x), { freq: rec.freq, realistic: st.real, unit: st.lcr.unit, z: rec.z });
      rec.C = r.value;
    }
  }
  saveJournal(journal);
  renderJournal();
}
function clampNum(el, lo, hi, def) {
  let v = parseFloat(el.value);
  if (Number.isNaN(v)) v = def;
  v = Math.min(hi, Math.max(lo, v));
  el.value = v;
  return v;
}
['pA', 'pB', 'pMatU', 'pMatL', 'pMedium', 'pSlab', 'pT', 'pEpsCustom', 'pC0', 'pGapErr', 'pEdge', 'pReal']
  .forEach((id) => $(id).addEventListener('change', applyParams));
$('pNewUnit').addEventListener('click', () => {
  st.lcr.unit = makeLcrUnit();
  journal.lcrUnit = st.lcr.unit;
  msg('Подключён другой экземпляр LCR-метра — его систематическая погрешность другая. Записанные точки пересчитаны.');
  sampleLcr(); renderInstruments(); recalcJournal();
});

// ---------- Журнал ----------
function msg(t) { $('recMsg').textContent = t; }

function record() {
  const expKey = $('recExp').value, dir = $('recDir').value;
  const h = hgRead(), c = calRead();
  if (!st.lcr.on || Number.isNaN(st.lcr.last.value)) return msg('Включите LCR-метр (и разведите пластины, если показано Short).');
  const exp = journal[expKey];
  let pos;
  if (expKey === 'exp1') {
    if (!h) return msg('Включите штангенрейсмас.');
    pos = h.value;
    if (exp.x == null && c) exp.x = c.value;
  } else {
    if (!c) return msg('Включите штангенциркуль.');
    pos = c.value;
    if (exp.d == null && h) exp.d = h.value;
  }
  exp[dir].push({ pos, C: st.lcr.last.value, d: st.d, x: st.x, z: st.lcr.last.z, freq: st.freq });
  saveJournal(journal);
  renderJournal();
  msg(`Записано в ${expKey === 'exp1' ? 'Таблицу 1' : 'Таблицу 2'}, ${dir === 'fwd' ? 'прямой' : 'обратный'} ход: ${pos.toFixed(2)} мм, ${st.lcr.last.text} пФ.`);
}
$('btnRecord').addEventListener('click', record);
$('btnUndo').addEventListener('click', () => {
  const exp = journal[$('recExp').value], dir = $('recDir').value;
  if (exp[dir].pop()) { saveJournal(journal); renderJournal(); msg('Последняя запись удалена.'); }
});
$('btnClear').addEventListener('click', () => {
  if (!confirm('Очистить обе таблицы?')) return;
  journal = emptyJournal(); journal.lcrUnit = st.lcr.unit; saveJournal(journal); renderJournal(); msg('Журнал очищен.');
});
$('btnCsv').addEventListener('click', () => {
  const blob = new Blob([toCsv(journal, results())], { type: 'text/csv;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'ploskiy_kondensator_izmereniya.csv';
  a.click();
  URL.revokeObjectURL(a.href);
});

const f2 = (v) => (v == null ? '<td class="empty">—</td>' : `<td>${v.toFixed(2).replace('.', ',')}</td>`);
function renderJournal() {
  for (const [key, tbl] of [['exp1', 'tab1'], ['exp2', 'tab2']]) {
    const r = rows(journal[key]);
    $(tbl).querySelector('tbody').innerHTML = r.length
      ? r.map((row, i) => `<tr><td>${i + 1}</td>${f2(row.f?.pos)}${f2(row.f?.C)}${f2(row.b?.pos)}${f2(row.b?.C)}</tr>`).join('')
      : '<tr><td colspan="5" class="empty" style="text-align:center">пока пусто</td></tr>';
  }
  $('t1x').textContent = journal.exp1.x != null ? `· x = ${journal.exp1.x.toFixed(2)} мм` : '';
  $('t2d').textContent = journal.exp2.d != null ? `· d = ${journal.exp2.d.toFixed(2)} мм` : '';
  renderCheck();
}

const dCpred = () => 0.02 * LCR_FREQS[st.freq].gainMul; // паспортный относительный предел LCR-метра на текущей частоте
function results() {
  return {
    exp1: checkExp1(journal.exp1, st.a, st.b, dCpred(), st.alpha),
    exp2: checkExp2(journal.exp2, st.a, dCpred(), st.alpha),
  };
}

const fa = (a) => String(a).replace('.', ',');
function alphaSelect() {
  return `<label class="alpha">Доверительная вероятность α
    <select class="alphaSel">${ALPHAS.map((a) => `<option value="${a}"${a === st.alpha ? ' selected' : ''}>${fa(a)}</option>`).join('')}</select></label>`;
}

function renderCheck() {
  const c = (v, d = 4) => v.toFixed(d).replace('.', ',');
  const R = results();
  const A = fa(st.alpha);
  const tbl = `${c(EPS0 * 1e12, 4)}·10⁻¹² Ф/м`;
  const block = (title, r, unit, scale, extra) => {
    if (!r) return `<div><h3>${title}</h3><p class="note">Нужно минимум 4 строки с прямым и обратным ходом${extra}.</p></div>`;
    const list = r.ks.map((p) => `<tr><td>${p.i}–${p.j}</td><td>${c(p.k * scale)}</td></tr>`).join('');
    const rp = roundPair(r.eps0 * 1e12, r.dEps * 1e12);
    const verdict = r.inside
      ? `<p class="verdict ok">✓ Табличное значение ${tbl} попадает в доверительный интервал (α = ${A}).</p>`
      : `<p class="verdict bad">✗ Табличное значение ${tbl} не попадает в доверительный интервал (α = ${A}): расхождение ${c(r.nDelta, 1)} Δε₀.${st.edge ? ' Метод не учитывает краевой эффект — он даёт систематическое завышение; сравните, выключив краевой эффект в параметрах.' : ''}</p>`;
    return `<div><h3>${title}</h3>
      <table><thead><tr><th>i – j</th><th>k, ${unit}</th></tr></thead><tbody>${list}</tbody></table>
      ${alphaSelect()}
      <p class="res">k̄ = ${c(r.kMean * scale)} ${unit}; σ = ${c(r.sigma * scale)}; t(${A}; ${r.ks.length}) = ${fa(r.t)}</p>
      <p class="res">Δk<sub>сл</sub> = ${c(r.dkRand * scale)}; Δk<sub>приб</sub> = ${c(r.dkInstr * scale)}; Δk = ${c(r.dk * scale)} ${unit}</p>
      <p class="res big">ε₀ = <b>(${rp.v} ± ${rp.e})·10⁻¹² Ф/м</b>, α = ${A}; δε₀ = ${c(r.delta * 100, 1)} %</p>
      ${verdict}</div>`;
  };
  let compare = '';
  if (R.exp1 && R.exp2) {
    const d1 = Math.abs(R.exp1.dev) * 100, d2 = Math.abs(R.exp2.dev) * 100;
    const closer = d1 <= d2 ? 1 : 2;
    const prec = R.exp1.delta <= R.exp2.delta ? 1 : 2;
    const between = Math.abs(R.exp1.eps0 - R.exp2.eps0) / EPS0 * 100;
    compare = `<div class="wide compare"><h3>Сравнение двух способов</h3>
      <table><thead><tr><th>Способ</th><th>ε₀, 10⁻¹² Ф/м</th><th>Отклонение от табличного, %</th><th>δε₀, %</th></tr></thead><tbody>
        <tr><td>Опыт 1 — C(1/d)</td><td>${c(R.exp1.eps0 * 1e12, 3)}</td><td>${c(R.exp1.dev * 100,, 3)}</td><td>${c(R.exp1.delta * 100, 2)}</td></tr>
        <tr><td>Опыт 2 — C(x)</td><td>${c(R.exp2.eps0 * 1e12, 3)}</td><td>${c(R.exp2.dev * 100,, 3)}</td><td>${c(R.exp2.delta * 100, 2)}</td></tr>
      </tbody></table>
      <p class="res">Ближе к табличному значению — <b>опыт ${closer}</b>: на ${c(Math.abs(d1 - d2),, 3)} % (${c(Math.min(d1, d2),, 3)} % против ${c(Math.max(d1, d2),, 3)} %).</p>
      <p class="res">Меньше относительная погрешность — <b>опыт ${prec}</b>: ${c(Math.min(R.exp1.delta, R.exp2.delta) * 100, 2)} % против ${c(Math.max(R.exp1.delta, R.exp2.delta) * 100, 2)} %.</p>
      <p class="res">Результаты двух способов различаются на ${c(between,, 3)} %.</p></div>`;
  }
  $('checkOut').innerHTML = [
    block('Опыт 1 (по Таблице 1)', R.exp1, 'пФ·м', 1e12, ''),
    block('Опыт 2 (по Таблице 2)', R.exp2, 'пФ/мм', 1e9, ' и записанный зазор d'),
    compare,
    `<p class="note wide">Погрешность — по пункту 10: Δk = √(Δk<sub>сл</sub>² + Δk<sub>приб</sub>²), Δk<sub>сл</sub> = t(α, n)·σ, Δk<sub>приб</sub> = ε(α)·k̄·δC<sub>пред</sub>/3
      (δC<sub>пред</sub> = ${c(dCpred() * 100, 1)} % на текущей частоте LCR-метра), Δa = Δb = ε(α)·${c(INSTR.dSidePred / 3, 3)} мм,
      Δd = ε(α)·${c(INSTR.dGaugePred / 3, 2)} мм; t(α, n) и ε(α) — методичка, Приложение 1, табл. 2 и 1. Табличное значение: CODATA 2022.</p>`,
  ].join('');
  $('checkOut').querySelectorAll('.alphaSel').forEach((sel) => sel.addEventListener('change', (e) => {
    st.alpha = parseFloat(e.target.value);
    renderCheck();
  }));
  renderPlots($('plotsOut'), journal, R);
}

// ---------- Запуск ----------
renderJournal();
renderInstruments();
createScene($('viewport')).then((s) => {
  sim = s;
  const badge = $('modelBadge');
  badge.textContent = s.source === 'glb' ? 'модель: Blender (setup.glb)' : 'модель: упрощённая заглушка';
  badge.classList.toggle('glb', s.source === 'glb');
  $('btnView').addEventListener('click', () => s.resetView());
  // Мышью в 3D: тянуть нижнюю пластину/каретку, крутить маховик (Shift — точнее), кнопки LCR-метра.
  const acc = { x: 0, d: 0 }; // накопитель, чтобы медленное движение мыши не терялось при округлении до 0,01 мм
  s.on('drag', (axis, deltaMm) => {
    acc[axis] += deltaMm;
    const step = Math.trunc(acc[axis] * 100) / 100;
    if (!step) return;
    acc[axis] -= step;
    if (axis === 'x') setX(st.x + step); else setD(st.d + step);
  });
  s.on('button', (name) => {
    if (name === 'LCR_Btn_Power') $('lcrPower').click();
    if (name === 'LCR_Btn_Freq') {
      const sel = $('lcrFreq');
      sel.selectedIndex = (sel.selectedIndex + 1) % sel.options.length;
      sel.dispatchEvent(new Event('change'));
    }
  });
  applyParams();
  window.__sim = { st, sim, trueC }; // для отладки и тестов
}).catch((e) => {
  $('modelBadge').textContent = 'ошибка 3D: ' + e.message;
  console.error(e);
});
