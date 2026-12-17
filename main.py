"""Sleepy owl barista pouring a hilariously crooked latte heart.

Pure-stdlib renderer: draws a flat storybook scene into a supersampled
pixel buffer and encodes it as a 1024x1024 PNG at /output/entry.png
(falling back to ./entry.png when /output is not writable).
"""
import math
import os
import struct
import zlib

SS = 2                 # supersampling factor for antialiasing
W = H = 1024
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)


def hx(c):
    return (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16))


def put(x, y, rgb):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        buf[i:i + 3] = bytes(rgb)


def span(y, x0, x1, rgb):
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0)
    x1 = min(SW - 1, x1)
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)


def rect(x, y, w, h, color):
    rgb = hx(color)
    for yy in range(int(y * SS), int((y + h) * SS)):
        span(yy, int(x * SS), int((x + w) * SS) - 1, rgb)


def ellipse(cx, cy, rx, ry, color, rot=0.0):
    rgb = hx(color)
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.hypot(rx, ry)
    for yy in range(int((cy - ext) * SS), int((cy + ext) * SS) + 1):
        py = yy / SS - cy
        # scan the row in segments via the quadratic form
        # (a*px + b)^2 terms: solve for px range analytically
        a = (cr / rx) ** 2 + (sr / ry) ** 2
        b = 2 * py * cr * sr * (1 / rx ** 2 - 1 / ry ** 2)
        c = (sr * py / rx) ** 2 + (cr * py / ry) ** 2 - 1
        disc = b * b - 4 * a * c
        if disc < 0:
            continue
        root = math.sqrt(disc)
        x0 = (-b - root) / (2 * a)
        x1 = (-b + root) / (2 * a)
        span(yy, int((cx + x0) * SS), int((cx + x1) * SS), rgb)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def polygon(points, color):
    rgb = hx(color)
    ys = [p[1] for p in points]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        py = yy / SS
        nodes = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= py < y2) or (y2 <= py < y1):
                nodes.append(x1 + (py - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(yy, int(nodes[i] * SS), int(nodes[i + 1] * SS), rgb)


def capsule(x1, y1, x2, y2, width, color):
    rgb = hx(color)
    r = width / 2
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for yy in range(int((min(y1, y2) - r) * SS), int((max(y1, y2) + r) * SS) + 1):
        py = yy / SS
        for xx in range(int((min(x1, x2) - r) * SS), int((max(x1, x2) + r) * SS) + 1):
            px = xx / SS
            t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length2))
            if math.hypot(px - (x1 + t * dx), py - (y1 + t * dy)) <= r:
                put(xx, yy, rgb)


def curve(points, width, color):
    """Thick polyline through points (Catmull-Rom smoothed)."""
    pts = [points[0]] + list(points) + [points[-1]]
    smooth = []
    for i in range(len(pts) - 3):
        p0, p1, p2, p3 = pts[i:i + 4]
        for j in range(16):
            t = j / 16
            t2, t3 = t * t, t * t * t
            smooth.append((
                0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3),
                0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)))
    smooth.append(points[-1])
    for a, b in zip(smooth, smooth[1:]):
        capsule(a[0], a[1], b[0], b[1], width, color)


def heart(cx, cy, size, color, squash=0.42, tilt=-0.38, lopsided=1.45):
    """A deliberately crooked heart: one fat lobe, one skinny lobe,
    tilted, squashed onto the coffee surface like latte art."""
    pts = []
    for i in range(90):
        t = 2 * math.pi * i / 90
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        if x < 0:
            x *= lopsided          # left lobe balloons out
            y *= 1.12
        else:
            x *= 0.62              # right lobe stays shy
            y *= 0.82
        x, y = x * size / 16, -y * size / 16 * squash
        xr = x * math.cos(tilt) - y * math.sin(tilt)
        yr = x * math.sin(tilt) + y * math.cos(tilt)
        pts.append((cx + xr, cy + yr))
    polygon(pts, color)
    return pts


def zzz(x, y, s, color):
    capsule(x, y, x + s, y, s * 0.22, color)
    capsule(x + s, y, x, y + s, s * 0.22, color)
    capsule(x, y + s, x + s, y + s, s * 0.22, color)


