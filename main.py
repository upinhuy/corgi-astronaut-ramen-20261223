#!/usr/bin/env python3
"""Corgi Astronaut Slurping Ramen in Zero Gravity.

A program that draws one original picture (1024x1024 PNG) with pure
Python standard library: a cheerful corgi in a tiny astronaut suit
floating weightless beside a round window over Earth, wrestling a cup
of instant ramen with chopsticks. No external files, no network, no
third-party packages: every pixel is computed here.
"""

import math
import os
import random
import struct
import zlib

W = H = 1024

# ---------------------------------------------------------------- canvas
canvas = bytearray(W * H * 3)


def set_px(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        canvas[i] = c[0]
        canvas[i + 1] = c[1]
        canvas[i + 2] = c[2]


def blend_px(x, y, c, a):
    """Alpha-blend colour c (0..1 alpha) over the pixel at x, y."""
    if 0 <= x < W and 0 <= y < H and a > 0:
        i = (y * W + x) * 3
        ia = 1.0 - a
        canvas[i] = int(canvas[i] * ia + c[0] * a)
        canvas[i + 1] = int(canvas[i + 1] * ia + c[1] * a)
        canvas[i + 2] = int(canvas[i + 2] * ia + c[2] * a)


def fill_rect(x0, y0, x1, y1, c):
    x0 = max(0, int(x0)); y0 = max(0, int(y0))
    x1 = min(W, int(x1)); y1 = min(H, int(y1))
    row = bytes(c) * (x1 - x0)
    for y in range(y0, y1):
        canvas[y * W * 3 + x0 * 3: y * W * 3 + x1 * 3] = row


def fill_circle(cx, cy, r, c, alpha=None):
    r = int(r)
    for y in range(int(cy) - r, int(cy) + r + 1):
        dy = y - cy
        dx = int(math.sqrt(max(0, r * r - dy * dy)))
        for x in range(int(cx) - dx, int(cx) + dx + 1):
            if alpha is None:
                set_px(x, y, c)
            else:
                blend_px(x, y, c, alpha)


def ring(cx, cy, r_out, r_in, c):
    for y in range(int(cy) - int(r_out), int(cy) + int(r_out) + 1):
        dy = y - cy
        for x in range(int(cx) - int(r_out), int(cx) + int(r_out) + 1):
            d = math.hypot(x - cx, y - cy)
            if r_in <= d <= r_out:
                set_px(x, y, c)


def fill_ellipse(cx, cy, rx, ry, c, alpha=None, rot=0.0):
    rx = int(rx); ry = int(ry)
    cr, sr = math.cos(rot), math.sin(rot)
    for y in range(int(cy) - ry - 2, int(cy) + ry + 3):
        for x in range(int(cx) - rx - 2, int(cx) + rx + 3):
            dx = x - cx; dy = y - cy
            lx = dx * cr + dy * sr
            ly = -dx * sr + dy * cr
            if (lx / rx) ** 2 + (ly / ry) ** 2 <= 1.0:
                if alpha is None:
                    set_px(x, y, c)
                else:
                    blend_px(x, y, c, alpha)


def fill_poly(pts, c, alpha=None):
    """Scanline polygon fill."""
    if len(pts) < 3:
        return
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    for y in range(max(0, y0), min(H, y1 + 1)):
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            for x in range(max(0, int(xs[k])), min(W, int(xs[k + 1]) + 1)):
                if alpha is None:
                    set_px(x, y, c)
                else:
                    blend_px(x, y, c, alpha)


def rot_pts(pts, cx, cy, ang):
    cr, sr = math.cos(ang), math.sin(ang)
    return [(cx + (x - cx) * cr - (y - cy) * sr,
             cy + (x - cx) * sr + (y - cy) * cr) for x, y in pts]


def thick_line(x0, y0, x1, y1, w, c, alpha=None):
    """A thick line drawn as a rotated rectangle plus round caps."""
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    fill_poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
               (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], c, alpha)
    fill_circle(x0, y0, w / 2, c, alpha)
    fill_circle(x1, y1, w / 2, c, alpha)


