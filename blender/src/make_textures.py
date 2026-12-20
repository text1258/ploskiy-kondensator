# -*- coding: utf-8 -*-
"""Генерация текстур для модели (PIL + numpy). Запуск: python make_textures.py"""
import os, sys, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import *

OUT = os.path.join(HERE, "tex")
os.makedirs(OUT, exist_ok=True)
FD = "C:/Windows/Fonts/"
rng = np.random.default_rng(7)
random.seed(7)


def font(name, px):
    return ImageFont.truetype(FD + name, max(6, int(px)))


def save(img, name, q=92):
    p = os.path.join(OUT, name)
    if name.endswith(".jpg"):
        img.convert("RGB").save(p, quality=q)
    else:
        img.save(p)
    print("tex", name, img.size)


def blur_noise(w, h, sx, sy, amp):
    """Шум, размытый по осям (sx, sy — радиусы в px)."""
    n = rng.normal(0, 1, (h, w)).astype(np.float32)
    im = Image.fromarray(((n * 40) + 128).clip(0, 255).astype(np.uint8))
    if sx or sy:
        im = im.resize((max(1, w // max(1, sx)), max(1, h // max(1, sy))), Image.BILINEAR).resize((w, h), Image.BICUBIC)
    a = (np.asarray(im).astype(np.float32) - 128) / 40.0
    return a * amp


class Canvas:
    """Рисование в мм: x вправо, y вверх; (0,0) — левый нижний угол."""
    def __init__(s, wmm, hmm, ppm, bg):
        s.ppm = ppm; s.wmm = wmm; s.hmm = hmm
        s.W = int(round(wmm * ppm)); s.H = int(round(hmm * ppm))
        s.img = Image.new("RGB", (s.W, s.H), bg)
        s.d = ImageDraw.Draw(s.img)

    def p(s, x, y):
        return (x * s.ppm, (s.hmm - y) * s.ppm)

    def rect(s, x0, y0, x1, y1, fill=None, outline=None, width=0.0, r=0.0):
        a = s.p(x0, y1); b = s.p(x1, y0)
        w = max(1, int(width * s.ppm)) if outline else 0
        if r > 0:
            s.d.rounded_rectangle([a, b], radius=r * s.ppm, fill=fill, outline=outline, width=w)
        else:
            s.d.rectangle([a, b], fill=fill, outline=outline, width=w)

    def ellipse(s, cx, cy, rx, ry, fill=None, outline=None, width=0.0):
        a = s.p(cx - rx, cy + ry); b = s.p(cx + rx, cy - ry)
        s.d.ellipse([a, b], fill=fill, outline=outline, width=max(1, int(width * s.ppm)) if outline else 0)

    def line(s, x0, y0, x1, y1, fill, width=0.2):
        s.d.line([s.p(x0, y0), s.p(x1, y1)], fill=fill, width=max(1, int(round(width * s.ppm))))

    def text(s, x, y, t, size_mm, fill, fnt="arial.ttf", anchor="lm", spacing=0.0):
        f = font(fnt, size_mm * s.ppm)
        s.d.text(s.p(x, y), t, font=f, fill=fill, anchor=anchor)

    def text_multi(s, cx, cy, t, size_mm, fill, fnt="arialbd.ttf"):
        f = font(fnt, size_mm * s.ppm)
        s.d.multiline_text(s.p(cx, cy), t, font=f, fill=fill, anchor="mm", align="center", spacing=int(size_mm * s.ppm * 0.15))

    def poly(s, pts, fill):
        s.d.polygon([s.p(x, y) for x, y in pts], fill=fill)


# ---------------------------------------------------------------- материалы
def tex_brushed():
    W = H = 1024
    streak = blur_noise(W, H, 256, 1, 9) + blur_noise(W, H, 40, 1, 5) + blur_noise(W, H, 1, 1, 3)
    base = 200 + streak
    img = np.stack([base, base + 1.5, base + 4], -1).clip(0, 255).astype(np.uint8)
    save(Image.fromarray(img), "alu_brushed.jpg")


def tex_milled():
    W = H = 1024
    im = Image.new("L", (W, H), 168)
    d = ImageDraw.Draw(im)
    R = 260
    for i, cx in enumerate(range(-R, W + R, 5)):
        g = 168 + int(10 * math.sin(i * 0.37) + rng.normal(0, 4))
        for cy in (H // 2,):
            d.arc([cx - R, cy - R * 2.2, cx + R, cy + R * 2.2], 0, 360, fill=g, width=2)
    im = im.filter(ImageFilter.GaussianBlur(1.0))
    a = np.asarray(im).astype(np.float32) + blur_noise(W, H, 1, 1, 3)
    img = np.stack([a, a + 2, a + 5], -1).clip(0, 255).astype(np.uint8)
    save(Image.fromarray(img), "alu_milled.jpg")


def tex_stef():
    W = H = 1024
    base = np.array([200, 186, 112], np.float32)
    # волокна стеклоткани: два набора полос + пятна
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    weave = (np.sin(xx / 5.5) * np.sin(yy / 5.5)) * 5
    fib = blur_noise(W, H, 64, 2, 6) + blur_noise(W, H, 2, 64, 6)
    blot = blur_noise(W, H, 128, 128, 10)
    v = weave + fib + blot
    img = (base[None, None, :] + v[..., None] * np.array([1.0, 1.0, 0.7])).clip(0, 255).astype(np.uint8)
    save(Image.fromarray(img), "stef.jpg")


def tex_castiron():
    W = H = 512
    v = blur_noise(W, H, 6, 6, 14) + blur_noise(W, H, 2, 2, 8) + blur_noise(W, H, 24, 24, 6)
    base = 66 + v
    img = np.stack([base, base + 2, base + 5], -1).clip(0, 255).astype(np.uint8)
    save(Image.fromarray(img), "cast_iron.jpg")


def tex_table():
    W = H = 1024
    v = blur_noise(W, H, 3, 3, 2.5) + blur_noise(W, H, 200, 200, 3)
    base = np.array([182, 182, 176], np.float32)
    img = (base[None, None, :] + v[..., None]).clip(0, 255).astype(np.uint8)
    save(Image.fromarray(img), "table_top.jpg")


def tex_plastic_grip():
    """Рифлёная синяя вставка на боках LCR-метра."""
    W, H = 128, 512
    c = Canvas(W / 10, H / 10, 10, (38, 126, 214))
    for i in range(0, 52):
        y = i * 1.0
        c.line(0, y, W / 10, y, (26, 98, 178), 0.35)
    save(c.img, "lcr_grip.jpg")


# ---------------------------------------------------------------- LCR-метр
BLUE = (46, 140, 232)
WHITE = (236, 238, 240)


def tex_lcr_panel():
    c = Canvas(LCR_W, LCR_H, 10, (40, 43, 48))
    # нижняя «подошва» с гнёздами — чуть темнее
    c.rect(0, 0, LCR_W, 44, fill=(30, 32, 36))
    c.rect(0, 43.6, LCR_W, 44.0, fill=(55, 58, 64))
    # стекло дисплея
    gx0, gy0, gx1, gy1 = LCR_GLASS
    c.rect(gx0, gy0, gx1, gy1, fill=(14, 15, 17), outline=(70, 74, 80), width=0.4, r=3)
    sx0, sy0, sx1, sy1 = LCR_SCREEN
    c.rect(sx0 - 0.6, sy0 - 0.6, sx1 + 0.6, sy1 + 0.6, fill=(4, 4, 6))
    c.text(gx0 + 3.5, 160.5, "FNIRSI", 6.2, WHITE, "ariblk.ttf")
    c.text(gx1 - 3.5, 160.5, "LC1020E", 3.4, WHITE, "arialbd.ttf", anchor="rm")
    c.rect(sx0 + 1, 103.2, sx0 + 13, 105.2, fill=(120, 126, 134), r=0.6)
    # панель джойстика
    c.ellipse(64.0, 88.0, 15.5, 14.5, fill=(30, 32, 36), outline=(70, 75, 82), width=0.3)
    # контуры кнопок
    for name, label, cx, cy, w, h, kind in LCR_BUTTONS:
        if kind == "arrow":
            continue
        col = BLUE if kind in ("dark", "power") else (68, 72, 78)
        rr = 2.6 if kind != "power" else 3.0
        c.rect(cx - w / 2 - 1.0, cy - h / 2 - 1.0, cx + w / 2 + 1.0, cy + h / 2 + 1.0,
               outline=col, width=0.45, r=rr + 1.0)
    # надписи
    c.poly([(9, 69), (11, 72.6), (12.6, 72.6), (10.6, 69)], WHITE)
    c.poly([(12.0, 69), (14, 72.6), (15.6, 72.6), (13.6, 69)], WHITE)
    c.text(17.0, 70.8, "Handheld LCR Meter", 2.8, WHITE, "arialbd.ttf")
    # треугольник-предупреждение
    c.poly([(9, 38.5), (11.5, 42.8), (14, 38.5)], (230, 160, 40))
    c.text(11.5, 39.9, "!", 2.2, (30, 30, 30), "arialbd.ttf", anchor="mm")
    c.text(15.5, 40.6, "DISCHARGE CAPACITOR BEFORE TESTING", 2.35, (210, 212, 216), "arial.ttf")
    # гнёзда Кельвина (под колодкой)
    for i, (t1, t2, x) in enumerate((("HPOT", "HCUR", 22), ("LPOT", "LCUR", 46), ("GUARD", "", 70))):
        c.text(x, 34.2, t1, 2.0, WHITE, "arial.ttf", anchor="mm")
        c.rect(x - 8, 29.6, x + 8, 31.2, fill=(8, 8, 10))
        if t2:
            c.text(x, 26.6, t2, 2.0, WHITE, "arial.ttf", anchor="mm")
    # подписи гнёзд
    labs = {"red": ("+", (230, 60, 60)), "green": ("-", (90, 200, 110)), "gray": ("GUARD", WHITE)}
    for x, y, col in LCR_JACKS:
        t, cc = labs[col]
        c.text(x, 2.6, t, 2.6 if col != "gray" else 2.0, cc, "arialbd.ttf", anchor="mm")
    # тонкие светлые фаски по краю
    c.rect(0.2, 0.2, LCR_W - 0.2, LCR_H - 0.2, outline=(62, 66, 72), width=0.5, r=8)
    save(c.img, "lcr_panel.jpg")


def tex_lcr_buttons():
    N = LCR_ATLAS_N
    cell = 128
    img = Image.new("RGB", (N * cell, N * cell), (40, 43, 48))
    for i, (name, label, cx, cy, w, h, kind) in enumerate(LCR_BUTTONS):
        col, row = i % N, i // N
        ppm = 40
        bw, bh = int(w * ppm), int(h * ppm)
        bg = {"dark": (32, 35, 40), "gray": (52, 56, 62), "arrow": (196, 202, 210),
              "blue": (40, 132, 230), "power": (32, 35, 40)}[kind]
        b = Image.new("RGB", (bw, bh), bg)
        d = ImageDraw.Draw(b)
        for k in range(int(bh * 0.12)):
            g = tuple(min(255, int(c_ + (bh * 0.12 - k) * 0.6)) for c_ in bg)
            d.line([0, k, bw, k], fill=g)
        cxp, cyp = bw / 2, bh / 2
        if kind == "arrow":
            s = min(bw, bh) * 0.28
            tri = {"up": [(cxp, cyp - s), (cxp - s * 1.2, cyp + s * 0.7), (cxp + s * 1.2, cyp + s * 0.7)],
                   "down": [(cxp, cyp + s), (cxp - s * 1.2, cyp - s * 0.7), (cxp + s * 1.2, cyp - s * 0.7)],
                   "left": [(cxp - s, cyp), (cxp + s * 0.7, cyp - s * 1.2), (cxp + s * 0.7, cyp + s * 1.2)],
                   "right": [(cxp + s, cyp), (cxp - s * 0.7, cyp - s * 1.2), (cxp - s * 0.7, cyp + s * 1.2)]}[label]
            d.polygon(tri, fill=(40, 44, 50))
        elif kind == "power":
            r = bw * 0.24
            d.arc([cxp - r, cyp - r, cxp + r, cyp + r], -60, 240, fill=BLUE, width=int(bw * 0.07))
            d.line([cxp, cyp - r - bw * 0.04, cxp, cyp + bw * 0.02], fill=BLUE, width=int(bw * 0.08))
        else:
            lines = label.split("\n")
            fs = (2.2 if len(lines) == 1 else 1.9) * ppm
            if kind == "blue":
                fs = 3.4 * ppm
            f = font("arialbd.ttf", fs)
            # ужимаем шрифт, пока текст не влезет
            while True:
                bb = d.multiline_textbbox((cxp, cyp), label, font=f, anchor="mm", align="center", spacing=4)
                if bb[2] - bb[0] < bw * 0.86 and bb[3] - bb[1] < bh * 0.8:
                    break
                fs *= 0.92
                f = font("arialbd.ttf", fs)
            d.multiline_text((cxp, cyp), label, font=f, fill=WHITE, anchor="mm", align="center", spacing=4)
        img.paste(b.resize((cell, cell), Image.LANCZOS), (col * cell, row * cell))
    d = ImageDraw.Draw(img)
    k = N * N - 1
    d.rectangle([(k % N) * cell, (k // N) * cell, (k % N) * cell + cell, (k // N) * cell + cell], fill=(28, 30, 34))
    save(img, "lcr_buttons.jpg")


def tex_lcr_adapter():
    c = Canvas(50.0, 12.0, 20.0, (24, 26, 29))
    for i in range(6):
        c.line(3 + i * 1.6, 1.5, 3 + i * 1.6, 10.5, (40, 43, 48), 0.5)
    c.text(36.0, 6.0, "PUSH", 3.2, (225, 228, 232), "arialbd.ttf", anchor="mm")
    c.poly([(42.0, 4.4), (45.0, 6.0), (42.0, 7.6)], (225, 228, 232))
    save(c.img, "lcr_adapter.jpg")


# ---------------------------------------------------------------- штангенциркуль
ZUBR_BLUE = (28, 92, 178)
STAINLESS = (186, 190, 195)


def brushed_canvas(c, base=STAINLESS, horizontal=True, amp=8):
    a = np.asarray(c.img).astype(np.float32)
    H, W = a.shape[:2]
    n = blur_noise(W, H, 200, 1, amp) if horizontal else blur_noise(W, H, 1, 200, amp)
    a = (a + n[..., None]).clip(0, 255).astype(np.uint8)
    c.img = Image.fromarray(a)
    c.d = ImageDraw.Draw(c.img)


def zubr_logo(c, x, y, h, col=WHITE):
    # стрелка-эмблема + надпись
    c.poly([(x, y - h * 0.32), (x + h * 0.55, y - h * 0.32), (x + h * 0.55, y - h * 0.5), (x + h * 0.95, y),
            (x + h * 0.55, y + h * 0.5), (x + h * 0.55, y + h * 0.32), (x, y + h * 0.32), (x + h * 0.3, y)], col)
    c.text(x + h * 1.15, y, "ЗУБР", h * 1.05, col, "ariblk.ttf")


def tex_caliper_beam():
    L = CAL_BEAM_X1 - CAL_BEAM_X0
    c = Canvas(L, CAL_BEAM_W, 7.0, STAINLESS)
    brushed_canvas(c)
    ox = -CAL_BEAM_X0      # смещение: лок. x -> x холста
    y0, y1 = 1.2, CAL_BEAM_W - 1.2
    c.rect(ox - 2.5, y0, ox + 266, y1, fill=ZUBR_BLUE)
    # миллиметровая шкала у нижнего края (к губкам)
    for m in range(0, 201):
        x = ox + m
        h = 4.2 if m % 10 == 0 else (3.0 if m % 5 == 0 else 2.0)
        c.line(x, y0, x, y0 + h, WHITE, 0.22)
    for m in range(0, 201, 10):
        c.text(ox + m, y0 + 6.0, str(m // 10 if m < 200 else 20) if False else str(m), 2.6 if m < 100 else 2.4, WHITE, "arial.ttf", anchor="mm")
    # дюймовая шкала у верхнего края
    inch = 25.4
    k = 0
    while k * inch / 16 <= 201:
        x = ox + k * inch / 16
        h = 2.6 if k % 16 == 0 else (1.9 if k % 8 == 0 else (1.4 if k % 4 == 0 else 0.9))
        c.line(x, y1 - h, x, y1, WHITE, 0.18)
        if k % 16 == 0 and k > 0:
            c.text(x, y1 - 4.0, str(k // 16), 2.2, WHITE, "arial.ttf", anchor="mm")
        k += 1
    c.text(ox + 208, y1 - 3.6, "ДЮЙМ", 2.0, WHITE, "arialbd.ttf")
    c.text(ox + 208, y0 + 3.2, "мм", 2.2, WHITE, "arialbd.ttf")
    zubr_logo(c, ox + 222, 8.6, 5.0)
    c.text(ox + 223, 3.6, "ШЦЦ-I-200", 2.0, WHITE, "arialbd.ttf")
    c.text(ox + 246, 3.6, "0.01 мм", 2.0, WHITE, "arial.ttf")
    # синий значок на неподвижной губке
    c.rect(1.5, 3.0, 13.5, 13.0, fill=ZUBR_BLUE, r=1)
    c.poly([(4, 6.5), (8, 6.5), (8, 5), (11.5, 8), (8, 11), (8, 9.5), (4, 9.5), (6, 8)], WHITE)
    save(c.img, "caliper_beam.jpg")


def tex_caliper_face():
    lx0, lx1, ly0, ly1 = CAL_FACE
    c = Canvas(lx1 - lx0, ly1 - ly0, 16.0, (196, 200, 205))
    brushed_canvas(c, amp=7)
    dx0, dx1, dy0, dy1 = [v - o for v, o in zip(CAL_DISP, (lx0, lx0, ly0, ly0))]
    c.rect(dx0 - 2.2, dy0 - 1.6, dx1 + 2.2, dy1 + 1.6, fill=(70, 74, 80), r=2.2)
    c.rect(dx0 - 0.8, dy0 - 0.5, dx1 + 0.8, dy1 + 0.5, fill=(40, 42, 46), r=0.8)
    c.rect(dx0, dy0, dx1, dy1, fill=(150, 160, 148))
    # подписи кнопок
    for x, t in ((dx0 + 4, "OFF   ON"), (dx0 + 17, "IN/MM"), (dx0 + 31, "ZERO")):
        c.text(x, 1.6, t, 1.5, (40, 44, 52), "arialbd.ttf", anchor="mm")
    # винтики по углам
    for x, y in ((1.6, ly1 - ly0 - 1.6), (lx1 - lx0 - 1.6, ly1 - ly0 - 1.6)):
        c.ellipse(x, y, 0.9, 0.9, fill=(120, 124, 130), outline=(80, 84, 90), width=0.15)
    save(c.img, "caliper_face.jpg")


# ---------------------------------------------------------------- штангенрейсмас
def tex_hg_column():
    x0, x1, y0, y1 = HG_COL
    z0, z1 = HG_COL_DECAL_Z
    W = x1 - x0
    c = Canvas(W, z1 - z0, 6.0, STAINLESS)
    brushed_canvas(c, horizontal=False, amp=7)
    zero = 96.0 - z0            # отметка 0 мм
    for m in range(0, 301):
        y = zero + m
        if y > z1 - z0 - 6:
            break
        h = 6.0 if m % 10 == 0 else (4.2 if m % 5 == 0 else 2.8)
        c.line(W - 1.0 - h, y, W - 1.0, y, (25, 25, 28), 0.2)
        if m % 10 == 0:
            c.text(W - 9.5, y, str(m), 3.0, (25, 25, 28), "arial.ttf", anchor="rm")
    # вертикальные надписи
    tmp = Canvas(120, 8, 6.0, STAINLESS)
    tmp.text(1, 4.2, "STAINLESS   HARDENED", 3.6, (30, 30, 34), "arialbd.ttf")
    rot = tmp.img.rotate(90, expand=True)
    c.img.paste(rot.crop((0, 0, rot.size[0], rot.size[1])), (int(2.0 * c.ppm), int((z1 - z0 - 250) * c.ppm)))
    c.d = ImageDraw.Draw(c.img)
    c.text(W / 2, z1 - z0 - 10, "GRIFF", 5.0, (190, 30, 40), "ariblk.ttf", anchor="mm")
    c.text(W / 2, z1 - z0 - 16, "0-200 mm", 2.8, (30, 30, 34), "arial.ttf", anchor="mm")
    save(c.img, "hg_column.jpg")


def tex_hg_face():
    x0, x1, z0, z1 = HG_FACE
    c = Canvas(x1 - x0, z1 - z0, 10.0, (22, 24, 27))
    dx0, dx1, dz0, dz1 = HG_DISP
    dx0 -= x0; dx1 -= x0; dz0 -= z0; dz1 -= z0
    c.rect(dx0 - 3.0, dz0 - 3.0, dx1 + 3.0, dz1 + 3.0, fill=(58, 62, 68), r=2.5)
    c.rect(dx0 - 0.8, dz0 - 0.8, dx1 + 0.8, dz1 + 0.8, fill=(30, 31, 34), r=0.6)
    c.rect(dx0, dz0, dx1, dz1, fill=(162, 170, 158))
    c.text(4.0, z1 - z0 - 4.0, "GRIFF", 4.0, (220, 50, 55), "ariblk.ttf")
    c.text(x1 - x0 - 4, z1 - z0 - 4.0, "IP54  0.01mm", 2.2, (200, 202, 206), "arial.ttf", anchor="rm")
    # углубление под табло (как на фото)
    c.rect(3.0, 10.0, 24.0, 50.0, fill=(14, 15, 17), outline=(48, 50, 56), width=0.4, r=2)
    bx0, bx1 = HG_BTN_X
    for t, z in HG_BUTTONS:
        zz = z - z0
        c.text(bx0 - x0 - 1.2, zz, t, 2.1, (220, 222, 226), "arialbd.ttf", anchor="rm")
        c.ellipse((bx0 + bx1) / 2 - x0, zz, (bx1 - bx0) / 2 + 0.6, 2.6, fill=(26, 60, 130))
    save(c.img, "hg_face.jpg")


# ---------------------------------------------------------------- превью дисплеев (только для рендеров)
def lcd_digits(text, W=600, H=200, bg=(160, 170, 155), fg=(20, 24, 22), unit="mm"):
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    f = font("consolab.ttf", int(H * 0.78))
    d.text((W * 0.86, H * 0.53), text, font=f, fill=fg, anchor="rm")
    d.text((W * 0.97, H * 0.78), unit, font=font("arialbd.ttf", int(H * 0.16)), fill=fg, anchor="rm")
    return img


def lcr_screen(val, unit, val2, freq="1kHz", W=640, H=480):
    img = Image.new("RGB", (W, H), (6, 8, 14))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 44], fill=(10, 16, 30))
    d.text((14, 22), "C", font=font("arialbd.ttf", 28), fill=WHITE, anchor="lm")
    d.rounded_rectangle([170, 8, 300, 36], 6, fill=(40, 44, 52))
    d.text((235, 22), "MEDIUM", font=font("arialbd.ttf", 18), fill=WHITE, anchor="mm")
    d.rectangle([560, 12, 610, 32], outline=(120, 220, 120), width=3)
    d.rectangle([564, 16, 600, 28], fill=(120, 220, 120))
    for i, (tag, sub, v, u, col) in enumerate((("1ST", "C", val, unit, (240, 200, 60)), ("2ND", "D", val2, "", (240, 200, 60)))):
        y = 70 + i * 150
        d.rounded_rectangle([14, y, 84, y + 34], 5, fill=(20, 90, 200))
        d.text((49, y + 17), tag, font=font("arialbd.ttf", 22), fill=WHITE, anchor="mm")
        d.text((49, y + 70), sub, font=font("arialbd.ttf", 36), fill=col, anchor="mm")
        d.text((520, y + 72), v, font=font("consolab.ttf", 120), fill=WHITE, anchor="rm")
        d.text((535, y + 92), u, font=font("arialbd.ttf", 44), fill=WHITE, anchor="lm")
    labels = (("FREQ", freq), ("AMP", "0.6V"), ("BIAS", "0.0V"), ("RANGE", "AUTO"))
    for i, (a, b) in enumerate(labels):
        x = 20 + i * 152
        d.rectangle([x, 388, x + 140, 412], fill=(30, 90, 190))
        d.text((x + 70, 400), a, font=font("arialbd.ttf", 18), fill=WHITE, anchor="mm")
        d.text((x + 70, 440), b, font=font("arialbd.ttf", 26), fill=WHITE, anchor="mm")
    return img


def previews():
    pv = os.path.join(OUT, "preview")
    os.makedirs(pv, exist_ok=True)
    eps0 = 8.854e-12
    for name, x, dmm in (("zero", 150, 0.0), ("x150_d5", 150, 5.0), ("x120_d5", 120, 5.0)):
        lcd_digits("%.2f" % dmm).save(os.path.join(pv, f"hg_{name}.png"))
        lcd_digits("%.2f" % (x + CAL_S0)).save(os.path.join(pv, f"cal_{name}.png"))
        if dmm > 0:
            C = eps0 * 0.150 * (x / 1000.0) / (dmm / 1000.0) * 1e12
            lcr_screen("%.2f" % C, "pF", "0.0008").save(os.path.join(pv, f"lcr_{name}.png"))
        else:
            lcr_screen("OL", "", "----").save(os.path.join(pv, f"lcr_{name}.png"))
    print("previews ok")


if __name__ == "__main__":
    tex_brushed(); tex_milled(); tex_stef(); tex_castiron(); tex_table(); tex_plastic_grip()
    tex_lcr_panel(); tex_lcr_buttons(); tex_lcr_adapter()
    tex_caliper_beam(); tex_caliper_face()
    tex_hg_column(); tex_hg_face()
    previews()
