// Физическая модель: ёмкость плоского конденсатора с краевым эффектом,
// диэлектрическим вкладышем и паразитной ёмкостью; модель погрешностей приборов.

export const EPS0 = 8.8541878188e-12; // Ф/м, CODATA 2022: ε0 = 1/(μ0·c²) = e²/(2αhc)

// Материалы пластин. На ёмкость идеального проводника материал не влияет —
// это можно проверить в симуляции.
export const PLATE_MATERIALS = {
  d16t:  { name: 'Дюралюминий Д16Т', color: 0xc9cdd2, metalness: 1.0, roughness: 0.32 },
  cu:    { name: 'Медь',             color: 0xd08a5c, metalness: 1.0, roughness: 0.28 },
  brass: { name: 'Латунь',           color: 0xd6b35c, metalness: 1.0, roughness: 0.30 },
  steel: { name: 'Сталь',            color: 0x9aa0a6, metalness: 1.0, roughness: 0.38 },
  fr4:   { name: 'Фольгированный текстолит', color: 0xc77b4a, metalness: 0.9, roughness: 0.35 },
};

// Среда между пластинами и материалы вкладыша (относительная диэлектрическая проницаемость, ~10 кГц).
export const MEDIA = {
  vacuum: { name: 'Вакуум', eps: 1.0 },
  air:    { name: 'Воздух', eps: 1.00059 },
};

export const DIELECTRICS = {
  ptfe:    { name: 'Фторопласт (PTFE)', eps: 2.1,  color: 0xf2f2ee, opacity: 0.85 },
  pe:      { name: 'Полиэтилен',         eps: 2.3,  color: 0xe8eef0, opacity: 0.6 },
  paper:   { name: 'Бумага',             eps: 3.0,  color: 0xf6f3ea, opacity: 0.95 },
  pmma:    { name: 'Оргстекло (ПММА)',    eps: 3.3,  color: 0xd8eef7, opacity: 0.35 },
  stef:    { name: 'Стеклотекстолит СТЭФ', eps: 5.5, color: 0xc9c27a, opacity: 0.9 },
  glass:   { name: 'Стекло',              eps: 7.0,  color: 0xbfe3dc, opacity: 0.4 },
  mica:    { name: 'Слюда',               eps: 7.0,  color: 0xb9a98a, opacity: 0.7 },
  custom:  { name: 'Свой материал',       eps: 4.0,  color: 0x9fb7d9, opacity: 0.6 },
};

// Множитель краевого эффекта по формуле Палмера для одной стороны длиной L при зазоре d.
function palmerFactor(L, d) {
  return 1 + (d / (Math.PI * L)) * (1 + Math.log((2 * Math.PI * L) / d));
}

/**
 * Истинная ёмкость, Ф.
 * p: { a, b, x, d, t, epsSlab, epsMedium, C0, edge }
 *   a — сторона пластин поперёк сдвига, м; x — перекрытие, м (0…b); d — зазор, м;
 *   t — толщина вкладыша, м (0 — без вкладыша); C0 — паразитная ёмкость, Ф; edge — учитывать краевой эффект.
 */
export function capacitance(p) {
  const { a, x, d, C0 } = p;
  if (d <= 0) return Infinity; // короткое замыкание
  const t = Math.min(Math.max(p.t || 0, 0), d);
  const epsM = p.epsMedium || 1;
  const epsS = t > 0 ? (p.epsSlab || 1) : epsM;
  // Эквивалентный зазор последовательного соединения слоёв.
  const dEff = (d - t) / epsM + t / epsS;
  const L = Math.max(x, d); // ниже x ≈ d формула Палмера неприменима — линейный спад к нулю
  let Cmain = (EPS0 * a * L) / dEff;
  if (p.edge) Cmain *= palmerFactor(a, d) * palmerFactor(L, d);
  if (x < L) Cmain *= x / L;
  return Cmain + C0;
}

// --- Модель LCR-метра (FNIRSI LC1020E, режим Cp) ---
// Погрешность паспортная условно ±(2 % + 5 ед. мл. разряда) на 1 и 10 кГц; на 100 кГц — в 2,5 раза больше.
export const LCR_FREQS = {
  100:    { label: '100 Hz',  gainMul: 1.5, noiseMul: 6 },
  120:    { label: '120 Hz',  gainMul: 1.5, noiseMul: 5 },
  1000:   { label: '1 kHz',   gainMul: 1.0, noiseMul: 2 },
  10000:  { label: '10 kHz',  gainMul: 1.0, noiseMul: 1 },
  100000: { label: '100 kHz', gainMul: 2.5, noiseMul: 1.5 },
};

export function gaussian(rng = Math.random) {
  let u = 0, v = 0;
  while (u === 0) u = rng();
  while (v === 0) v = rng();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
}

// Систематическая ошибка масштаба: фиксируется для экземпляра прибора (в пределах δпред/3 по СКО).
export function makeLcrUnit(rng = Math.random) {
  return { gain: Math.max(-1, Math.min(1, gaussian(rng) / 3)) }; // доля от предела, ±1 = ±δпред
}

/** Показание LCR-метра в пФ (строка для дисплея и число).
 *  z — заранее выбранное нормальное число шума: с ним показание можно пересчитать
 *  при других параметрах установки, сохранив тот же «случайный» разброс. */
export function lcrReading(Ctrue, { freq = 10000, realistic = true, unit, z }, rng = Math.random) {
  if (z === undefined) z = gaussian(rng);
  if (!isFinite(Ctrue)) return { text: 'Short', value: NaN, z };
  const f = LCR_FREQS[freq] || LCR_FREQS[10000];
  let pF = Ctrue * 1e12;
  if (realistic) {
    const deltaPred = 0.02 * f.gainMul;               // относительный предел погрешности
    pF *= 1 + (unit ? unit.gain : 0) * deltaPred;      // систематика экземпляра
    pF += z * (0.012 + 0.00015 * pF) * f.noiseMul;     // шум показаний
  }
  const res = pF < 199.995 ? 0.01 : pF < 1999.95 ? 0.1 : 1; // 4,5 разряда
  const v = Math.round(pF / res) * res;
  const digits = res === 0.01 ? 2 : res === 0.1 ? 1 : 0;
  return { text: v.toFixed(digits), value: v, z };
}

// --- Цифровые штангенинструменты: дискретность 0,01 мм, ноль сбивается при включении ---
export function gaugeReading(posMm, zeroMm) {
  const v = Math.round((posMm - zeroMm) * 100) / 100;
  return { text: (Object.is(v, -0) ? 0 : v).toFixed(2), value: v };
}