def wavy_line(x0, y0, x1, y1, amp, waves, w, c, phase=0.0):
    """A sine-wavy thick polyline from (x0,y0) to (x1,y1)."""
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L
    pts = []
    steps = 48
    for i in range(steps + 1):
        t = i / steps
        off = amp * math.sin(phase + t * waves * 2 * math.pi)
        pts.append((x0 + dx * t + nx * off, y0 + dy * t + ny * off))
    for a, b in zip(pts, pts[1:]):
        thick_line(a[0], a[1], b[0], b[1], w, c)


# ---------------------------------------------------------------- PNG out
def write_png(path, data, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += data[y * stride:(y + 1) * stride]

    def chunk(typ, payload):
        c = struct.pack(">I", len(payload)) + typ + payload
        c += struct.pack(">I", zlib.crc32(typ + payload) & 0xFFFFFFFF)
        return c

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---------------------------------------------------------------- palette
SPACE_TOP = (13, 18, 48)
SPACE_BOT = (4, 6, 20)
STAR = (255, 255, 255)
NEBULA1 = (64, 48, 120)
NEBULA2 = (30, 90, 110)
RING_METAL = (196, 201, 212)
RING_DARK = (110, 116, 130)
RING_HI = (235, 238, 245)
EARTH_DEEP = (16, 62, 158)
EARTH_SHAL = (38, 120, 210)
EARTH_ATMO = (120, 190, 255)
LAND = (58, 140, 74)
LAND2 = (120, 110, 62)
CLOUD = (255, 255, 255)
SUIT = (240, 242, 246)
SUIT_SHADE = (196, 202, 214)
SUIT_BLUE = (72, 130, 200)
CORGI = (224, 148, 74)
CORGI_DARK = (176, 104, 44)
CORGI_CREAM = (250, 232, 200)
NOSE = (32, 22, 18)
TONGUE = (232, 110, 130)
CUP_RED = (214, 52, 44)
CUP_CREAM = (250, 240, 214)
NOODLE = (244, 190, 80)
NOODLE_DARK = (214, 150, 50)
CHOP = (146, 96, 44)
INK = (24, 30, 52)


def draw_background():
    rnd = random.Random(7)
    # vertical space gradient
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(SPACE_TOP[i] + (SPACE_BOT[i] - SPACE_TOP[i]) * t)
                  for i in range(3))
        fill_rect(0, y, W, y + 1, c)
    # soft nebulae
    for (cx, cy, r, col) in [(180, 180, 260, NEBULA1),
                             (880, 850, 300, NEBULA2),
                             (520, 90, 200, NEBULA1)]:
        fill_circle(cx, cy, r, col, alpha=0.10)
        fill_circle(cx, cy, int(r * 0.6), col, alpha=0.08)
    # stars
    for _ in range(260):
        x = rnd.randint(0, W - 1)
        y = rnd.randint(0, H - 1)
        b = rnd.randint(140, 255)
        s = rnd.random()
        if s < 0.75:
            set_px(x, y, (b, b, b))
        elif s < 0.93:
            fill_circle(x, y, 2, (b, b, min(255, b + 10)))
        else:
            fill_circle(x, y, 2, (b, b, b))
            thick_line(x - 5, y, x + 5, y, 1, (b, b, b))
            thick_line(x, y - 5, x, y + 5, 1, (b, b, b))


