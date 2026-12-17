#!/usr/bin/env python3
"""World's Worst Alarm Clock: Wake the Cat.

Pure standard-library rasterizer. Draws one caption-free 1024x1024 PNG:
a frantic little alarm clock doing everything it can to wake a blissfully
asleep orange cat. No text, letters, or numbers anywhere in the picture.
"""
import math
import os
import struct
import zlib

SIZE = 1024
SS = 2  # supersampling factor for anti-aliasing
W = SIZE * SS
H = SIZE * SS


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else int(v)


class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def blend(self, x, y, color, alpha=1.0):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            if alpha >= 1.0:
                self.buf[i], self.buf[i + 1], self.buf[i + 2] = color
            else:
                a = alpha
                self.buf[i] = clamp(self.buf[i] * (1 - a) + color[0] * a)
                self.buf[i + 1] = clamp(self.buf[i + 1] * (1 - a) + color[1] * a)
                self.buf[i + 2] = clamp(self.buf[i + 2] * (1 - a) + color[2] * a)

    def _bbox(self, x0, y0, x1, y1):
        return (max(0, int(math.floor(min(x0, x1) * SS))),
                max(0, int(math.floor(min(y0, y1) * SS))),
                min(W - 1, int(math.ceil(max(x0, x1) * SS))),
                min(H - 1, int(math.ceil(max(y0, y1) * SS))))

    def gradient(self, top, bottom, y_split=1024):
        for y in range(H):
            t = min(1.0, (y / SS) / y_split)
            c = tuple(clamp(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            row = bytes(c) * W
            self.buf[y * W * 3:(y + 1) * W * 3] = row

    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        bx0, by0, bx1, by1 = self._bbox(x0, y0, x1, y1)
        for y in range(by0, by1 + 1):
            for x in range(bx0, bx1 + 1):
                self.blend(x, y, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
        r = max(rx, ry)
        bx0, by0, bx1, by1 = self._bbox(cx - r, cy - r, cx + r, cy + r)
        cosr, sinr = math.cos(rot), math.sin(rot)
        for y in range(by0, by1 + 1):
            dy = y / SS - cy
            for x in range(bx0, bx1 + 1):
                dx = x / SS - cx
                u = dx * cosr + dy * sinr
                v = -dx * sinr + dy * cosr
                if (u / rx) ** 2 + (v / ry) ** 2 <= 1.0:
                    self.blend(x, y, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        bx0, by0, bx1, by1 = self._bbox(min(xs), min(ys), max(xs), max(ys))
        n = len(pts)
        for y in range(by0, by1 + 1):
            py = y / SS
            for x in range(bx0, bx1 + 1):
                px = x / SS
                inside = False
                j = n - 1
                for i in range(n):
                    xi, yi = pts[i]
                    xj, yj = pts[j]
                    if (yi > py) != (yj > py):
                        if px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                            inside = not inside
                    j = i
                if inside:
                    self.blend(x, y, color, alpha)

    def line(self, x0, y0, x1, y1, width, color, alpha=1.0):
        r = width / 2
        bx0, by0, bx1, by1 = self._bbox(min(x0, x1) - r, min(y0, y1) - r,
                                        max(x0, x1) + r, max(y0, y1) + r)
        dx, dy = x1 - x0, y1 - y0
        length2 = dx * dx + dy * dy or 1.0
        for y in range(by0, by1 + 1):
            py = y / SS
            for x in range(bx0, bx1 + 1):
                px = x / SS
                t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / length2))
                ddx = px - (x0 + t * dx)
                ddy = py - (y0 + t * dy)
                if ddx * ddx + ddy * ddy <= r * r:
                    self.blend(x, y, color, alpha)

    def polyline(self, pts, width, color, alpha=1.0):
        for a, b in zip(pts, pts[1:]):
            self.line(a[0], a[1], b[0], b[1], width, color, alpha)

    def arc(self, cx, cy, radius, width, a0, a1, color, alpha=1.0):
        """Thick arc; angles in radians, measured clockwise from +x axis
        (screen coordinates, y down). Sweeps from a0 to a1 increasing."""
        r = radius + width / 2
        bx0, by0, bx1, by1 = self._bbox(cx - r, cy - r, cx + r, cy + r)
        while a1 < a0:
            a1 += 2 * math.pi
        for y in range(by0, by1 + 1):
            py = y / SS - cy
            for x in range(bx0, bx1 + 1):
                px = x / SS - cx
                d = math.hypot(px, py)
                if abs(d - radius) <= width / 2:
                    ang = math.atan2(py, px)
                    while ang < a0:
                        ang += 2 * math.pi
                    if ang <= a1:
                        self.blend(x, y, color, alpha)

    def curve(self, pts, width, color, alpha=1.0):
        """Smooth curve through points via Catmull-Rom sampling."""
        if len(pts) < 3:
            self.polyline(pts, width, color, alpha)
            return
        ext = [pts[0]] + list(pts) + [pts[-1]]
        sampled = []
        for i in range(len(ext) - 3):
            p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
            steps = 24
            for s in range(steps):
                t = s / steps
                t2, t3 = t * t, t * t * t
                x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                           (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                           (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
                y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                           (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                           (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
                sampled.append((x, y))
        sampled.append(pts[-1])
        self.polyline(sampled, width, color, alpha)

    def teardrop(self, cx, cy, size, color, alpha=1.0, tilt=0.0):
        """Sweat drop: circle bottom + tapered top."""
        self.circle(cx, cy + size * 0.25, size * 0.55, color, alpha)
        tip = (cx + math.sin(tilt) * size * 1.15, cy - size * 1.05)
        left = (cx - size * 0.52, cy + size * 0.28)
        right = (cx + size * 0.52, cy + size * 0.28)
        self.polygon([left, tip, right], color, alpha)

    def star(self, cx, cy, r, color, alpha=1.0):
        pts = []
        for i in range(8):
            ang = i * math.pi / 4 - math.pi / 2
            rad = r if i % 2 == 0 else r * 0.38
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        self.polygon(pts, color, alpha)

    def downsample(self):
        out = bytearray(SIZE * SIZE * 3)
        for y in range(SIZE):
            for x in range(SIZE):
                i = (y * SIZE + x) * 3
                for ch in range(3):
                    total = 0
                    for dy in range(SS):
                        base = ((y * SS + dy) * W + x * SS) * 3 + ch
                        for dx in range(SS):
                            total += self.buf[base + dx * 3]
                    out[i + ch] = total // (SS * SS)
        return bytes(out)


def write_png(path, pixels):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return c

    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw.extend(pixels[y * stride:(y + 1) * stride])
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


# Palette
WALL_TOP = (58, 52, 96)
WALL_BOT = (112, 82, 116)
FLOOR = (74, 54, 78)
MOON = (250, 226, 160)
STAR = (255, 240, 200)
RUG = (66, 130, 140)
RUG_DARK = (52, 106, 116)
CUSHION = (88, 158, 160)
CUSHION_DARK = (70, 134, 138)
BLANKET = (96, 140, 196)
BLANKET_DOT = (150, 188, 232)
CAT = (244, 150, 62)
CAT_LIGHT = (252, 196, 128)
CAT_CREAM = (255, 230, 196)
CAT_STRIPE = (214, 104, 40)
PINK = (244, 130, 150)
DARK = (52, 36, 44)
CLOCK_RED = (216, 64, 64)
CLOCK_DARK = (168, 42, 50)
FACE = (255, 246, 224)
GOLD = (246, 190, 74)
GOLD_DARK = (214, 150, 44)
SWEAT = (140, 205, 245)
WHITE = (255, 255, 255)


def draw(c):
    # --- Room: night wall, floor, moon window glow, stars ---
    c.gradient(WALL_TOP, WALL_BOT, y_split=800)
    c.rect(0, 800, 1024, 1024, FLOOR)
    c.rect(0, 792, 1024, 806, (90, 66, 92))
    # floor boards hint
    for fx in (120, 340, 560, 780):
        c.line(fx, 812, fx - 40, 1024, 5, (62, 44, 68), 0.7)

    # moon + halo (top right, cat sleeps under it)
    c.circle(858, 150, 118, MOON, 0.16)
    c.circle(858, 150, 84, MOON)
    c.circle(826, 128, 16, (236, 204, 132))
    c.circle(884, 176, 12, (236, 204, 132))
    c.circle(872, 118, 9, (236, 204, 132))
    for sx, sy, sr in [(90, 110, 16), (210, 70, 12), (350, 130, 14),
                       (500, 66, 11), (640, 120, 15), (60, 280, 11),
                       (700, 60, 10), (960, 320, 12), (430, 210, 9)]:
        c.star(sx, sy, sr, STAR, 0.9)

    # --- Rug + cushion bed ---
    c.ellipse(560, 856, 470, 128, RUG_DARK)
    c.ellipse(560, 844, 452, 118, RUG)
    c.ellipse(560, 844, 360, 88, RUG_DARK, 0.55)
    c.ellipse(600, 782, 372, 108, CUSHION_DARK)
    c.ellipse(600, 764, 368, 104, CUSHION)
    # cushion buttons
    for bx, by in [(330, 772), (600, 800), (862, 766)]:
        c.circle(bx, by, 10, CUSHION_DARK)

    # soft shadow under cat
    c.ellipse(620, 796, 330, 62, (40, 60, 70), 0.35)

    # sound waves from the clock, fading out before they reach the cat
    # (drawn before the cat so its body occludes the far ends)
    for radius, alpha in [(172, 0.8), (216, 0.5), (260, 0.28)]:
        c.arc(196, 540, radius, 13, math.radians(-50), math.radians(50),
              GOLD, alpha)

    # --- The cat: huge, curled, utterly asleep (right of frame) ---
    # tail wrapping around the front, drawn first so body overlaps its base
    c.arc(640, 640, 292, 74, math.radians(18), math.radians(158), CAT)
    c.arc(640, 640, 292, 74, math.radians(18), math.radians(46), CAT_LIGHT)
    for ang in (58, 84, 110, 136):
        a = math.radians(ang)
        x0 = 640 + 258 * math.cos(a)
        y0 = 640 + 258 * math.sin(a)
        x1 = 640 + 326 * math.cos(a)
        y1 = 640 + 326 * math.sin(a)
        c.line(x0, y0, x1, y1, 20, CAT_STRIPE)
    # tail tip tuft
    tip_a = math.radians(160)
    c.circle(640 + 292 * math.cos(tip_a), 640 + 292 * math.sin(tip_a), 40, CAT_LIGHT)

    # body: big round loaf
    c.ellipse(652, 622, 308, 216, CAT)
    c.ellipse(652, 660, 262, 168, CAT_LIGHT, 0.55)
    # back stripes
    for sx, sy, ln, rot in [(700, 452, 74, 0.25), (800, 478, 80, 0.45),
                            (886, 540, 72, 0.7), (606, 438, 64, 0.05)]:
        c.ellipse(sx, sy, 17, ln / 2, CAT_STRIPE, 0.9, rot=rot)
    # haunch curve
    c.arc(800, 640, 150, 10, math.radians(-70), math.radians(80), CAT_STRIPE, 0.55)

    # blanket draped over the lower body (clock is yanking its corner)
    c.polygon([(468, 690), (700, 636), (910, 678), (946, 724),
               (940, 792), (896, 824), (700, 852), (500, 820)], BLANKET)
    c.curve([(468, 690), (700, 636), (936, 690)], 16, BLANKET_DOT)
    for dx, dy in [(580, 730), (700, 712), (820, 738), (640, 788),
                   (770, 798), (884, 788), (536, 786)]:
        c.circle(dx, dy, 15, BLANKET_DOT, 0.85)
    # stretched blanket corner pulled toward the clock
    c.polygon([(486, 696), (368, 700), (506, 786)], BLANKET)
    c.circle(368, 700, 15, BLANKET)

    # front paw draped over the blanket edge, utterly relaxed
    c.ellipse(520, 716, 66, 36, CAT, rot=0.5)
    c.ellipse(486, 742, 34, 26, CAT_CREAM, rot=0.5)
    for tx in (-14, 2, 18):
        c.line(486 + tx, 726, 482 + tx, 748, 6, CAT_STRIPE)

    # head resting on the cushion, turned toward viewer-left
    c.ellipse(452, 566, 168, 148, CAT)
    # ears (one flopped, because of course)
    c.polygon([(336, 486), (318, 372), (430, 442)], CAT)
    c.polygon([(348, 468), (340, 402), (404, 444)], PINK)
    c.polygon([(520, 438), (612, 368), (600, 492)], CAT)
    c.polygon([(536, 446), (588, 400), (582, 472)], PINK)
    # forehead stripes
    for sx in (420, 456, 492):
        c.line(sx, 438, sx - 4, 484, 15, CAT_STRIPE)
    # muzzle
    c.ellipse(430, 626, 96, 66, CAT_CREAM)
    c.ellipse(372, 612, 52, 40, CAT_CREAM)
    c.ellipse(488, 612, 52, 40, CAT_CREAM)
    # nose + tiny contented mouth
    c.polygon([(414, 596), (450, 596), (432, 618)], PINK)
    c.arc(416, 614, 18, 7, math.radians(15), math.radians(150), DARK)
    c.arc(448, 614, 18, 7, math.radians(30), math.radians(165), DARK)
    # closed happy eyes: deep downward curves
    c.arc(356, 540, 34, 11, math.radians(18), math.radians(162), DARK)
    c.arc(512, 540, 34, 11, math.radians(18), math.radians(162), DARK)
    # rosy cheeks
    c.ellipse(322, 604, 30, 18, PINK, 0.55)
    c.ellipse(546, 604, 30, 18, PINK, 0.55)
    # whiskers, drooping with sleep
    for wy, bend in [(596, 26), (622, 40)]:
        c.curve([(330, wy), (252, wy + bend * 0.4), (196, wy + bend)], 6, WHITE, 0.85)
        c.curve([(534, wy), (612, wy + bend * 0.4), (668, wy + bend)], 6, WHITE, 0.85)
    # sleep drool bubble at the corner of the mouth
    c.circle(472, 648, 30, SWEAT, 0.45)
    c.circle(461, 637, 9, WHITE, 0.8)
    c.circle(500, 618, 15, SWEAT, 0.35)
    c.circle(495, 612, 5, WHITE, 0.8)

    # --- The alarm clock: small, red, having the worst morning ever ---
    cx, cy = 196, 540  # clock center, leaning toward the cat
    # legs braced, leaning in
    c.line(cx - 58, cy + 104, cx - 96, cy + 196, 26, CLOCK_DARK)
    c.line(cx + 52, cy + 108, cx + 108, cy + 188, 26, CLOCK_DARK)
    c.ellipse(cx - 104, cy + 202, 34, 15, DARK)
    c.ellipse(cx + 118, cy + 194, 34, 15, DARK)
    # shadow
    c.ellipse(cx + 6, cy + 216, 140, 24, (40, 34, 56), 0.4)

    # far arm: hauling on the blanket corner with both-hand desperation
    c.curve([(cx + 96, cy + 62), (296, 682), (364, 698)], 30, CLOCK_RED)
    c.circle(368, 700, 26, FACE)
    c.arc(368, 700, 26, 7, math.radians(-80), math.radians(200), CLOCK_DARK)

    # bells on top, mid-shake; one has already given up and fallen off
    c.line(cx - 62, cy - 108, cx - 104, cy - 168, 16, GOLD_DARK)
    c.ellipse(cx - 122, cy - 186, 58, 40, GOLD, rot=-0.6)
    c.ellipse(cx - 122, cy - 186, 58, 40, GOLD_DARK, 0.0, rot=-0.6)
    c.arc(cx - 122, cy - 186, 52, 8, math.radians(120), math.radians(300),
          GOLD_DARK, 0.8)
    c.line(cx + 66, cy - 106, cx + 96, cy - 150, 16, GOLD_DARK)
    c.circle(cx + 104, cy - 158, 15, GOLD_DARK)  # bare hammer stub, bell gone
    # motion arcs around the surviving bell
    for radius, alpha in [(80, 0.9), (106, 0.55)]:
        c.arc(cx - 122, cy - 186, radius, 10, math.radians(150),
              math.radians(285), GOLD, alpha)
        c.arc(cx - 122, cy - 186, radius, 10, math.radians(-38),
              math.radians(38), GOLD, alpha)
    # the fallen bell on the floor, clear of the cat's tail
    c.ellipse(148, 914, 52, 34, GOLD, rot=0.35)
    c.arc(148, 914, 46, 8, math.radians(160), math.radians(340), GOLD_DARK, 0.8)
    c.circle(148, 894, 11, GOLD_DARK)
    c.arc(148, 910, 74, 8, math.radians(200), math.radians(320), GOLD, 0.5)

    # body
    c.circle(cx, cy, 132, CLOCK_RED)
    c.circle(cx, cy, 132, CLOCK_DARK, 0.0)
    c.arc(cx, cy, 124, 12, math.radians(40), math.radians(200), CLOCK_DARK, 0.65)
    c.circle(cx, cy, 108, FACE)
    # tick marks only — no numerals, ever
    for i in range(12):
        a = i * math.pi / 6
        big = i % 3 == 0
        r0 = 84 if big else 92
        c.line(cx + r0 * math.cos(a), cy + r0 * math.sin(a),
               cx + 100 * math.cos(a), cy + 100 * math.sin(a),
               9 if big else 6, CLOCK_DARK)
    # hands flung wide in alarm
    c.line(cx, cy, cx - 8, cy - 78, 13, DARK)
    c.line(cx, cy, cx + 66, cy + 34, 11, DARK)
    c.circle(cx, cy, 13, CLOCK_RED)

    # strained face over the dial: squeezed-shut eyes, open shouting mouth
    c.polyline([(cx - 66, cy - 44), (cx - 38, cy - 28), (cx - 66, cy - 12)],
               11, DARK)
    c.polyline([(cx + 66, cy - 44), (cx + 38, cy - 28), (cx + 66, cy - 12)],
               11, DARK)
    c.ellipse(cx, cy + 52, 30, 38, (122, 44, 52))
    c.ellipse(cx, cy + 72, 19, 15, PINK)
    c.ellipse(cx - 74, cy + 34, 20, 13, PINK, 0.7)
    c.ellipse(cx + 74, cy + 34, 20, 13, PINK, 0.7)
    # near arm raised, waving a tiny flag of surrender... no: shaking a fist
    c.curve([(cx - 108, cy + 30), (cx - 168, cy - 30), (cx - 150, cy - 104)],
            30, CLOCK_RED)
    c.circle(cx - 148, cy - 116, 27, FACE)
    c.arc(cx - 148, cy - 116, 27, 7, math.radians(60), math.radians(330),
          CLOCK_DARK)

    # sweat flying everywhere
    for sx, sy, ss, tilt in [(cx - 138, cy - 196, 24, -0.5),
                             (cx - 96, cy - 238, 19, -0.35),
                             (cx - 172, cy - 60, 17, -0.8),
                             (cx - 160, cy + 66, 18, -0.8),
                             (cx + 60, cy - 214, 16, 0.3)]:
        c.teardrop(sx, sy, ss, SWEAT, 0.95, tilt)
        c.circle(sx - ss * 0.2, sy + ss * 0.3, ss * 0.16, WHITE, 0.9)

    # exhausted wobble lines at the clock's feet
    for wx in (cx - 130, cx + 140):
        c.arc(wx, cy + 210, 34, 7, math.radians(195), math.radians(345),
              STAR, 0.5)


def main():
    canvas = Canvas()
    draw(canvas)
    pixels = canvas.downsample()
    out = os.environ.get("OUTPUT_PATH", "/output/entry.png")
    write_png(out, pixels)
    print(f"wrote {out} ({SIZE}x{SIZE})")


if __name__ == "__main__":
    main()