def scene():
    # ---- cafe backdrop: warm wall gradient, dawn window, menu board ----
    for i in range(64):
        t = i / 63
        r = int(0xF7 + (0xE8 - 0xF7) * t)
        g = int(0xE3 + (0xC3 - 0xE3) * t)
        b = int(0xC2 + (0x93 - 0xC2) * t)
        rect(0, i * 16, W, 17, "#%02x%02x%02x" % (r, g, b))
    # arched window with sunrise (left)
    rect(64, 120, 300, 430, "#7a4a2b")
    ellipse(214, 130, 150, 90, "#7a4a2b")
    rect(84, 140, 260, 390, "#ffd9a0")
    ellipse(214, 140, 130, 72, "#ffd9a0")
    circle(150, 300, 62, "#ffb347")
    ellipse(272, 232, 58, 24, "#fff3dd")
    ellipse(160, 452, 72, 26, "#f4b183")
    rect(204, 80, 16, 450, "#7a4a2b")
    rect(84, 320, 260, 14, "#7a4a2b")
    # menu board (right)
    rect(742, 104, 222, 252, "#4a3226")
    rect(758, 120, 190, 220, "#33544a")
    for i, wline in enumerate((150, 118, 142, 96)):
        capsule(782, 162 + i * 44, 782 + wline, 162 + i * 44, 9, "#e8dcc0")
    circle(853, 140, 9, "#e8b04b")
    # hanging lamp + string lights
    capsule(560, 0, 560, 96, 7, "#5b3a24")
    polygon([(492, 168), (628, 168), (584, 94), (536, 94)], "#b5502f")
    circle(560, 176, 26, "#ffd98a")
    curve([(0, 46), (180, 96), (380, 52), (640, 100), (850, 54), (1024, 92)],
          5, "#6b4429")
    for bx, by in ((120, 82), (300, 66), (470, 80), (730, 82), (930, 74)):
        circle(bx, by + 16, 13, "#ffcf7d")
        circle(bx - 4, by + 11, 4, "#fff6e0")
    # shelf with jars
    rect(700, 420, 280, 16, "#7a4a2b")
    for jx, jc in ((724, "#c96f4a"), (792, "#7d9b76"), (862, "#d9a441")):
        rect(jx, 356, 52, 64, jc)
        rect(jx - 4, 344, 60, 14, "#5b3a24")
        ellipse(jx + 26, 390, 15, 20, "#f3e2c7")

    # ---- counter ----
    rect(0, 772, W, 252, "#8a5a34")
    rect(0, 748, W, 34, "#a06a3c")
    for gx in range(40, W, 128):
        capsule(gx, 800, gx + 70, 800, 6, "#75492a")
        capsule(gx + 20, 880, gx + 96, 880, 6, "#75492a")
        capsule(gx, 958, gx + 60, 958, 6, "#75492a")
    ellipse(512, 760, 470, 26, "#b57a45")

    # ---- the tiny sleepy owl (centre-left, behind counter) ----
    ox, oy = 392, 470
    # tail feathers peeking out, ruffled
    polygon([(ox - 150, oy + 210), (ox - 215, oy + 300), (ox - 120, oy + 285),
             (ox - 175, oy + 345), (ox - 70, oy + 300)], "#6d4c33")
    # body
    ellipse(ox, oy + 120, 168, 205, "#8a6544")
    ellipse(ox, oy + 150, 150, 185, "#97714e")
    # belly
    ellipse(ox - 6, oy + 190, 104, 128, "#f0dcbc")
    for i in range(3):
        curve([(ox - 58 + i * 8, oy + 150 + i * 46),
               (ox - 6, oy + 172 + i * 46),
               (ox + 46 - i * 8, oy + 150 + i * 46)], 7, "#d9bd8f")
    # ruffled head tufts (zigzag, bed-head)
    polygon([(ox - 128, oy - 118), (ox - 176, oy - 208), (ox - 96, oy - 168),
             (ox - 108, oy - 252), (ox - 40, oy - 182), (ox - 6, oy - 262),
             (ox + 34, oy - 186), (ox + 96, oy - 244), (ox + 96, oy - 164),
             (ox + 168, oy - 196), (ox + 132, oy - 104)], "#7d5836")
    # head
    ellipse(ox, oy - 62, 158, 138, "#97714e")
    # face disc
    ellipse(ox - 62, oy - 66, 76, 82, "#f6e7c9")
    ellipse(ox + 64, oy - 66, 76, 82, "#f6e7c9")
    ellipse(ox, oy - 30, 62, 66, "#f6e7c9")
    # rosy cheeks
    ellipse(ox - 108, oy - 8, 30, 18, "#e89a7d")
    ellipse(ox + 112, oy - 8, 30, 18, "#e89a7d")
    # left eye: wide and trying very hard
    circle(ox - 62, oy - 78, 30, "#ffffff")
    circle(ox - 54, oy - 72, 16, "#33241a")
    circle(ox - 59, oy - 79, 6, "#ffffff")
    curve([(ox - 94, oy - 104), (ox - 62, oy - 118), (ox - 30, oy - 104)],
          8, "#5b3a24")
    # right eye: half-shut, lid drooping, lashes
    circle(ox + 64, oy - 78, 30, "#ffffff")
    circle(ox + 70, oy - 66, 15, "#33241a")
    circle(ox + 65, oy - 72, 5, "#ffffff")
    ellipse(ox + 64, oy - 96, 34, 24, "#c9a06b")   # heavy lid
    curve([(ox + 30, oy - 84), (ox + 64, oy - 72), (ox + 98, oy - 84)],
          9, "#5b3a24")
    for lx in (38, 64, 90):
        capsule(ox + lx, oy - 78, ox + lx - 4, oy - 62, 6, "#5b3a24")
    # sleepy brow over the droopy eye
    curve([(ox + 28, oy - 126), (ox + 66, oy - 116), (ox + 102, oy - 128)],
          9, "#5b3a24")
    # tiny beak, slightly open in concentration
    polygon([(ox - 20, oy - 34), (ox + 22, oy - 34), (ox + 2, oy - 4)],
            "#e8930c")
    polygon([(ox - 12, oy - 16), (ox + 14, oy - 16), (ox + 2, oy + 6)],
            "#c96f1e")
    # Zzz drifting up
    zzz(ox + 150, oy - 250, 34, "#7d6a9b")
    zzz(ox + 205, oy - 320, 46, "#9783b8")
    zzz(ox + 278, oy - 408, 60, "#b3a1cc")

    # ---- apron (cozy cafe green, pocket, bow) ----
    polygon([(ox - 96, oy + 66), (ox + 96, oy + 66), (ox + 128, oy + 320),
             (ox - 128, oy + 320)], "#4f7d6a")
    polygon([(ox - 96, oy + 66), (ox + 96, oy + 66), (ox + 104, oy + 150),
             (ox - 104, oy + 150)], "#5d8f7a")
    capsule(ox - 78, oy + 66, ox - 52, oy + 6, 15, "#4f7d6a")   # straps
    capsule(ox + 78, oy + 66, ox + 52, oy + 6, 15, "#4f7d6a")
    rect(ox - 128, oy + 196, 256, 20, "#3e6555")                # waistband
    polygon([(ox - 52, oy + 238), (ox + 52, oy + 238), (ox + 42, oy + 306),
             (ox - 42, oy + 306)], "#446f5e")                   # pocket
    capsule(ox - 52, oy + 238, ox + 52, oy + 238, 8, "#f0dcbc")
    circle(ox, oy + 272, 17, "#e8b04b")                         # pocket badge
    heart(ox, oy + 272, 13, "#b5502f", squash=0.95, tilt=0.0, lopsided=1.0)
    # bow at the side
    polygon([(ox + 128, oy + 206), (ox + 182, oy + 176), (ox + 180, oy + 238)],
            "#3e6555")
    polygon([(ox + 128, oy + 206), (ox + 168, oy + 258), (ox + 118, oy + 252)],
            "#3e6555")
    circle(ox + 128, oy + 206, 15, "#33544a")
    # left wing resting, droopy
    ellipse(ox - 152, oy + 170, 52, 118, "#7d5836", rot=0.35)
    ellipse(ox - 160, oy + 196, 36, 88, "#8a6544", rot=0.35)

    # ---- right wing reaching out, holding the milk pitcher ----
    ellipse(ox + 168, oy + 118, 96, 46, "#7d5836", rot=-0.55)
    ellipse(ox + 196, oy + 96, 70, 34, "#8a6544", rot=-0.55)
    # pitcher (tilted steel jug) above the mug
    px, py = 640, 428
    polygon([(px - 66, py - 58), (px + 58, py - 96), (px + 84, py + 34),
             (px + 30, py + 92), (px - 52, py + 66)], "#c8ccd2")
    polygon([(px - 66, py - 58), (px + 58, py - 96), (px + 66, py - 40),
             (px - 40, py - 6)], "#e6e9ed")
    ellipse(px - 2, py - 76, 64, 22, "#f4f6f8", rot=-0.28)      # milk surface
    ellipse(px - 2, py - 76, 48, 15, "#fffdf4", rot=-0.28)
    polygon([(px + 52, py - 92), (px + 108, py - 66), (px + 62, py - 34)],
            "#aeb4bc")                                          # spout
    curve([(px - 60, py - 40), (px - 116, py + 6), (px - 56, py + 52)],
          17, "#9aa1a9")                                        # handle
    capsule(px - 30, py - 30, px - 6, py + 52, 12, "#ffffff")   # shine
    # wing tip gripping the handle
    ellipse(px - 92, py + 8, 34, 44, "#8a6544", rot=0.5)
    for fx in range(3):
        capsule(px - 104 + fx * 16, py + 34, px - 100 + fx * 16, py + 58,
                9, "#7d5836")

    # ---- the mug on the counter, big and proud ----
    mx, my = 742, 640
    ellipse(mx, my + 128, 196, 34, "#d9c3a5")                   # saucer
    ellipse(mx, my + 120, 196, 34, "#f3e2c7")
    ellipse(mx, my + 118, 132, 22, "#e2cdaa")
    curve([(mx + 138, my - 40), (mx + 224, my - 18), (mx + 216, my + 58),
           (mx + 132, my + 72)], 30, "#b5502f")                 # handle
    polygon([(mx - 152, my - 78), (mx + 152, my - 78), (mx + 128, my + 104),
             (mx - 128, my + 104)], "#c85a35")
    polygon([(mx - 152, my - 78), (mx - 96, my - 78), (mx - 82, my + 104),
             (mx - 128, my + 104)], "#d96f45")                  # light side
    ellipse(mx, my + 104, 128, 26, "#a8481f")
    # little owl face printed on the mug
    circle(mx - 34, my + 18, 15, "#f6e7c9")
    circle(mx + 34, my + 18, 15, "#f6e7c9")
    circle(mx - 34, my + 18, 7, "#33241a")
    circle(mx + 34, my + 18, 7, "#33241a")
    polygon([(mx - 11, my + 36), (mx + 11, my + 36), (mx, my + 54)], "#e8b04b")
    # coffee surface
    ellipse(mx, my - 78, 152, 46, "#8a4b26")
    ellipse(mx, my - 78, 140, 40, "#6f3a1d")
    ellipse(mx - 40, my - 88, 66, 18, "#7d4525")
    # THE crooked heart: hand-plotted, one fat lobe and one shy lobe,
    # the point kicked sideways, squashed onto the coffee surface
    hp = [(2, -16), (-26, -40), (-64, -44), (-96, -26), (-100, 0),
          (-76, 22), (-38, 34), (26, 46), (34, 26), (66, 10),
          (88, -8), (76, -30), (44, -36), (18, -28)]
    polygon([(mx + x, my - 80 + y * 0.80) for x, y in hp], "#f7ead2")
    # a smaller echo line inside the fat lobe, like a second pour pass
    curve([(mx - 78, my - 92), (mx - 52, my - 104), (mx - 24, my - 96)],
          7, "#e3c491")
    curve([(mx + 74, my - 58), (mx + 104, my - 44), (mx + 122, my - 30)],
          11, "#f7ead2")                                        # runaway drip
    circle(mx + 126, my - 28, 10, "#f7ead2")
    circle(mx - 96, my - 66, 8, "#f7ead2")                      # stray blob
    circle(mx - 78, my - 52, 5, "#f7ead2")

    # ---- steam curls (pale, behind the pour) ----
    for sx in (mx - 96, mx + 104):
        curve([(sx, my - 140), (sx - 22, my - 210), (sx + 18, my - 280),
               (sx - 10, my - 340)], 9, "#e9dcc8")
    # ---- milk stream from spout to mug, wobbling ----
    curve([(px + 104, py - 62), (mx - 16, my - 216), (mx + 22, my - 152),
           (mx + 4, my - 98)], 17, "#fffdf4")
    circle(mx + 4, my - 94, 14, "#fffdf4")                      # splash
    circle(mx - 26, my - 106, 6, "#fffdf4")
    circle(mx + 34, my - 110, 5, "#fffdf4")

    # ---- croissant plate + beans on the counter ----
    ellipse(196, 742, 118, 24, "#f3e2c7")
    ellipse(196, 730, 84, 40, "#d99a4e")
    ellipse(150, 738, 44, 30, "#c9853c", rot=0.5)
    ellipse(244, 738, 44, 30, "#c9853c", rot=-0.5)
    for bx in (168, 196, 224):
        curve([(bx, 700), (bx - 6, 730), (bx, 756)], 7, "#b5762f")
    for bx, by in ((470, 738), (512, 748), (906, 740), (946, 752)):
        ellipse(bx, by, 17, 12, "#5b3a24", rot=0.6)
        curve([(bx - 12, by - 6), (bx, by), (bx + 12, by + 6)], 4, "#3a2517")
    # scattered sparkles of morning magic
    for sx, sy, ss in ((120, 620, 16), (918, 540, 14), (612, 250, 12),
                       (88, 180, 12), (966, 660, 16)):
        polygon([(sx, sy - ss), (sx + ss * 0.28, sy - ss * 0.28),
                 (sx + ss, sy), (sx + ss * 0.28, sy + ss * 0.28),
                 (sx, sy + ss), (sx - ss * 0.28, sy + ss * 0.28),
                 (sx - ss, sy), (sx - ss * 0.28, sy - ss * 0.28)], "#e8b04b")


def encode_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    scene()
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        size = encode_png(out)
    except OSError:
        out = os.path.join(os.getcwd(), "entry.png")
        size = encode_png(out)
    print(f"wrote {out} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