def draw_window_and_earth():
    wx, wy, wr = 712, 372, 296
    # window frame
    fill_circle(wx, wy, wr + 26, RING_DARK)
    fill_circle(wx, wy, wr + 18, RING_METAL)
    ring(wx, wy, wr + 18, wr + 8, RING_HI)
    # bolts around the frame
    for k in range(12):
        a = k * math.pi / 6
        bx = wx + int((wr + 22) * math.cos(a))
        by = wy + int((wr + 22) * math.sin(a))
        fill_circle(bx, by, 7, RING_DARK)
        fill_circle(bx - 2, by - 2, 3, RING_HI)
    # Earth disc
    fill_circle(wx, wy, wr, EARTH_ATMO)
    fill_circle(wx, wy, wr - 8, EARTH_DEEP)
    # ocean shading: lighter toward the sun (top-left)
    for r in range(wr - 8, 0, -6):
        t = r / (wr - 8)
        c = tuple(int(EARTH_SHAL[i] + (EARTH_DEEP[i] - EARTH_SHAL[i]) * t)
                  for i in range(3))
        ring(wx - 40, wy - 50, r, r - 6, c)
    # continents (clipped to the disc by checking distance)
    land_blobs = [
        (640, 300, 95, 55, -0.5, LAND), (790, 250, 70, 44, 0.3, LAND2),
        (600, 430, 80, 48, 0.2, LAND), (800, 460, 90, 50, -0.3, LAND),
        (700, 540, 60, 34, 0.1, LAND2), (880, 360, 55, 40, 0.6, LAND),
    ]
    for (cx, cy, rx, ry, rot, col) in land_blobs:
        for y in range(int(cy) - ry, int(cy) + ry + 1):
            for x in range(int(cx) - rx, int(cx) + rx + 1):
                if math.hypot(x - wx, y - wy) > wr - 10:
                    continue
                dx, dy = x - cx, y - cy
                lx = dx * math.cos(rot) + dy * math.sin(rot)
                ly = -dx * math.sin(rot) + dy * math.cos(rot)
                if (lx / rx) ** 2 + (ly / ry) ** 2 <= 1.0:
                    set_px(x, y, col)
    # clouds
    rnd = random.Random(21)
    for _ in range(26):
        cx = wx + rnd.randint(-200, 200)
        cy = wy + rnd.randint(-200, 200)
        if math.hypot(cx - wx, cy - wy) > wr - 40:
            continue
        rx = rnd.randint(28, 70)
        fill_ellipse(cx, cy, rx, int(rx * 0.32), CLOUD, alpha=0.55)
    # glass reflection streak across the window
    fill_poly(rot_pts([(560, 130), (640, 130), (760, 620), (680, 620)],
                      wx, wy, 0.0), (255, 255, 255), alpha=0.07)


