# -*- coding: utf-8 -*-
"""
Генератор иконки проекта «PDF в Растр».

Концепция: лист документа на градиентной плитке. Верхняя половина —
векторный путь (кривая Безье с узлами и направляющими ручками, синяя),
нижняя — тот же путь, растеризованный в ровную пиксельную сетку
(красно-оранжевые ячейки). Нейтральная стрелка вниз на границе зон:
вектор -> растр.

Запуск:  python assets/make_icon.py
Выход:   assets/icon.png (256), assets/icon_1024.png, assets/icon.ico (16..256)

Зависимости: Pillow
"""
import os
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- helpers
def quad_bezier(p0, c, p1, n=96):
    """Квадратичная кривая Безье -> список точек (норм. координаты)."""
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t ** 2 * p1[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t ** 2 * p1[1]
        pts.append((x, y))
    return pts


def rounded_rect_mask(size, radius):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle(
        [0, 0, size[0] - 1, size[1] - 1], radius=radius, fill=255
    )
    return m


# ------------------------------------------------------ путь «как в AI»
# Единый векторный путь: S-образная кривая из двух сегментов.
# Нормализованные координаты страницы; верхняя половина: y <= 0.50.
V_SEG1 = ((0.07, 0.40), (0.30, 0.04), (0.52, 0.27))
V_SEG2 = ((0.52, 0.27), (0.72, 0.47), (0.86, 0.20))
V_ANCHORS = [(0.07, 0.40), (0.52, 0.27), (0.86, 0.20)]
V_HANDLES = [(0.30, 0.04), (0.72, 0.47)]

# Растровая версия: та же форма, отражённая в нижнюю половину
R_SEGS = [
    ((0.07, 0.90), (0.30, 0.54), (0.52, 0.77)),
    ((0.52, 0.77), (0.72, 0.97), (0.86, 0.70)),
]


def to_px(norm_pts, box):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    return [(x0 + a * w, y0 + b * h) for (a, b) in norm_pts]


# --------------------------------------------------------------- иконка
def build_icon(size=1024):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    # --- плитка: вертикальный градиент синий -> бирюза, скруглённая
    top, bottom = (23, 58, 138), (13, 148, 136)
    grad = Image.new("RGBA", (size, size))
    gd = ImageDraw.Draw(grad)
    for y in range(size):
        t = y / (size - 1)
        c = tuple(round(a + (b - a) * t) for a, b in zip(top, bottom))
        gd.line([(0, y), (size, y)], fill=c + (255,))
    img.paste(grad, (0, 0), rounded_rect_mask((size, size), int(size * 0.22)))

    # мягкая подсветка сверху
    shine = Image.new("L", (size, size), 0)
    ImageDraw.Draw(shine).ellipse(
        [-size * 0.4, -size * 0.55, size * 0.9, size * 0.55], fill=40
    )
    shine = shine.filter(ImageFilter.GaussianBlur(size * 0.06))
    white = Image.new("RGBA", (size, size), (255, 255, 255, 255))
    white.putalpha(shine)
    img.alpha_composite(white)

    # --- лист бумаги с уголком-«собачкой»
    px0, py0 = int(size * 0.235), int(size * 0.135)
    px1, py1 = int(size * 0.765), int(size * 0.865)
    page_box = (px0, py0, px1, py1)
    pw, ph = px1 - px0, py1 - py0
    fold = int(pw * 0.26)
    pr = int(size * 0.03)
    lw = max(2, size // 341)

    # тень листа
    shadow = Image.new("L", (size, size), 0)
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle(
        [px0 + size * .012, py0 + size * .022, px1 + size * .012, py1 + size * .022],
        radius=pr, fill=110,
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(size * 0.018))
    sh_img = Image.new("RGBA", (size, size), (5, 20, 40, 255))
    sh_img.putalpha(shadow)
    img.alpha_composite(sh_img)

    # тело листа
    body = Image.new("L", (size, size), 0)
    bd = ImageDraw.Draw(body)
    bd.rounded_rectangle(page_box, radius=pr, fill=255)
    bd.polygon([(px1 - fold, -1), (px1 + 1, -1), (px1 + 1, py0 + fold + 1)], fill=0)
    paper = Image.new("RGBA", (size, size), (248, 250, 252, 255))
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    layer.paste(paper, (0, 0), body)
    img.alpha_composite(layer)

    # загнутый уголок
    d = ImageDraw.Draw(img)
    corner = [(px1 - fold, py0), (px1, py0 + fold), (px1 - fold, py0 + fold)]
    d.polygon(corner, fill=(203, 213, 225))
    d.line([corner[1], corner[2]], fill=(148, 163, 184), width=lw)
    d.line([corner[0], corner[2]], fill=(148, 163, 184), width=lw)

    split_y = py0 + int(ph * 0.50)

    # --- ВЕКТОРНАЯ ПОЛОВИНА: путь с узлами и направляющими ручками
    vec = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vec)
    blue = (30, 64, 175, 255)
    light_blue = (96, 165, 250, 255)
    path1 = to_px(quad_bezier(*V_SEG1), page_box)
    path2 = to_px(quad_bezier(*V_SEG2), page_box)
    # направляющие: узел -> ручка
    hl_r = max(3, int(size * 0.009))
    for anc, hand in zip((V_ANCHORS[0], V_ANCHORS[1]), V_HANDLES):
        (ax, ay) = to_px([anc], page_box)[0]
        (hx, hy) = to_px([hand], page_box)[0]
        vd.line([(ax, ay), (hx, hy)], fill=light_blue, width=lw * 2)
        vd.ellipse([hx - hl_r, hy - hl_r, hx + hl_r, hy + hl_r], fill=light_blue)
    vw = max(4, int(size * 0.015))
    vd.line(path1, fill=blue, width=vw, joint="curve")
    vd.line(path2, fill=blue, width=vw, joint="curve")
    # узлы: белые квадраты с синей рамкой
    ar = max(5, int(size * 0.016))
    for a in to_px(V_ANCHORS, page_box):
        vd.rectangle([a[0] - ar, a[1] - ar, a[0] + ar, a[1] + ar],
                     fill=(255, 255, 255, 255), outline=blue, width=lw * 2)
    # обрезаем векторный слой строго верхней зоной листа (ничего не торчит)
    zone_vec = Image.new("L", (size, size), 0)
    ImageDraw.Draw(zone_vec).rectangle([px0, py0, px1, split_y - lw], fill=255)
    zone_vec = Image.composite(zone_vec, Image.new("L", (size, size), 0), body)
    vec_masked = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    vec_masked.paste(vec, (0, 0), zone_vec)
    img.alpha_composite(vec_masked)

    # --- РАСТРОВАЯ ПОЛОВИНА: сетка + квантованный путь (с «антиалиасингом»)
    cols = 13
    cell_i = pw // cols

    # маска нижней половины строго внутри листа
    zone = Image.new("L", (size, size), 0)
    ImageDraw.Draw(zone).rectangle([px0, split_y + 1, px1, py1], fill=255)
    zone = Image.composite(zone, Image.new("L", (size, size), 0), body)

    ras = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ras)
    rd.rectangle([px0, split_y, px1, py1], fill=(254, 242, 242, 255))
    # линии сетки
    for i in range(1, cols):
        gx = px0 + i * cell_i
        rd.line([(gx, split_y), (gx, py1)], fill=(252, 216, 216, 255), width=lw)
    gy = py0 + ((split_y - py0) // cell_i + 1) * cell_i
    while gy < py1:
        rd.line([(px0, gy), (px1, gy)], fill=(252, 216, 216, 255), width=lw)
        gy += cell_i

    # квантование пути: основные ячейки + ореол (имитация сглаживания)
    main, halo = set(), set()
    for (p0, c, p1) in R_SEGS:
        for (x, y) in to_px(quad_bezier(p0, c, p1), page_box):
            gx = int((x - px0) // cell_i)
            gyy = int((y - py0) // cell_i)
            if not (0 <= gx < cols):
                continue
            row_y = py0 + gyy * cell_i
            if row_y < split_y or row_y + cell_i > py1:
                continue
            main.add((gx, gyy))
    for (gx, gyy) in list(main):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            k = (gx + dx, gyy + dy)
            if k in main:
                continue
            if 0 <= k[0] < cols and py0 + k[1] * cell_i >= split_y \
                    and py0 + (k[1] + 1) * cell_i <= py1:
                halo.add(k)

    for (gx, gyy) in sorted(halo):
        rd.rectangle(
            [px0 + gx * cell_i + cell_i * .32, py0 + gyy * cell_i + cell_i * .32,
             px0 + (gx + 1) * cell_i - cell_i * .32, py0 + (gyy + 1) * cell_i - cell_i * .32],
            fill=(253, 186, 148, 255),
        )
    rmin = min(g for (_, g) in main)
    rmax = max(g for (_, g) in main)
    for (gx, gyy) in sorted(main):
        t = 0 if rmax == rmin else (gyy - rmin) / (rmax - rmin)
        colr = round(225 + (249 - 225) * t)
        colg = round(29 + (115 - 29) * t)
        colb = round(72 - 50 * t)
        rd.rectangle(
            [px0 + gx * cell_i + cell_i * .08, py0 + gyy * cell_i + cell_i * .08,
             px0 + (gx + 1) * cell_i - cell_i * .08, py0 + (gyy + 1) * cell_i - cell_i * .08],
            fill=(colr, colg, colb, 255),
        )
    masked = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    masked.paste(ras, (0, 0), zone)
    img.alpha_composite(masked)

    # --- ГРАНИЦА ЗОН: непрерывная линия + гало под стрелкой
    d = ImageDraw.Draw(img)
    d.line([(px0 + lw, split_y), (px1 - lw, split_y)],
           fill=(148, 163, 184, 255), width=lw * 2)
    aw = int(pw * 0.062)
    cx, cy = (px0 + px1) // 2, split_y
    halo_r = int(aw * 2.6)
    d.ellipse([cx - halo_r, cy - halo_r, cx + halo_r, cy + halo_r],
              fill=(248, 250, 252, 255))
    # стрелка вниз, нейтральный тёмно-серый
    d.polygon(
        [(cx - aw * 0.50, cy - aw * 1.55), (cx + aw * 0.50, cy - aw * 1.55),
         (cx + aw * 0.50, cy + aw * 0.25), (cx + aw * 1.25, cy + aw * 0.25),
         (cx, cy + aw * 1.45), (cx - aw * 1.25, cy + aw * 0.25),
         (cx - aw * 0.50, cy + aw * 0.25)],
        fill=(71, 85, 105, 255),
    )
    return img


def main():
    os.makedirs(HERE, exist_ok=True)
    big = build_icon(1024)
    big.save(os.path.join(HERE, "icon_1024.png"))
    big256 = big.resize((256, 256), Image.Resampling.LANCZOS)
    big256.save(os.path.join(HERE, "icon.png"))
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    big256.save(os.path.join(HERE, "icon.ico"), format="ICO", sizes=sizes)
    print("OK:", os.path.join(HERE, "icon.ico"))


if __name__ == "__main__":
    main()
