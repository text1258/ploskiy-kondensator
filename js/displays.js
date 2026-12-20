// Отрисовка дисплеев приборов в canvas — используется как текстура на плоскостях Display_*.
import * as THREE from 'three';

function makeCanvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  return c;
}

export class DisplayTexture {
  constructor(kind, { width, height, flipY = true }) {
    this.kind = kind;
    this.canvas = makeCanvas(width, height);
    this.ctx = this.canvas.getContext('2d');
    this.texture = new THREE.CanvasTexture(this.canvas);
    this.texture.colorSpace = THREE.SRGBColorSpace;
    this.texture.flipY = flipY;
    this.texture.anisotropy = 4;
  }

  // Монохромный ЖК штангенинструмента: серо-зелёный фон, чёрные цифры.
  drawGauge({ on, text, unit = 'mm' }) {
    const { ctx, canvas: { width: w, height: h } } = this;
    ctx.fillStyle = on ? '#b8c4ae' : '#5f6659';
    ctx.fillRect(0, 0, w, h);
    if (on) {
      ctx.fillStyle = '#1b1f18';
      ctx.font = `700 ${Math.round(h * 0.62)}px "DSEG7", "Courier New", monospace`;
      ctx.textAlign = 'right';
      ctx.textBaseline = 'middle';
      ctx.fillText(text, w * 0.82, h * 0.54);
      ctx.font = `600 ${Math.round(h * 0.22)}px Inter, Arial, sans-serif`;
      ctx.textAlign = 'left';
      ctx.fillText(unit, w * 0.85, h * 0.68);
    }
    this.texture.needsUpdate = true;
  }

  // Цветной TFT LCR-метра: тёмный фон, крупное значение ёмкости, строка настроек.
  drawLcr({ on, text, freqLabel, level = '0.6V', mode = 'Cp', speed = 'Slow' }) {
    const { ctx, canvas: { width: w, height: h } } = this;
    ctx.fillStyle = on ? '#0b1220' : '#05070a';
    ctx.fillRect(0, 0, w, h);
    if (on) {
      ctx.fillStyle = '#1e2a40';
      ctx.fillRect(0, 0, w, h * 0.16);
      ctx.fillStyle = '#9fb3d1';
      ctx.font = `600 ${Math.round(h * 0.09)}px Inter, Arial, sans-serif`;
      ctx.textBaseline = 'middle';
      ctx.textAlign = 'left';
      ctx.fillText(`${freqLabel}   ${level}   ${speed}`, w * 0.04, h * 0.08);
      ctx.textAlign = 'right';
      ctx.fillText('AUTO', w * 0.96, h * 0.08);
      ctx.fillStyle = '#ffd166';
      ctx.textAlign = 'left';
      ctx.font = `700 ${Math.round(h * 0.11)}px Inter, Arial, sans-serif`;
      ctx.fillText(mode, w * 0.05, h * 0.32);
      ctx.fillStyle = '#e9f1ff';
      ctx.textAlign = 'right';
      ctx.font = `700 ${Math.round(h * 0.3)}px "Courier New", monospace`;
      ctx.fillText(text, w * 0.8, h * 0.58);
      ctx.fillStyle = '#9fd3ff';
      ctx.font = `600 ${Math.round(h * 0.14)}px Inter, Arial, sans-serif`;
      ctx.textAlign = 'left';
      ctx.fillText(text === 'Short' ? '' : 'pF', w * 0.82, h * 0.6);
      ctx.fillStyle = '#6f84a6';
      ctx.font = `500 ${Math.round(h * 0.085)}px Inter, Arial, sans-serif`;
      ctx.fillText('D  —', w * 0.05, h * 0.86);
      ctx.textAlign = 'right';
      ctx.fillText('Kelvin', w * 0.96, h * 0.86);
    }
    this.texture.needsUpdate = true;
  }
}