# ---------------------------------------------------------------- corgi
def draw_corgi():
    # Body: tiny white suit, floating tilted, head up-left, paws down-right.
    hx, hy = 400, 470          # helmet centre
    # oxygen tank behind the body
    fill_ellipse(300, 640, 46, 78, (150, 158, 172), rot=0.5)
    fill_ellipse(300, 640, 34, 62, (178, 186, 200), rot=0.5)
    fill_ellipse(292, 596, 30, 16, SUIT_BLUE, rot=0.5)
    # tail wagging up behind
    wavy_line(268, 640, 210, 540, 22, 1.2, 26, CORGI)
    fill_circle(208, 536, 20, CORGI_CREAM)
    # suit body
    fill_ellipse(360, 620, 150, 128, SUIT_SHADE, rot=-0.35)
    fill_ellipse(368, 612, 138, 116, SUIT, rot=-0.35)
    # chest panel + mission patch
    fill_ellipse(392, 600, 62, 46, (214, 228, 244), rot=-0.35)
    fill_circle(392, 600, 26, CUP_RED)
    fill_circle(392, 600, 19, (255, 214, 90))
    # little star on the patch
    star = [(392, 586), (396, 596), (406, 597), (398, 603),
            (401, 613), (392, 607), (383, 613), (386, 603),
            (378, 597), (388, 596)]
    fill_poly(star, CUP_RED)
    # belt
    thick_line(262, 668, 452, 600, 14, SUIT_BLUE)
    fill_circle(352, 636, 12, (255, 214, 90))
    # legs / boots
    fill_ellipse(300, 724, 44, 30, SUIT_SHADE, rot=-0.3)
    fill_ellipse(430, 700, 44, 30, SUIT_SHADE, rot=-0.3)
    fill_ellipse(296, 730, 40, 24, (210, 60, 50), rot=-0.3)
    fill_ellipse(426, 706, 40, 24, (210, 60, 50), rot=-0.3)
    # left arm reaching for the cup
    thick_line(430, 560, 560, 640, 34, SUIT)
    fill_circle(566, 644, 24, SUIT_SHADE)
    # right arm holding chopsticks up toward the mouth
    thick_line(330, 560, 470, 500, 34, SUIT)
    fill_circle(474, 498, 24, SUIT_SHADE)
    # ---- ears poking out of the helmet (the funny bit)
    fill_poly([(330, 372), (352, 300), (392, 356)], CORGI)
    fill_poly([(338, 360), (352, 314), (380, 350)], CORGI_DARK)
    fill_poly([(452, 352), (486, 288), (500, 366)], CORGI)
    fill_poly([(460, 350), (482, 306), (490, 358)], CORGI_DARK)
    # ---- helmet bubble
    fill_circle(hx, hy, 158, (226, 236, 244))
    fill_circle(hx, hy, 148, (190, 220, 240), alpha=0.55)
    # glass highlight
    fill_ellipse(hx - 62, hy - 70, 46, 26, (255, 255, 255), alpha=0.5,
                 rot=-0.6)
    fill_ellipse(hx + 66, hy + 74, 30, 14, (255, 255, 255), alpha=0.28,
                 rot=-0.6)
    # ---- corgi face inside the helmet
    fill_ellipse(hx, hy + 8, 108, 96, CORGI)
    fill_ellipse(hx, hy + 8, 92, 82, CORGI)
    # white blaze + muzzle
    fill_poly([(hx - 26, hy - 74), (hx + 26, hy - 74), (hx + 14, hy + 10),
               (hx - 14, hy + 10)], CORGI_CREAM)
    fill_ellipse(hx, hy + 52, 62, 40, CORGI_CREAM)
    fill_ellipse(hx, hy + 52, 50, 30, (255, 246, 226))
    # eyes: big, happy, looking up at the noodles
    for ex in (hx - 52, hx + 52):
        fill_ellipse(ex, hy - 6, 20, 26, (24, 18, 14))
        fill_circle(ex - 5, hy - 14, 7, (255, 255, 255))
        fill_circle(ex + 6, hy + 2, 3, (255, 255, 255))
    # happy eyebrows
    thick_line(hx - 70, hy - 44, hx - 34, hy - 52, 7, CORGI_DARK)
    thick_line(hx + 34, hy - 52, hx + 70, hy - 44, 7, CORGI_DARK)
    # nose + open smiling mouth with tongue
    fill_ellipse(hx, hy + 30, 24, 16, NOSE)
    fill_circle(hx - 7, hy + 26, 4, (90, 70, 60))
    fill_ellipse(hx, hy + 66, 44, 30, (120, 40, 48))
    fill_ellipse(hx, hy + 74, 30, 20, TONGUE)
    thick_line(hx - 34, hy + 44, hx + 34, hy + 44, 6, NOSE)
    # blush
    fill_ellipse(hx - 78, hy + 40, 18, 11, (240, 130, 120), alpha=0.55)
    fill_ellipse(hx + 78, hy + 40, 18, 11, (240, 130, 120), alpha=0.55)
    # helmet rim + chin strap
    ring(hx, hy, 158, 148, (255, 255, 255))
    ring(hx, hy, 158, 152, RING_DARK)
    thick_line(hx - 110, hy + 108, hx + 96, hy + 118, 10, SUIT_BLUE)


