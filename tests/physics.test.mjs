// Запуск: node tests/physics.test.mjs
import assert from 'node:assert/strict';
import { capacitance, EPS0, gaugeReading, lcrReading } from '../js/physics.js';

const base = { a: 0.15, x: 0.15, d: 0.002, t: 0, epsSlab: 1, epsMedium: 1, C0: 0, edge: false };

// Идеальный конденсатор: C = ε0·a·b/d ≈ 99,6 пФ при d = 2 мм
const C = capacitance(base) * 1e12;
assert.ok(Math.abs(C - 99.6) < 0.1, `ожидали ≈99,6 пФ, получили ${C}`);

// Краевой эффект увеличивает ёмкость на несколько процентов
const Ce = capacitance({ ...base, edge: true }) * 1e12;
assert.ok(Ce > C * 1.03 && Ce < C * 1.1, `краевой эффект: ${Ce}`);

// Вкладыш на весь зазор с εr = 2 удваивает ёмкость
const Cs = capacitance({ ...base, t: 0.002, epsSlab: 2 }) * 1e12;
assert.ok(Math.abs(Cs - 2 * C) < 0.01);

// Линейность по x без краевого эффекта
const C75 = capacitance({ ...base, x: 0.075 }) * 1e12;
assert.ok(Math.abs(C75 - C / 2) < 0.01);

// Паразитная ёмкость складывается
assert.ok(Math.abs(capacitance({ ...base, C0: 8e-12 }) * 1e12 - (C + 8)) < 1e-9);

// Короткое замыкание и идеальный прибор
assert.equal(lcrReading(Infinity, {}).text, 'Short');
assert.equal(lcrReading(99.6e-12, { realistic: false }).text, '99.60');
assert.equal(gaugeReading(12.345, 2.3).text, '10.05');
assert.ok(EPS0 > 8.85e-12 && EPS0 < 8.86e-12);
console.log('physics: все проверки пройдены');
