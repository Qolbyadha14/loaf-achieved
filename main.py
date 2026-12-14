#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted robot's first sourdough.

One deterministic, stdlib-only picture: a tiny earnest kitchen robot,
face and apron dusted white, hoists a hilariously lopsided sourdough
overhead like a trophy -- one glowing eye squinting with pride while
the loaf's heavy side sags toward the edge of the board. A small
scanline rasteriser renders at 2x and box-downscales; a zlib PNG
writer emits /output/entry.png (argv[1] or $MAKEFUN_OUTPUT_DIR
redirects it for local testing). No network, random, clock or model.
"""
import math
import os
import struct
import sys
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS
H = SIZE * SS


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """RGB framebuffer, scanline-span fills, coords in 1024-space."""

    def __init__(self, colour):
        self.px = bytearray(bytes(colour) * (W * H))

    def _span(self, y, x0, x1, colour, alpha=255):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        row = y * W * 3
        if alpha >= 255:
            self.px[row + x0 * 3:row + (x1 + 1) * 3] = \
                bytes(colour) * (x1 - x0 + 1)
        else:
            inv = 255 - alpha
            for x in range(x0, x1 + 1):
                i = row + x * 3
                self.px[i] = (colour[0] * alpha + self.px[i] * inv) // 255
                self.px[i + 1] = (colour[1] * alpha
                                  + self.px[i + 1] * inv) // 255
                self.px[i + 2] = (colour[2] * alpha
                                  + self.px[i + 2] * inv) // 255

    def rect(self, x, y, w, h, colour, alpha=255):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self._span(yy, x * SS, (x + w) * SS - 1, colour, alpha)

    def vgrad(self, x, y, w, h, top, bottom):
        for yy in range(int(y * SS), int((y + h) * SS)):
            t = (yy / SS - y) / max(h, 1)
            self._span(yy, x * SS, (x + w) * SS - 1, mix(top, bottom, t))

    def ellipse(self, cx, cy, rx, ry, colour, alpha=255):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = ((yy / SS) - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self._span(yy, (cx - dx) * SS, (cx + dx) * SS - 1,
                       colour, alpha)

    def circle(self, cx, cy, r, colour, alpha=255):
        self.ellipse(cx, cy, r, r, colour, alpha)

    def polygon(self, points, colour, alpha=255):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    xs.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, xs[i], xs[i + 1] - 1, colour, alpha)

    def line(self, x0, y0, x1, y1, width, colour, alpha=255):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * SS))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2, colour, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, colour, alpha=255):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 4))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], width, colour, alpha)
            prev = p

    def rrect(self, x, y, w, h, r, colour, alpha=255):
        self.rect(x + r, y, w - 2 * r, h, colour, alpha)
        self.rect(x, y + r, w, h - 2 * r, colour, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, colour, alpha)

    def smooth(self, points, colour, alpha=255, rounds=3):
        pts = list(points)
        for _ in range(rounds):
            out = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                out.append((x0 * 0.75 + x1 * 0.25, y0 * 0.75 + y1 * 0.25))
                out.append((x0 * 0.25 + x1 * 0.75, y0 * 0.25 + y1 * 0.75))
            pts = out
        self.polygon(pts, colour, alpha)

    def glow(self, cx, cy, r, colour, alpha=70):
        for i in range(6, 0, -1):
            self.circle(cx, cy, r * i / 6, colour, alpha // 3)


def draw():
    c = Canvas((247, 214, 170))
    # --- warm kitchen, kept simple so the joke reads at a glance ---
    c.vgrad(0, 0, 1024, 800, (252, 226, 185), (240, 190, 138))
    c.vgrad(0, 800, 1024, 224, (176, 112, 70), (140, 84, 52))
    c.rect(0, 792, 1024, 14, (196, 132, 84))
    for x in range(60, 1024, 190):  # floorboards
        c.line(x, 812, x - 46, 1024, 5, (124, 74, 46), 120)
    c.glow(512, 430, 470, (255, 238, 200), 60)

    # arched morning window, left
    c.rrect(64, 92, 238, 372, 110, (146, 96, 62))
    c.rrect(82, 110, 202, 336, 92, (255, 236, 190))
    c.circle(150, 196, 44, (255, 205, 110))
    c.ellipse(150, 196, 70, 70, (255, 220, 140), 90)
    c.ellipse(216, 302, 60, 30, (250, 214, 160))
    c.ellipse(140, 358, 50, 26, (246, 202, 148))
    c.rect(176, 110, 14, 336, (146, 96, 62))
    c.rect(82, 272, 202, 14, (146, 96, 62))

    # shelf with two jars, right
    c.rect(712, 252, 248, 18, (150, 98, 64))
    c.rect(730, 270, 14, 34, (128, 82, 54))
    c.rect(918, 270, 14, 34, (128, 82, 54))
    for jx, jc in ((756, (196, 84, 64)), (842, (90, 140, 132))):
        c.rrect(jx, 176, 62, 76, 16, jc)
        c.rrect(jx + 8, 160, 46, 20, 8, (120, 76, 50))
        c.rect(jx + 10, 196, 12, 44, (255, 255, 255), 70)
    # hanging lamp
    c.line(880, 0, 880, 84, 7, (110, 72, 48))
    c.polygon([(824, 140), (936, 140), (902, 82), (858, 82)], (196, 84, 64))
    c.glow(880, 168, 92, (255, 214, 130), 80)
    c.circle(880, 146, 17, (255, 226, 150))

    # little oven glow, right background
    c.rrect(776, 560, 196, 238, 26, (122, 84, 66))
    c.rrect(800, 596, 148, 128, 58, (74, 48, 44))
    c.ellipse(874, 690, 56, 30, (244, 140, 62))
    c.ellipse(874, 700, 36, 19, (255, 190, 92))
    c.circle(820, 576, 8, (60, 44, 40))
    c.circle(874, 576, 8, (60, 44, 40))
    c.circle(928, 576, 8, (60, 44, 40))
    c.line(806, 744, 942, 744, 11, (196, 168, 142))  # oven door handle
    c.line(806, 744, 806, 724, 9, (160, 132, 108))
    c.line(942, 744, 942, 724, 9, (160, 132, 108))

    # soft ground shadow
    c.ellipse(512, 932, 300, 46, (110, 62, 38), 110)
    c.ellipse(512, 928, 230, 34, (96, 52, 32), 110)

    teal = (62, 148, 148)
    teal_dark = (40, 108, 114)
    cream = (255, 243, 222)
    flour = (255, 252, 246)

    # --- arms first (behind board, in front of kitchen) ---
    # left arm reaches high, right arm strains lower under the sag
    c.line(372, 668, 306, 470, 58, teal_dark)
    c.line(306, 470, 330, 252, 52, teal)
    c.circle(306, 470, 34, teal_dark)
    c.circle(306, 470, 15, (244, 170, 70))  # elbow bolt
    c.line(654, 668, 734, 500, 58, teal_dark)
    c.line(734, 500, 706, 298, 52, teal)
    c.circle(734, 500, 34, teal_dark)
    c.circle(734, 500, 15, (244, 170, 70))
    # segmented-arm rings, so the limbs read as robot arms
    for rx, ry in ((318, 392), (326, 322), (722, 424), (714, 356)):
        c.line(rx - 24, ry, rx + 24, ry - 6, 8, teal_dark, 170)
    # floury cuffs
    c.circle(330, 268, 31, flour)
    c.circle(706, 312, 31, flour)

    # --- legs and shoes, one tiptoe with effort ---
    c.line(452, 828, 438, 900, 52, teal_dark)
    c.line(576, 828, 606, 888, 52, teal_dark)
    c.ellipse(424, 916, 62, 26, (216, 96, 56))
    c.ellipse(424, 904, 56, 20, (232, 116, 68))
    c.ellipse(632, 902, 58, 24, (216, 96, 56))
    c.ellipse(632, 890, 52, 18, (232, 116, 68))

    # --- body: round teal belly leaning back under the trophy ---
    c.ellipse(512, 716, 178, 168, teal_dark)
    c.ellipse(504, 704, 172, 162, teal)
    c.ellipse(452, 630, 92, 76, (112, 188, 182), 150)  # sheen
    # apron, dusted white, red straps
    c.line(430, 590, 512, 640, 20, (196, 74, 60))
    c.line(596, 590, 512, 640, 20, (196, 74, 60))
    c.smooth([(420, 632), (606, 632), (636, 836), (392, 836)],
             (250, 238, 214))
    c.smooth([(420, 632), (606, 632), (616, 700), (410, 700)],
             flour, 170)
    c.rrect(462, 742, 104, 78, 14, (240, 222, 192))
    c.line(462, 742, 566, 742, 7, (206, 178, 142))
    # red apron trim + flour smears
    c.line(424, 648, 398, 826, 9, (196, 74, 60), 200)
    c.line(602, 648, 630, 826, 9, (196, 74, 60), 200)
    c.ellipse(452, 716, 26, 20, flour, 185)
    c.line(474, 742, 554, 742, 5, (206, 178, 142), 160)  # pocket stitch
    for sx in range(474, 556, 16):
        c.line(sx, 756, sx + 8, 756, 4, (196, 164, 124), 170)
    c.ellipse(584, 796, 44, 24, flour, 190)
    c.ellipse(428, 812, 36, 18, flour, 170)
    c.circle(512, 660, 13, (216, 96, 56))  # apron button

    # --- head: big cream face, the charm centre ---
    c.circle(512, 470, 178, teal_dark)
    c.circle(504, 460, 172, teal)
    c.ellipse(446, 382, 92, 62, (124, 196, 190), 140)  # dome sheen
    # ear dials with bolt crosses
    for ex in (332, 692):
        c.circle(ex, 478, 36, (216, 96, 56))
        c.circle(ex, 478, 21, (240, 170, 84))
        c.line(ex - 13, 478, ex + 13, 478, 7, (160, 74, 42))
        c.line(ex, 465, ex, 491, 7, (160, 74, 42))
        c.circle(ex, 478, 6, (255, 226, 170))
    # dome seam + rivets: a manufactured head, not a plush toy
    c.arc(512, 470, 164, 164, math.pi * 1.18, math.pi * 1.82, 6,
          teal_dark, 150)
    for rx, ry in ((392, 356), (512, 312), (632, 356)):
        c.circle(rx, ry, 7, (244, 200, 120))
    # apron straps over the shoulders + a little chest lamp
    c.line(446, 612, 472, 682, 18, (196, 74, 60))
    c.line(580, 612, 554, 682, 18, (196, 74, 60))
    c.glow(512, 662, 34, (255, 196, 96), 80)
    c.circle(512, 662, 15, (244, 170, 70))
    c.circle(507, 657, 5, (255, 240, 200))
    # face plate
    c.ellipse(512, 486, 142, 126, cream)
    c.ellipse(512, 500, 142, 112, (255, 236, 210))
    # flour dusting across forehead and one cheek
    c.ellipse(452, 398, 78, 34, flour, 225)
    c.ellipse(560, 386, 52, 24, flour, 200)
    c.ellipse(398, 520, 42, 56, flour, 185)
    c.ellipse(622, 448, 30, 40, flour, 160)
    for fx, fy, fr in ((430, 430, 9), (586, 420, 7), (470, 372, 8),
                       (640, 520, 8), (392, 452, 7)):
        c.circle(fx, fy, fr, flour, 220)
    # rosy cheeks
    c.ellipse(412, 540, 34, 20, (248, 150, 128), 175)
    c.ellipse(614, 540, 34, 20, (248, 150, 128), 175)
    # brows: raised, hopeful
    c.arc(452, 452, 44, 30, math.pi * 1.12, math.pi * 1.88, 11, teal_dark)
    c.arc(576, 452, 44, 30, math.pi * 1.12, math.pi * 1.88, 11, teal_dark)
    # left eye: glowing amber, squinting with pride under a heavy lid
    c.glow(452, 486, 58, (255, 190, 80), 90)
    c.ellipse(452, 488, 40, 34, (255, 196, 84))
    c.ellipse(452, 492, 24, 21, (146, 78, 30))
    c.circle(444, 480, 9, (255, 248, 225))
    c.smooth([(408, 462), (452, 446), (498, 462), (496, 486),
              (452, 474), (410, 486)], teal)  # proud squint lid
    c.arc(452, 486, 42, 34, math.pi * 1.05, math.pi * 1.95, 8, teal_dark)
    # right eye: round, looking up at the loaf in wonder
    c.ellipse(576, 486, 38, 42, (255, 255, 255))
    c.circle(582, 472, 21, (38, 70, 78))
    c.circle(590, 462, 8, (255, 255, 255))
    c.circle(574, 484, 4, (255, 255, 255), 200)
    # nose + small open proud smile
    c.ellipse(514, 528, 11, 8, (232, 150, 96))
    c.smooth([(474, 552), (514, 584), (556, 552), (546, 540),
              (514, 560), (484, 540)], (120, 58, 48))
    c.ellipse(514, 566, 22, 10, (232, 116, 104))
    c.arc(514, 548, 42, 30, math.pi * 0.12, math.pi * 0.88, 7, (120, 58, 48))

    # --- the board, tilted: high on the left, dipping on the right ---
    board = [(232, 244), (798, 298), (792, 336), (226, 282)]
    c.polygon([(x, y + 18) for x, y in board], (122, 78, 48))
    c.polygon(board, (202, 146, 92))
    c.line(254, 260, 778, 312, 6, (164, 110, 66), 160)
    c.line(248, 276, 782, 328, 5, (226, 176, 118), 150)
    # hands gripping the board edge, fingers over the top
    for hx, hy in ((330, 264), (706, 314)):
        c.circle(hx, hy, 30, teal)
        for fx in (-20, 0, 20):
            c.ellipse(hx + fx, hy - 22, 10, 16, teal)
            c.ellipse(hx + fx, hy - 30, 9, 9, flour, 200)

    # --- the loaf: tall proud dome, heavy side sagging off the board ---
    crust = (196, 118, 54)
    crust_dark = (156, 84, 38)
    loaf = [(300, 254), (306, 176), (372, 110), (478, 82), (590, 104),
            (688, 150), (752, 216), (768, 284), (742, 358), (690, 384),
            (648, 348), (600, 310), (470, 288), (356, 280)]
    c.smooth([(x + 8, y + 14) for x, y in loaf], crust_dark)
    c.smooth(loaf, crust)
    inner = [(330, 242), (342, 178), (398, 126), (486, 104), (582, 124),
             (666, 164), (718, 218), (726, 278), (700, 334), (668, 352),
             (632, 316), (586, 284), (472, 266), (374, 262)]
    c.smooth(inner, (222, 152, 76))
    c.ellipse(452, 150, 118, 42, (242, 186, 104), 130)  # baked sheen
    # sagging fold where the heavy side droops over the edge
    c.arc(690, 312, 58, 44, math.pi * 0.05, math.pi * 0.95, 13, crust_dark)
    c.arc(688, 296, 44, 32, math.pi * 0.1, math.pi * 0.9, 9,
          (170, 96, 44))
    # scoring slashes, pale and proud
    for sx, sy in ((408, 168), (500, 148), (592, 168)):
        c.arc(sx, sy, 52, 26, math.pi * 1.08, math.pi * 1.72, 17,
              (252, 230, 186))
        c.arc(sx, sy + 9, 52, 26, math.pi * 1.12, math.pi * 1.68, 7,
              (206, 148, 80))
    # flour dusting on the crust, kept off the slashes
    c.ellipse(470, 112, 88, 20, flour, 130)
    c.ellipse(618, 150, 54, 16, flour, 110)
    c.ellipse(356, 196, 36, 15, flour, 105)
    # soft steam puffs rising off the fresh crust
    for sx, sy in ((430, 62), (560, 50), (664, 80)):
        c.ellipse(sx, sy, 17, 26, (255, 250, 240), 150)
        c.ellipse(sx + 12, sy - 30, 12, 19, (255, 250, 240), 110)
        c.ellipse(sx + 4, sy - 54, 8, 13, (255, 250, 240), 80)

    # --- tipped flour bag at its feet: the lost fight, as evidence ---
    c.ellipse(196, 918, 118, 30, flour, 235)       # spilled flour
    c.ellipse(150, 900, 70, 22, flour, 235)
    c.polygon([(104, 912), (112, 800), (132, 756), (158, 782),
               (186, 748), (214, 780), (240, 758), (260, 830),
               (244, 912)], (224, 198, 158))  # crumpled sack top
    c.polygon([(112, 800), (132, 756), (158, 782), (186, 748),
               (214, 780), (240, 758), (248, 800), (188, 822),
               (124, 822)], (202, 172, 130))
    c.ellipse(188, 800, 48, 15, flour, 235)  # flour heaped in the mouth
    c.line(128, 830, 122, 900, 6, (196, 164, 122), 170)  # sack seam
    c.rrect(146, 836, 92, 58, 10, (250, 240, 220))  # paper label
    c.line(192, 848, 192, 884, 6, (196, 140, 84))  # wheat stalk, no words
    for wy in (852, 864, 876):
        c.line(192, wy, 176, wy - 9, 6, (206, 154, 92))
        c.line(192, wy, 208, wy - 9, 6, (206, 154, 92))
    c.ellipse(262, 884, 52, 20, flour, 230)
    # flour cloud puffs still hanging in the air
    for px, py, pr, pa in ((300, 730, 34, 120), (268, 672, 24, 100),
                           (742, 700, 30, 110), (782, 636, 20, 90),
                           (356, 356, 22, 110), (668, 300, 18, 100)):
        c.circle(px, py, pr, flour, pa)
        c.circle(px + pr // 2, py + 8, pr * 2 // 3, flour, pa)
    # flour footprints trailing away
    for fx, fy in ((330, 952), (392, 972), (676, 958), (742, 976)):
        c.ellipse(fx, fy, 26, 12, flour, 150)

    # gentle vignette to hold the focal point
    for i in range(10):
        inset = i * 14
        c.rect(0, inset, 1024, 14, (120, 66, 36), 14)
        c.rect(0, 1024 - inset - 14, 1024, 14, (120, 66, 36), 14)
        c.rect(inset, 0, 14, 1024, (120, 66, 36), 14)
        c.rect(1024 - inset - 14, 0, 14, 1024, (120, 66, 36), 14)
    return c


def write_png(canvas, path):
    raw = bytearray()
    px = canvas.px
    for y in range(SIZE):
        raw.append(0)
        for x in range(SIZE):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * W + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    acc[0] += px[i]
                    acc[1] += px[i + 1]
                    acc[2] += px[i + 2]
            n = SS * SS
            raw += bytes((acc[0] // n, acc[1] // n, acc[2] // n))

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE,
                                         8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    if len(sys.argv) > 1:
        path = sys.argv[1]
    elif os.environ.get("MAKEFUN_OUTPUT_DIR"):
        path = os.path.join(os.environ["MAKEFUN_OUTPUT_DIR"], "entry.png")
    else:
        path = "/output/entry.png"
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    size = write_png(draw(), path)
    print(f"wrote {path} ({size} bytes, {SIZE}x{SIZE})")


if __name__ == "__main__":
    main()