# ---------------------------------------------------------------- ramen
def draw_ramen():
    # the cup, floating tilted just below the chopsticks
    cx, cy = 640, 700
    cup = rot_pts([(cx - 78, cy - 46), (cx + 78, cy - 46),
                   (cx + 58, cy + 64), (cx - 58, cy + 64)], cx, cy, 0.22)
    fill_poly(cup, CUP_RED)
    rim = rot_pts([(cx - 82, cy - 52), (cx + 82, cy - 52),
                   (cx + 78, cy - 34), (cx - 78, cy - 34)], cx, cy, 0.22)
    fill_poly(rim, CUP_CREAM)
    fill_ellipse(cx, cy - 42, 78, 16, (255, 244, 220), rot=0.22)
    fill_ellipse(cx, cy - 42, 62, 11, (255, 226, 160), rot=0.22)
    # label on the cup
    fill_poly(rot_pts([(cx - 58, cy - 8), (cx + 58, cy - 8),
                       (cx + 52, cy + 34), (cx - 52, cy + 34)],
                      cx, cy, 0.22), CUP_CREAM)
    fill_circle(cx, cy + 12, 16, CUP_RED)
    # noodles spilling out of the cup toward the corgi's mouth
    wavy_line(cx - 30, cy - 48, 500, 520, 16, 2.2, 12, NOODLE, 0.4)
    wavy_line(cx + 10, cy - 52, 520, 540, 20, 1.8, 12, NOODLE_DARK, 1.2)
    wavy_line(cx + 44, cy - 44, 548, 560, 14, 2.6, 10, NOODLE, 2.0)
    # one noodle strand caught on the chopsticks, flying to the mouth
    wavy_line(560, 430, 452, 500, 12, 1.5, 10, NOODLE, 0.8)
    wavy_line(586, 452, 470, 516, 10, 2.0, 9, NOODLE_DARK, 2.4)
    # chopsticks held by the right paw, crossed, reaching the mouth
    # (drawn last so they sit on top of the noodles)
    thick_line(478, 496, 566, 414, 11, CHOP)
    thick_line(488, 510, 592, 444, 11, (120, 76, 34))
    # steam curls
    wavy_line(cx - 20, cy - 60, cx - 60, cy - 150, 14, 1.6, 8,
              (255, 255, 255), 0.2)
    wavy_line(cx + 30, cy - 62, cx + 70, cy - 150, 12, 1.4, 8,
              (255, 255, 255), 0.2)
    # weightless bits: noodle curls and broth droplets drifting away
    rnd = random.Random(99)
    for _ in range(14):
        bx = rnd.randint(560, 900)
        by = rnd.randint(560, 900)
        if rnd.random() < 0.5:
            fill_circle(bx, by, rnd.randint(4, 8), NOODLE)
        else:
            fill_circle(bx, by, rnd.randint(3, 6), (255, 220, 140))
    for (bx, by, r) in [(760, 560, 9), (820, 640, 7), (700, 830, 8)]:
        fill_circle(bx, by, r, NOODLE)
        fill_circle(bx - 3, by - 3, 3, NOODLE_DARK)


# ---------------------------------------------------------------- caption
# 5x7 font, only the glyphs we need: S L U R P !
FONT = {
    "S": ["01110", "10001", "10000", "01110", "00001", "10001", "01110"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
}


def draw_text(x, y, text, scale, c):
    for ch_i, ch in enumerate(text):
        glyph = FONT.get(ch)
        if glyph is None:
            continue
        ox = x + ch_i * 6 * scale
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    fill_rect(ox + gx * scale, y + gy * scale,
                              ox + (gx + 1) * scale, y + (gy + 1) * scale, c)


def draw_bubble():
    # rounded speech bubble near the corgi's mouth: "SLURP!"
    bx, by, bw, bh = 120, 300, 240, 92
    fill_ellipse(bx + 16, by + 16, 16, 16, (255, 255, 255))
    fill_ellipse(bx + bw - 16, by + 16, 16, 16, (255, 255, 255))
    fill_ellipse(bx + 16, by + bh - 16, 16, 16, (255, 255, 255))
    fill_ellipse(bx + bw - 16, by + bh - 16, 16, 16, (255, 255, 255))
    fill_rect(bx + 16, by, bx + bw - 16, by + bh, (255, 255, 255))
    fill_rect(bx, by + 16, bx + bw, by + bh - 16, (255, 255, 255))
    # bubble tail pointing at the corgi
    fill_poly([(bx + 150, by + bh - 6), (bx + 210, by + bh - 6),
               (bx + 236, by + bh + 44)], (255, 255, 255))
    # outline
    draw_text(bx + 34, by + 26, "SLURP!", 5, INK)


def main():
    draw_background()
    draw_window_and_earth()
    draw_corgi()
    draw_ramen()
    draw_bubble()
    try:
        out = "/output/entry.png"
        os.makedirs("/output", exist_ok=True)
    except OSError:
        out = "entry.png"
    size = write_png(out, canvas, W, H)
    print(f"wrote {out} {size} bytes")


if __name__ == "__main__":
    main()
