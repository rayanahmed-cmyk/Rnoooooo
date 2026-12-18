#!/usr/bin/env python3
"""
Birthday kittens  -  one self-contained file  (Python + pygame + PyOpenGL)

    pip install pygame PyOpenGL numpy
    python birthday_cats.py

The scene (all built from Lego-style voxels):
  1. An orange tabby kitten walks in on its hind legs carrying the blue Lego cake.
  2. It sets the cake on a low white round table in a soft white studio.
  3. The candles light up one by one.
  4. The kitten turns to the camera and pulls a pink rose out from behind its back.
  5. A white kitten joins and both dance (arms out, bouncing side to side, then paws
     hugged to the chest) wearing party hats.

Controls
    Hold left mouse button -> spin the camera (it eases back when released)
    Mouse wheel            -> zoom
    Space / R              -> replay
    Esc                    -> quit
"""
import math
import random
import numpy as np

# ----------------------------------------------------------------- settings
N, HZ = 80, 84          # voxel grid: x, y, z (z is "up")
CX = CY = 40            # cake centre
R = 30                  # cake body radius

PALETTE = {
    1: (122, 163, 226),  # blue
    2: (246, 240, 228),  # cream
    3: (255, 208, 84),   # flame
    4: (104, 144, 214),  # bow blue
    5: (228, 196, 160),  # stick
}

# ------------------------------------------------------------ 5x7(+) font
def _g(*rows):
    rows = list(rows)
    while len(rows) < 9:
        rows.append("." * len(rows[0]))
    return rows

FONT = {
    "H": _g("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": _g("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "a": _g("....", "....", ".##.", "...#", ".###", "#..#", ".###"),
    "p": _g("....", "....", "###.", "#..#", "#..#", "#..#", "###.", "#...", "#..."),
    "y": _g("....", "....", "#..#", "#..#", "#..#", ".###", "...#", "#..#", ".##."),
    "i": _g("#", ".", "#", "#", "#", "#", "#"),
    "r": _g("....", "....", "#.##", "##..", "#...", "#...", "#..."),
    "t": _g(".#..", ".#..", "###.", ".#..", ".#..", ".#.#", "..#."),
    "h": _g("#...", "#...", "#...", "###.", "#..#", "#..#", "#..#"),
    "d": _g("...#", "...#", ".###", "#..#", "#..#", "#..#", ".###"),
}

def compose(word):
    rows = [""] * 9
    for i, ch in enumerate(word):
        for r in range(9):
            rows[r] += FONT[ch][r] + ("." if i < len(word) - 1 else "")
    return rows

HEART7 = [".##.##.", "#######", "#######", ".#####.", "..###..", "...#..."]
HEART5 = [".#.#.", "#####", ".###.", "..#.."]

# ----------------------------------------------------------- grid helpers
X, Y = np.meshgrid(np.arange(N), np.arange(N), indexing="ij")
RAD = np.hypot(X - CX, Y - CY)
ANG = np.arctan2(Y - CY, X - CX)


def put(g, x, y, z, c):
    if 0 <= x < N and 0 <= y < N and 0 <= z < HZ:
        g[x, y, z] = c


def box(g, x0, x1, y0, y1, z0, z1, c):
    g[max(x0, 0):x1 + 1, max(y0, 0):y1 + 1, max(z0, 0):z1 + 1] = c


def disc(g, z0, z1, r, c):
    m = RAD <= r
    for z in range(z0, z1 + 1):
        g[m, z] = c


def paste_xz(g, pat, x0, y, ztop, c, depth=2):
    for r, row in enumerate(pat):
        for u, ch in enumerate(row):
            if ch == "#":
                for d in range(depth):
                    put(g, x0 + u, y + d, ztop - r, c)


def paint_front(g, pat, x0, ztop, c):
    """Paint a pixel pattern onto the curved front of the cake."""
    for r, row in enumerate(pat):
        for u, ch in enumerate(row):
            if ch != "#":
                continue
            x = x0 + u
            dx = x - CX
            if abs(dx) >= R:
                continue
            yi = int(round(CY - math.sqrt(R * R - dx * dx)))
            for yy in (yi, yi - 1):
                put(g, x, yy, ztop - r, c)


def loop(g, x0, x1, y0, y1, z0, z1, hole, c, trim=3):
    """A ribbon loop: rounded box with a window through the y axis."""
    box(g, x0, x1, y0, y1, z0, z1, c)
    for dx in range(trim):
        for dz in range(trim):
            if dx + dz <= trim - 1:
                for (xx, zz) in ((x0 + dx, z0 + dz), (x1 - dx, z0 + dz),
                                 (x0 + dx, z1 - dz), (x1 - dx, z1 - dz)):
                    g[xx, y0:y1 + 1, zz] = 0
    hx0, hx1, hz0, hz1 = hole
    g[hx0:hx1 + 1, y0:y1 + 1, hz0:hz1 + 1] = 0


def loop_side(g, y0, y1, x0, x1, z0, z1, hole, c, trim=2):
    """Same as loop() but facing sideways (window through x axis)."""
    box(g, x0, x1, y0, y1, z0, z1, c)
    for dy in range(trim):
        for dz in range(trim):
            if dy + dz <= trim - 1:
                for (yy, zz) in ((y0 + dy, z0 + dz), (y1 - dy, z0 + dz),
                                 (y0 + dy, z1 - dz), (y1 - dy, z1 - dz)):
                    g[x0:x1 + 1, yy, zz] = 0
    hy0, hy1, hz0, hz1 = hole
    g[x0:x1 + 1, hy0:hy1 + 1, hz0:hz1 + 1] = 0


# --------------------------------------------------------------- the cake
def build_voxels():
    g = np.zeros((N, N, HZ), dtype=np.uint8)
    rng = random.Random(7)
    BLUE, CREAM, FLAME, BOW, STICK = 1, 2, 3, 4, 5
    TOP = 41  # top surface of the frosting

    # --- plate
    disc(g, 0, 1, R + 8, CREAM)
    disc(g, 2, 2, R + 6, CREAM)
    ring = (RAD > R + 5) & (RAD <= R + 8)
    stripe = (np.floor(ANG / (2 * np.pi / 28)).astype(int) % 2) == 0
    for z in (0, 1):
        g[ring & stripe, z] = BLUE
    for k in range(18):
        a = 2 * math.pi * k / 18
        x = CX + int(round((R + 4) * math.cos(a)))
        y = CY + int(round((R + 4) * math.sin(a)))
        box(g, x - 1, x + 1, y - 1, y + 1, 3, 5, BLUE if k % 2 == 0 else CREAM)
        if k % 2:
            box(g, x, x, y, y, 6, 6, CREAM)

    # --- body
    disc(g, 3, 4, R + 1, CREAM)
    disc(g, 5, 6, R + 2, BLUE)
    disc(g, 7, 37, R, BLUE)
    # --- frosting + drips
    disc(g, 38, 40, R + 1, CREAM)
    disc(g, TOP, TOP, R - 1, CREAM)
    NB = 44
    lens = [rng.choice([1, 2, 3, 4, 5]) for _ in range(NB)]
    shell = (RAD <= R + 1.6) & (RAD > R - 1)
    bucket = ((ANG + np.pi) / (2 * np.pi) * NB).astype(int) % NB
    for b in range(NB):
        m = shell & (bucket == b)
        for z in range(40 - lens[b], 40):
            g[m, z] = CREAM

    # --- text on the front
    paint_front(g, compose("Happy"), CX - 13, 32, CREAM)
    paint_front(g, compose("Birthday"), CX - 19, 22, CREAM)
    paint_front(g, HEART5, CX - 13 - 8, 30, CREAM)
    paint_front(g, HEART5, CX + 13 + 4, 30, CREAM)

    # --- cream clumps on top
    for _ in range(28):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(R - 9, R - 1)
        x, y = CX + int(r * math.cos(a)), CY + int(r * math.sin(a))
        s = rng.choice([1, 2])
        box(g, x, x + s, y, y + s, TOP + 1, TOP + s, rng.choice([BLUE, CREAM]))

    def pile(x, y):
        box(g, x, x + 4, y, y + 4, TOP + 1, TOP + 2, CREAM)
        box(g, x + 1, x + 3, y + 1, y + 3, TOP + 3, TOP + 3, CREAM)
        box(g, x + 2, x + 2, y + 2, y + 2, TOP + 4, TOP + 4, CREAM)

    pile(CX - 2, CY - 12)     # front centre
    pile(CX - 25, CY + 2)
    pile(CX + 21, CY + 2)

    # --- hearts on sticks
    for hx in (13, 67):
        box(g, hx, hx, 40, 40, TOP + 1, TOP + 8, STICK)
        paste_xz(g, HEART7, hx - 3, 40, TOP + 15, BOW, depth=2)

    # --- big bow on top
    loop(g, 21, 37, 33, 45, 42, 55, (26, 32, 46, 51), BOW)
    loop(g, 43, 59, 33, 45, 42, 55, (48, 54, 46, 51), BOW)
    box(g, 37, 43, 34, 43, 43, 51, BOW)
    # ribbon tails running down over the front edge
    for sgn in (-1, 1):
        for (dx, dy) in ((0.75, -1.0), (1.2, -0.55)):
            dx *= sgn
            n = math.hypot(dx, dy)
            dx, dy = dx / n, dy / n
            px, py = CX + sgn * 3.0, CY - 5.0
            t = 0.0
            while t < 60:
                px += dx * 0.5
                py += dy * 0.5
                t += 0.5
                r = math.hypot(px - CX, py - CY)
                if r > R - 0.5:
                    k = (R + 1.5) / r
                    ex, ey = CX + (px - CX) * k, CY + (py - CY) * k
                    for z in range(TOP - 9, TOP + 2):
                        box(g, int(ex) - 1, int(ex) + 1, int(ey) - 1, int(ey) + 1, z, z, BOW)
                    break
                box(g, int(px) - 1, int(px) + 1, int(py) - 1, int(py) + 1, TOP + 1, TOP + 1, BOW)

    # --- candles
    def candle(x, y, h):
        for z in range(TOP + 1, TOP + 1 + h):
            for dx in range(3):
                for dy in range(3):
                    put(g, x + dx, y + dy, z, BLUE if ((z + dx + dy) // 2) % 2 == 0 else CREAM)
        top = TOP + 1 + h
        put(g, x + 1, y + 1, top, CREAM)
        box(g, x, x + 2, y, y + 2, top + 1, top + 1, FLAME)
        box(g, x, x + 2, y + 1, y + 1, top + 2, top + 2, FLAME)
        box(g, x + 1, x + 1, y, y + 2, top + 2, top + 2, FLAME)
        put(g, x + 1, y + 1, top + 3, FLAME)

    candle(39, 45, 27)
    candle(28, 46, 21)
    candle(50, 46, 21)

    # --- bow at the bottom front
    loop(g, 29, 37, 7, 13, 5, 11, (31, 35, 7, 9), BOW, trim=2)
    loop(g, 43, 51, 7, 13, 5, 11, (45, 49, 7, 9), BOW, trim=2)
    box(g, 37, 43, 6, 12, 6, 10, BOW)

    # --- bows on the sides
    for side in (-1, 1):
        xa = CX + side * (R - 1)
        x0, x1 = (xa - 4, xa + 1) if side < 0 else (xa - 1, xa + 4)
        loop_side(g, 27, 38, x0, x1, 15, 26, (30, 35, 18, 23), BOW)
        loop_side(g, 42, 53, x0, x1, 15, 26, (45, 50, 18, 23), BOW)
        box(g, x0, x1, 37, 43, 18, 23, BOW)

    return g



# ------------------------------------------------------------------ palette
PAL = dict(PALETTE)
PAL.update({
    22: (212, 136, 198),  # rose outer petals
    23: (180, 88, 154),   # rose inner petals
    24: (142, 42, 104),   # rose centre
    25: (245, 238, 222),  # rose stud
    26: (38, 80, 60),     # leaves / stem
})
R_OUT, R_IN, R_MID, R_STUD, LEAF = 22, 23, 24, 25, 26

# --------------------------------------------------------- matrix helpers
def T(x, y, z):
    M = np.eye(4); M[:3, 3] = (x, y, z); return M

def S(sx, sy=None, sz=None):
    sy = sx if sy is None else sy; sz = sx if sz is None else sz
    return np.diag([sx, sy, sz, 1.0])

def Rx(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    M = np.eye(4); M[1, 1] = c; M[1, 2] = -s; M[2, 1] = s; M[2, 2] = c; return M

def Ry(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    M = np.eye(4); M[0, 0] = c; M[0, 2] = s; M[2, 0] = -s; M[2, 2] = c; return M

def Rz(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    M = np.eye(4); M[0, 0] = c; M[0, 1] = -s; M[1, 0] = s; M[1, 1] = c; return M

def clamp(v, a=0.0, b=1.0): return max(a, min(b, v))

def sstep(a, b, t):
    u = clamp((t - a) / (b - a)); return u * u * (3 - 2 * u)

# ------------------------------------------------------------- mesh maker
class Part:
    def __init__(self, V, N, C, alpha=None):
        self.V, self.N, self.C, self.n, self.alpha = V, N, C, len(V), alpha


def make_mesh(g, pivot, seed=1):
    """Voxel grid -> triangle mesh (exposed faces only, cheap AO). Grid is (x, y, z-up, front = -y)."""
    solid = g > 0
    PAD = 2
    P = np.pad(solid, PAD)
    X, Y, Z = g.shape
    pal = np.zeros((64, 3), dtype=np.float32)
    for k, v in PAL.items():
        pal[k] = np.array(v, dtype=np.float32) / 255.0
    rng = np.random.default_rng(seed)
    s = 0.475
    V, Nn, C = [], [], []
    for axis in range(3):
        for sign in (1, -1):
            d = np.zeros(3, dtype=int); d[axis] = sign
            nb = P[PAD + d[0]:PAD + d[0] + X, PAD + d[1]:PAD + d[1] + Y, PAD + d[2]:PAD + d[2] + Z]
            idx = np.argwhere(solid & ~nb)
            if len(idx) == 0:
                continue
            t1 = np.zeros(3, dtype=int); t1[(axis + 1) % 3] = 1
            t2 = np.zeros(3, dtype=int); t2[(axis + 2) % 3] = 1
            ring = np.zeros(len(idx))
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    if a == 0 and b == 0:
                        continue
                    o = d + a * t1 + b * t2 + PAD
                    ring += P[idx[:, 0] + o[0], idx[:, 1] + o[1], idx[:, 2] + o[2]]
            shade = (1.0 - 0.04 * ring) * (1.0 + rng.uniform(-0.02, 0.02, len(idx)))
            col = pal[g[idx[:, 0], idx[:, 1], idx[:, 2]]] * shade[:, None]
            ctr = idx.astype(np.float32)
            quad = [ctr + s * (d + a * t1 + b * t2) for (a, b) in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
            fv = np.stack([quad[k] for k in (0, 1, 2, 0, 2, 3)], axis=1)
            V.append(fv.reshape(-1, 3))
            Nn.append(np.tile(d.astype(np.float32), (len(idx) * 6, 1)))
            C.append(np.repeat(col, 6, axis=0))
    V = np.concatenate(V).astype(np.float32) - np.array(pivot, dtype=np.float32)
    Nn = np.concatenate(Nn).astype(np.float32)
    C = np.concatenate(C).astype(np.float32)
    conv = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], dtype=np.float32)   # grid -> GL
    return Part(V @ conv.T, Nn @ conv.T, C)

# ------------------------------------------------------------------- props
def build_rose():
    g = np.zeros((24, 24, 48), dtype=np.uint8)
    box(g, 11, 12, 11, 12, 0, 32, LEAF)
    for i in range(6):                                   # leaves
        w = 1 if 1 <= i <= 4 else 0
        box(g, 13 + i, 13 + i, 11 - w, 12 + w, 10 + i, 10 + i, LEAF)
        box(g, 10 - i, 10 - i, 11 - w, 12 + w, 16 + i, 16 + i, LEAF)
    c = 11.5
    X, Y = np.meshgrid(np.arange(24), np.arange(24), indexing="ij")
    r = np.hypot(X - c, Y - c); th = np.arctan2(Y - c, X - c)
    for z in range(30, 43):
        h = z - 31
        if h < 0:
            g[r <= 2.4, z] = LEAF; continue
        hh = h / 11.0
        Ro = 2.6 + 4.2 * hh ** 0.55 + 0.7 * np.cos(5 * th + h * 0.35)
        outer = (r <= Ro) & (r >= Ro - 1.7)
        if h <= 2:
            outer = r <= Ro
        g[outer, z] = R_OUT
        if h >= 5:
            swirl = outer & (np.sin(2 * th - h * 0.7) > 0.55)
            g[swirl, z] = R_IN
        if h <= 9:
            Ri = 1.2 + 3.0 * (h / 9.0) ** 0.7
            g[(r <= Ri) & (r >= Ri - 1.3), z] = R_IN
            if h <= 8:
                g[r < Ri - 1.3, z] = R_MID
        if h in (9, 10):
            g[r <= 1.0, z] = R_STUD
    return make_mesh(g, (11.5, 11.5, 20.0), 15)


TABLE_Y = 26.0
TABLE_R = 36.0


def cylinder(r, y0, h, color, seg=64):
    """Smooth cylinder (side + caps) as triangles."""
    col = np.array(color, dtype=np.float32) / 255.0
    V, Nn = [], []
    th = np.linspace(0, 2 * np.pi, seg + 1)
    for i in range(seg):
        a0, a1 = th[i], th[i + 1]
        p0 = (r * math.cos(a0), r * math.sin(a0)); p1 = (r * math.cos(a1), r * math.sin(a1))
        n0 = (math.cos(a0), 0, math.sin(a0)); n1 = (math.cos(a1), 0, math.sin(a1))
        q = [((p0[0], y0, p0[1]), n0), ((p1[0], y0, p1[1]), n1),
             ((p1[0], y0 + h, p1[1]), n1), ((p0[0], y0 + h, p0[1]), n0)]
        for k in (0, 1, 2, 0, 2, 3):
            V.append(q[k][0]); Nn.append(q[k][1])
        for yy, nn in ((y0 + h, (0, 1, 0)), (y0, (0, -1, 0))):
            for pt in ((0, 0), p0, p1):
                V.append((pt[0], yy, pt[1])); Nn.append(nn)
    V = np.array(V, dtype=np.float32); Nn = np.array(Nn, dtype=np.float32)
    return V, Nn, np.tile(col, (len(V), 1))


def build_table():
    """Low white round table with four round legs."""
    parts = [cylinder(TABLE_R, TABLE_Y - 2.0, 2.0, (248, 243, 243)),
             cylinder(TABLE_R - 0.9, TABLE_Y - 2.9, 0.9, (240, 234, 235))]
    for sx in (-1, 1):
        for sz in (-1, 1):
            V, Nn, C = cylinder(3.4, 0.0, TABLE_Y - 2.9, (246, 240, 240), 28)
            parts.append((V + np.array([sx * 20.0, 0, sz * 20.0], dtype=np.float32), Nn, C))
    return Part(np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts]),
                np.concatenate([p[2] for p in parts]))


def build_shadow(alpha, seg=40):
    V = []
    for i in range(seg):
        a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
        V += [(0, 0, 0), (math.cos(a0), 0, math.sin(a0)), (math.cos(a1), 0, math.sin(a1))]
    V = np.array(V, dtype=np.float32)
    return Part(V, np.tile(np.array([0, 1, 0], dtype=np.float32), (len(V), 1)),
                np.zeros((len(V), 3), dtype=np.float32), alpha)


def build_cake_parts():
    g = build_voxels()
    fm = g == 3
    body = np.where(fm, 0, g).astype(np.uint8)
    cake = make_mesh(body, (CX, CY, -0.5), 18)
    flames = []
    for lo, hi in ((0, 34), (34, 46), (46, 80)):
        m = np.zeros_like(fm); m[lo:hi] = fm[lo:hi]
        pts = np.argwhere(m)
        xc = (pts[:, 0].min() + pts[:, 0].max()) / 2
        yc = (pts[:, 1].min() + pts[:, 1].max()) / 2
        zm = pts[:, 2].min()
        fg = np.where(m, 3, 0).astype(np.uint8)
        part = make_mesh(fg, (xc, yc, zm - 0.5), 19)
        flames.append((part, np.array([xc - CX, zm, CY - yc])))
    return cake, flames


# ---------------------------------------------------------------- cat colours
PAL.update({
    50: (232, 158, 82),   # orange fur
    51: (243, 190, 118),  # light fur / cheeks
    52: (196, 112, 46),   # darker stripes
    53: (250, 243, 233),  # white muzzle / belly
    54: (236, 150, 150),  # nose
    55: (20, 15, 18),     # eyes
    56: (255, 255, 255),  # eye highlight
    57: (242, 172, 168),  # inner ear
    58: (252, 250, 248),  # whiskers
    59: (170, 92, 96),    # mouth
    60: (250, 238, 222),  # paws
    61: (251, 248, 244),  # white kitten fur
    62: (142, 142, 150),  # grey cap
    63: (226, 222, 224),  # white kitten shade
})
COL_ORANGE = dict(fur=50, fur2=51, stripe=52, paw=60)
COL_WHITE = dict(fur=61, fur2=61, stripe=63, paw=61)
FUR, FUR2, STRIPE, WHITE, NOSE, EYE, GLINT, EARIN, WHISK, MOUTH, PAWC = 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60


def _grid(shape):
    g = np.zeros(shape, dtype=np.uint8)
    X, Y, Z = np.meshgrid(*[np.arange(n) for n in shape], indexing="ij")
    return g, X, Y, Z


def _sup(X, Y, Z, c, r, p):
    return (np.abs((X - c[0]) / r[0]) ** p + np.abs((Y - c[1]) / r[1]) ** p + np.abs((Z - c[2]) / r[2]) ** p) <= 1.0


def _front_y(g, x, z):
    if not (0 <= x < g.shape[0] and 0 <= z < g.shape[2]):
        return None
    ys = np.where(g[x, :, z] > 0)[0]
    return int(ys.min()) if len(ys) else None


def _face(g, x, z, c, layers=2, only_fur=True):
    y = _front_y(g, x, z)
    if y is None:
        return
    for k in range(layers):
        if g[x, y + k, z] > 0:
            g[x, y + k, z] = c


# -------------------------------------------------------------------- cat parts
def build_cat_head(col=COL_ORANGE, white=False):
    FUR, FUR2, STRIPE = col['fur'], col['fur2'], col['stripe']
    g, X, Y, Z = _grid((40, 36, 44))
    cx, cy, cz = 19.5, 17.5, 15.5
    g[_sup(X, Y, Z, (cx, cy, cz), (17.5, 15.0, 14.5), 2.6)] = FUR
    for sx in (-1, 1):                                       # fluffy cheeks
        g[_sup(X, Y, Z, (cx + sx * 12, cy - 4, 9), (4.5, 4, 3.5), 2.2) & (g == 0)] = FUR2
    for sx in (-6, 0, 6):                                    # forehead stripes
        for z in range(21 if sx else 20, 29 if sx == 0 else 27):
            _face(g, int(cx + sx), z, STRIPE, 2)
    for sx in (-10, 10):
        for z in range(22, 26):
            _face(g, int(cx + sx), z, STRIPE, 2)
    for x in range(40):                                      # white muzzle
        for z in range(44):
            if ((x - cx) / 8.5) ** 2 + ((z - 9) / 4.8) ** 2 <= 1.0:
                _face(g, x, z, WHITE, 3)
    for sx in (-1, 1):                                       # big eyes
        ex = int(round(cx + sx * 7.5)); ez = 15
        for dx in range(-5, 6):
            for dz in range(-6, 7):
                if (dx / 4.3) ** 2 + (dz / 5.4) ** 2 <= 1.0:
                    _face(g, ex + dx, ez + dz, EYE, 3)
        _face(g, ex + 1, ez + 3, GLINT, 1); _face(g, ex + 2, ez + 3, GLINT, 1)
        _face(g, ex + 1, ez + 2, GLINT, 1); _face(g, ex + 2, ez + 2, GLINT, 1)
        _face(g, ex - 2, ez - 3, GLINT, 1)
    for (x, z) in ((18, 11), (19, 11), (20, 11), (21, 11), (19, 10), (20, 10)):      # nose
        y = _front_y(g, x, z)
        if y is not None:
            g[x, y - 1, z] = NOSE; g[x, y, z] = NOSE
    for (x, z) in ((19, 8), (20, 8), (18, 7), (17, 7), (21, 7), (22, 7)):             # mouth
        _face(g, x, z, MOUTH, 1)
    for sx in (-1, 1):                                       # whiskers
        for (z0, dz) in ((10, 1), (8, -1)):
            for i in range(7):
                x = int(cx + sx * (9 + i)); z = z0 + (i // 3) * dz
                y = _front_y(g, x, z)
                if y is not None and y > 0:
                    g[x, y - 1, z] = WHISK
    for sx in (-1, 1):                                       # ears
        for k in range(13):
            hw = int(round(5.8 * (1 - k / 13.0)))
            xc = cx + sx * (11 + 0.32 * k)
            dy = int(round(3.2 * (1 - k / 16.0)))
            for x in range(int(xc - hw), int(xc + hw) + 1):
                for y in range(int(cy - dy), int(cy + dy) + 1):
                    z = 25 + k
                    if 0 <= z < 44:
                        g[x, y, z] = EARIN if (y <= cy - 1 and abs(x - xc) <= max(hw - 1.6, 0)) else FUR
    if white:                                                # grey cap + ears like the video kitten
        g[(g == FUR) & (Z >= 20)] = 62
    return make_mesh(g, (cx, cy, 1.0), 31)


def build_cat_torso(col=COL_ORANGE):
    FUR, STRIPE = col['fur'], col['stripe']
    g, X, Y, Z = _grid((30, 24, 44))
    cx, cy = 14.5, 11.5
    g[_sup(X, Y, Z, (cx, cy, 21.5), (12.5, 10.0, 21.5), 2.4)] = FUR
    for z in range(44):                                      # tabby bands
        if z % 9 in (0, 1) and 6 < z < 40:
            for x in range(30):
                for y in range(24):
                    if g[x, y, z] and (abs(x - cx) > 7 or y > cy):
                        g[x, y, z] = STRIPE
    for x in range(30):                                      # white belly
        for z in range(44):
            if ((x - cx) / 7.2) ** 2 + ((z - 23) / 18.5) ** 2 <= 1.0:
                _face(g, x, z, WHITE, 3)
    return make_mesh(g, (cx, cy, 0.0), 32)


def build_cat_arm(col=COL_ORANGE):
    FUR, STRIPE, PAWC = col['fur'], col['stripe'], col['paw']
    g, X, Y, Z = _grid((10, 10, 44))
    g[_sup(X, Y, Z, (4.5, 4.5, 21.5), (4.2, 4.2, 22.0), 2.6)] = FUR
    for z in range(8, 36):
        if z % 10 in (0, 1):
            g[:, :, z][g[:, :, z] > 0] = STRIPE
    g[:, :, 0:8][g[:, :, 0:8] > 0] = PAWC
    return make_mesh(g, (4.5, 4.5, 43.5), 33)


def build_cat_leg(col=COL_ORANGE):
    FUR, PAWC = col['fur'], col['paw']
    g, X, Y, Z = _grid((12, 16, 15))
    g[_sup(X, Y, Z, (5.5, 9.5, 10.0), (4.5, 5.0, 5.0), 2.4)] = FUR
    g[_sup(X, Y, Z, (5.5, 7.5, 3.0), (4.7, 7.0, 3.5), 2.4)] = PAWC
    return make_mesh(g, (5.5, 9.5, 14.5), 34)


def build_cat_tail(col=COL_ORANGE):
    FUR, STRIPE = col['fur'], col['stripe']
    g, X, Y, Z = _grid((14, 20, 46))
    for t in np.linspace(0, 1, 90):
        c = (7.0, 3.0 + 9.0 * math.sin(t * math.pi * 0.55), 2.0 + 41.0 * t)
        r = 3.3 - 0.8 * t
        m = ((X - c[0]) ** 2 + (Y - c[1]) ** 2 + (Z - c[2]) ** 2) <= r * r
        g[m] = STRIPE if (int(t * 10) % 2 == 1 and t > 0.25) else FUR
    return make_mesh(g, (7.0, 3.0, 2.0), 35)

def build_hat(c1, c2):
    """Striped party hat with a yellow pom-pom."""
    g, X, Y, Z = _grid((20, 20, 30))
    dx, dy = X - 9.5, Y - 9.5
    r = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    for z in range(0, 25):
        rad = 8.4 * (1 - z / 26.0)
        band = np.floor(z / 3.4 + ang / (2 * np.pi) * 4).astype(int) % 2
        m = r[:, :, z] <= rad
        g[:, :, z][m & (band[:, :, z] == 0)] = c1
        g[:, :, z][m & (band[:, :, z] == 1)] = c2
    g[((X - 9.5) ** 2 + (Y - 9.5) ** 2 + (Z - 26) ** 2) <= 2.7 ** 2] = 3
    return make_mesh(g, (9.5, 9.5, -0.5), 36)


class Kit:
    """All meshes of one kitten."""
    def __init__(self, col, white, hat_cols):
        self.head, self.torso = build_cat_head(col, white), build_cat_torso(col)
        self.arm, self.leg, self.tail = build_cat_arm(col), build_cat_leg(col), build_cat_tail(col)
        self.hat = build_hat(*hat_cols)


L_ARM, Y_S, Z_S = 26.4, 30.0, 0.5            # arm length, shoulder height / forward offset
PHI_CARRY = 100.0
PHI_PLACE = math.degrees(math.acos((Y_S - (TABLE_Y - 1.2)) / L_ARM))
PHI_HANG = 8.0
CAT_X = -(Z_S + L_ARM * math.sin(math.radians(PHI_PLACE)) + 17.0)
X0, T_WALK = -300.0, 6.0
FLAME_T = (8.7, 9.1, 9.5)
T_ROSE = 11.4
T_DANCE = 16.6                                # dance starts
SPOT_A, SPOT_B = (-30.0, 48.0), (30.0, 48.0)
SC = 0.6                                       # voxel size of the cat meshes
BEAT = 0.5                                     # seconds per beat (120 bpm)


def lerp(a, b, w):
    return a + (b - a) * w


def dance_params(td):
    """The video's dance: arms out + bouncing side-to-side stomp, then paws hugged to the chest."""
    b = td / BEAT
    c = b % 8.0
    w = sstep(5.7, 6.1, c) - sstep(7.7, 8.0, c)               # 1 = paws-to-chest part
    sw = math.sin(2 * math.pi * td / (2 * BEAT))               # left/right sway (1 Hz)
    bn = abs(math.sin(2 * math.pi * td / (2 * BEAT)))           # bounce (2 Hz)
    flap = math.sin(2 * math.pi * td / BEAT + 1.0)
    p = {}
    p['x'] = lerp(2.2 * sw, 0.6 * sw, w)
    p['y'] = lerp(2.4 * bn, 0.8 * bn, w)
    p['yaw'] = lerp(9 * math.sin(2 * math.pi * td / (2 * BEAT) + math.pi / 2), 0, w)
    p['abd'] = lerp(50 + 9 * flap, -14, w)                    # arms out -> in
    p['fwd'] = lerp(24 + 8 * flap, 70, w)
    p['sy'] = lerp(0.78, 0.62, w)
    p['legabd'] = lerp(22, 3, w)
    p['liftL'] = lerp(35 * max(0.0, sw), 0, w)
    p['liftR'] = lerp(35 * max(0.0, -sw), 0, w)
    p['hroll'] = lerp(12 * sw, 5 * sw, w)
    p['hnod'] = 4 * math.sin(4 * math.pi * td / (2 * BEAT))
    p['hyaw'] = 6 * sw
    p['tail'] = 20 * sw
    return p


IDLE = dict(x=0.0, y=0.0, yaw=0.0, abd=8.0, fwd=0.0, sy=1.0, legabd=0.0, liftL=0.0, liftR=0.0,
            hroll=0.0, hnod=0.0, hyaw=0.0, tail=0.0)


class CatScene:
    T_END = 29.0

    def __init__(self):
        self.table = build_table()
        self.shadows = [build_shadow(a) for a in (0.05, 0.05, 0.05, 0.06)]
        self.cshadows = [build_shadow(a) for a in (0.07, 0.07, 0.08)]
        self.cake, self.flames = build_cake_parts()
        self.rose = build_rose()
        self.A = Kit(COL_ORANGE, False, (1, 2))            # blue + cream hat
        self.B = Kit(COL_WHITE, True, (54, 2))             # pink + cream hat

    def camera(self, t):
        d = 270 - 40 * sstep(3, 9, t) - 50 * sstep(11.4, 14.8, t) - 12 * sstep(14.5, 16.5, t)
        pitch = 14 - 6 * sstep(11.4, 14.8, t) + 2 * sstep(14.5, 16.5, t)
        k = sstep(14.5, 16.5, t)
        tx = -8.0 * sstep(10, 14, t) * (1 - k)
        return d, pitch, (tx, 32 + 6 * sstep(11.4, 14.8, t) * (1 - k), 24.0 * k)

    # ---- one kitten -----------------------------------------------------
    def emit(self, out, kit, x, z, yaw, bob, h, legs, arms, tail, extra_y=0.0):
        """h = (yaw, pitch, roll) of head; legs = (rotL, rotR) 4x4; arms = (rotL, rotR) 4x4; tail=(sway)."""
        R = T(x, bob + extra_y, z) @ Ry(yaw)
        for k, sh in enumerate(self.cshadows):
            out.append((sh, T(x, 0.06 + 0.02 * k, z) @ S(14 - 3 * k, 1, 10 - 2 * k), 3))
        out.append((kit.torso, R @ T(0, 8.5, 0) @ S(SC), 0))
        Mh = R @ T(0, 31.5, 1.0) @ Ry(h[0]) @ Rx(h[1]) @ Rz(h[2])
        out.append((kit.head, Mh @ S(SC), 0))
        out.append((kit.hat, Mh @ T(0, 16.4, -0.4) @ Rz(7) @ S(0.5), 0))
        out.append((kit.leg, R @ T(-4.2, 9.2, -0.5) @ legs[0] @ S(SC), 0))
        out.append((kit.leg, R @ T(4.2, 9.2, -0.5) @ legs[1] @ S(SC), 0))
        out.append((kit.tail, R @ T(0, 12, -5.2) @ Rz(tail) @ Rx(-8) @ S(SC), 0))
        out.append((kit.arm, R @ T(-7.2, Y_S, Z_S) @ arms[0] @ S(SC), 0))
        out.append((kit.arm, R @ T(7.2, Y_S, Z_S) @ arms[1] @ S(SC), 0))
        return R

    @staticmethod
    def dance_mats(p):
        legs = (Rz(-p['legabd']) @ Rx(-p['liftL']), Rz(p['legabd']) @ Rx(-p['liftR']))
        arms = (Rz(-p['abd']) @ Rx(-p['fwd']) @ S(1, p['sy'], 1), Rz(p['abd']) @ Rx(-p['fwd']) @ S(1, p['sy'], 1))
        return legs, arms

    def frame(self, t):
        out = [(self.table, np.eye(4), 0)]
        for k, sh in enumerate(self.shadows):
            r = 62 - 8 * k
            out.append((sh, T(0, 0.05 + 0.02 * k, 0) @ S(r, 1, r * 0.85), 3))

        # ---------------- kitten A: path (walk in -> table -> dance spot)
        def posA(tt):
            u = clamp(tt / T_WALK); e = u * (2 - u)
            x = X0 + (CAT_X - X0) * e
            z = 0.0
            m = sstep(14.0, 16.0, tt)
            return x + (SPOT_A[0] - CAT_X) * m, z + SPOT_A[1] * m
        xA, zA = posA(t)
        xa2, za2 = posA(t + 0.05)
        speedA = math.hypot(xa2 - xA, za2 - zA) / 0.05
        ampA = clamp(speedA / 25.0)
        distA = 0.0
        for i in range(1, 61):                                      # distance walked so far (for the leg cycle)
            ta = t * i / 60.0
            p0, p1 = posA(ta - t / 60.0 if i > 1 else 0.0), posA(ta)
            distA += math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        phaseA = math.pi * distA / 10.0
        bobA = ampA * 0.9 * abs(math.sin(phaseA))

        phi = PHI_CARRY + (PHI_PLACE - PHI_CARRY) * sstep(6.0, 6.9, t) + (PHI_HANG - PHI_PLACE) * sstep(7.3, 8.2, t)
        tip_y = Y_S - L_ARM * math.cos(math.radians(phi))
        tip_z = Z_S + L_ARM * math.sin(math.radians(phi))
        holding = t < 7.3
        cake_x = xA + tip_z + 17.0 if holding else 0.0
        base_y = tip_y + 1.2 + bobA if holding else TABLE_Y
        cake_M = T(cake_x, base_y, 0) @ S(0.5)
        out.append((self.cake, cake_M, 0))
        for k, (fp, pos) in enumerate(self.flames):
            uu = (t - FLAME_T[k]) / 0.4
            if uu <= 0:
                continue
            sc = uu * (1 + 0.45 * (1 - uu)) if uu < 1 else 1.0
            fl = 1 + 0.09 * math.sin(t * 19 + k * 2) + 0.05 * math.sin(t * 33 + k) if uu >= 1 else 1.0
            out.append((fp, cake_M @ T(*pos) @ S(sc, sc * fl, sc), 1))
            out.append((fp, cake_M @ T(*pos) @ T(0, 1.2, 0) @ S(sc * 1.9, sc * 1.9 * fl, sc * 1.9), 2))

        turn = sstep(9.8, 10.9, t)
        yawA = 90.0 * (1 - turn) + 24.0 * sstep(14.0, 14.5, t) * (1 - sstep(15.6, 16.3, t))
        head_yaw = -70.0 * (1 - sstep(6.3, 7.1, t)) * (1 - turn)
        nod = 10 * sstep(8.2, 8.7, t) * (1 - sstep(10.0, 10.5, t))
        swA = ampA * 28 * math.sin(phaseA) + 16 * math.sin(math.pi * clamp((t - 9.8) / 1.1))

        dw = sstep(T_DANCE - 0.3, T_DANCE + 0.3, t)
        td = max(0.0, t - T_DANCE)
        pd = dance_params(td)
        pA = {k: lerp(IDLE[k], pd[k], dw) for k in IDLE}
        dlegs, darms = self.dance_mats(pA)

        pr = sstep(T_ROSE, T_ROSE + 0.9, t) * (1 - sstep(13.6, 14.4, t))
        phi_r = PHI_HANG + 57.0 * pr if t >= T_ROSE else phi
        yaw_in = 10.0 * pr
        carry_or_idle_arms = (Rx(-phi), Ry(yaw_in) @ Rx(-phi_r))
        legsA = (Rx(swA), Rx(-swA))
        if dw > 0:
            legsA = (legsA[0] @ dlegs[0], legsA[1] @ dlegs[1])
        armsA = carry_or_idle_arms if t < T_DANCE - 0.3 else tuple(
            carry_or_idle_arms[i] if dw < 0.01 else lerp_mat(carry_or_idle_arms[i], darms[i], dw) for i in (0, 1))
        R = self.emit(out, self.A, xA + pA['x'], zA, yawA * (1 - dw) + pA['yaw'], bobA + pA['y'],
                      (head_yaw * (1 - dw) + pA['hyaw'], nod * (1 - dw) + pA['hnod'] + 1.2 * math.sin(t * 1.6), pA['hroll']),
                      legsA, armsA, 14 * math.sin(t * 3.1) * (1 - dw) + pA['tail'])
        if T_ROSE <= t < 14.5:
            pocket = np.array([0.0, 22.0, 0.0])
            tip = (T(7.2, Y_S, Z_S) @ Ry(yaw_in) @ Rx(-phi_r) @ np.array([0, -L_ARM, 0, 1.0]))[:3]
            pos = pocket + (tip - pocket) * sstep(0.0, 0.7, pr)
            ang = 70.0 * sstep(0.1, 1.0, pr) + 3 * math.sin(t * 2.3) * pr
            sr = 0.3 + 0.8 * sstep(0.0, 0.6, pr)
            out.append((self.rose, R @ T(*pos) @ Ry(yaw_in) @ Rx(ang) @ S(sr), 0))

        # ---------------- kitten B joins from the right for the dance
        if t >= 13.3:
            def posB(tt):
                m = sstep(13.4, 16.0, tt)
                return SPOT_B[0] + (230.0 - SPOT_B[0]) * (1 - m), SPOT_B[1]
            xB, zB = posB(t)
            speedB = abs(posB(t + 0.05)[0] - xB) / 0.05
            ampB = clamp(speedB / 25.0)
            phaseB = math.pi * (230.0 - xB) / 10.0
            bobB = ampB * 0.9 * abs(math.sin(phaseB))
            yawB = -90.0 * (1 - sstep(15.4, 16.2, t))
            pB = {k: lerp(IDLE[k], pd[k], dw) for k in IDLE}
            blegs, barms = self.dance_mats(pB)
            swB = ampB * 28 * math.sin(phaseB)
            legsB = (Rx(swB) @ blegs[0], Rx(-swB) @ blegs[1])
            self.emit(out, self.B, xB + pB['x'], zB, yawB + pB['yaw'], bobB + pB['y'],
                      (pB['hyaw'], pB['hnod'] + 1.2 * math.sin(t * 1.6 + 1), pB['hroll']),
                      legsB, barms, 14 * math.sin(t * 3.3) * (1 - dw) + pB['tail'])
        out.sort(key=lambda a: a[2])
        return out


def lerp_mat(a, b, w):
    """Blend two rotation matrices (fine for the small angle differences used here)."""
    m = a * (1 - w) + b * w
    for i in range(3):                                         # re-orthonormalise the columns of the 3x3 part
        pass
    u, _, vt = np.linalg.svd(m[:3, :3])
    r = np.eye(4); r[:3, :3] = u @ vt
    return r


# --------------------------------------------------------------------- viewer
BG = (0.93, 0.915, 0.955)   # soft white-lavender studio


def run(scene):
    import pygame
    from pygame.locals import DOUBLEBUF, OPENGL, RESIZABLE, QUIT, KEYDOWN, K_ESCAPE, K_r, K_SPACE
    from OpenGL.GL import (
        glEnable, glDisable, GL_DEPTH_TEST, GL_LIGHTING, GL_LIGHT0, GL_COLOR_MATERIAL,
        glColorMaterial, GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE, GL_NORMALIZE,
        glLightfv, GL_POSITION, GL_DIFFUSE, glLightModelfv, GL_LIGHT_MODEL_AMBIENT,
        glClearColor, glClear, GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, glMatrixMode,
        GL_PROJECTION, GL_MODELVIEW, glLoadIdentity, glViewport, glTranslatef, glRotatef,
        glEnableClientState, glDisableClientState, GL_VERTEX_ARRAY, GL_NORMAL_ARRAY,
        GL_COLOR_ARRAY, glVertexPointer, glNormalPointer, glColorPointer, GL_FLOAT,
        glDrawArrays, GL_TRIANGLES, glShadeModel, glPushMatrix, glPopMatrix,
        glMultMatrixf, glColor4f, glBlendFunc, GL_BLEND, GL_SRC_ALPHA, GL_ONE, glDepthMask,
        GL_FALSE, GL_TRUE, GL_ONE_MINUS_SRC_ALPHA, GL_SMOOTH, glFogi, glFogf, glFogfv, GL_FOG, GL_FOG_MODE, GL_LINEAR,
        GL_FOG_START, GL_FOG_END, GL_FOG_COLOR)
    from OpenGL.GLU import gluPerspective

    pygame.init()
    pygame.display.set_caption("Lego Birthday - hold the mouse to spin the camera")
    pygame.display.set_mode((1280, 800), DOUBLEBUF | OPENGL | RESIZABLE)

    glEnable(GL_DEPTH_TEST); glEnable(GL_LIGHTING); glEnable(GL_LIGHT0)
    glEnable(GL_COLOR_MATERIAL); glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
    glEnable(GL_NORMALIZE); glShadeModel(GL_SMOOTH)
    glLightfv(GL_LIGHT0, GL_DIFFUSE, (0.85, 0.85, 0.85, 1.0))
    glLightModelfv(GL_LIGHT_MODEL_AMBIENT, (0.5, 0.5, 0.52, 1.0))
    glClearColor(*BG, 1)
    glEnable(GL_FOG); glFogi(GL_FOG_MODE, GL_LINEAR)
    glFogf(GL_FOG_START, 300.0); glFogf(GL_FOG_END, 680.0); glFogfv(GL_FOG_COLOR, (*BG, 1.0))
    glEnableClientState(GL_VERTEX_ARRAY); glEnableClientState(GL_NORMAL_ARRAY)

    t, yaw, zoom, held = 0.0, 0.0, 1.0, False
    clock = pygame.time.Clock()
    while True:
        dt = clock.tick(60) / 1000.0
        for e in pygame.event.get():
            if e.type == QUIT:
                return
            if e.type == KEYDOWN:
                if e.key == K_ESCAPE:
                    return
                if e.key in (K_r, K_SPACE):
                    t = 0.0
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                held = True; pygame.mouse.get_rel()
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                held = False
            elif e.type == pygame.MOUSEMOTION and held:
                yaw += e.rel[0] * 0.5
            elif e.type == pygame.MOUSEWHEEL:
                zoom = clamp(zoom * (0.92 ** e.y), 0.4, 2.5)
        t += dt
        if t > scene.T_END:
            t = 0.0
        if held:
            yaw += 90.0 * dt
        else:
            yaw += (round(yaw / 360.0) * 360.0 - yaw) * min(1.0, dt * 2.5)

        w, h = pygame.display.get_window_size()
        asp = w / max(h, 1)
        fovy = math.degrees(2 * math.atan(math.tan(math.radians(17.5)) * max(1.0, 1.35 / asp)))
        glViewport(0, 0, w, h)
        glMatrixMode(GL_PROJECTION); glLoadIdentity(); gluPerspective(fovy, asp, 1.0, 2000.0)
        glMatrixMode(GL_MODELVIEW); glLoadIdentity()
        glLightfv(GL_LIGHT0, GL_POSITION, (0.4, 0.8, 1.0, 0.0))
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        d, pitch, tgt = scene.camera(t)
        glTranslatef(0, 0, -d * zoom); glRotatef(pitch, 1, 0, 0); glRotatef(yaw, 0, 1, 0)
        glTranslatef(-tgt[0], -tgt[1], -tgt[2])

        for part, M, mode in scene.frame(t):
            glPushMatrix()
            glMultMatrixf(np.ascontiguousarray(M.T, dtype=np.float32))
            glVertexPointer(3, GL_FLOAT, 0, part.V)
            glNormalPointer(GL_FLOAT, 0, part.N)
            if mode == 0:
                glEnableClientState(GL_COLOR_ARRAY); glColorPointer(3, GL_FLOAT, 0, part.C)
            elif mode == 1:
                glDisable(GL_LIGHTING)
                glEnableClientState(GL_COLOR_ARRAY); glColorPointer(3, GL_FLOAT, 0, part.C)
            elif mode == 2:
                glDisable(GL_LIGHTING); glDisableClientState(GL_COLOR_ARRAY)
                glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA, GL_ONE); glDepthMask(GL_FALSE)
                glColor4f(1.0, 0.62, 0.2, 0.2)
            else:                                   # soft contact shadow
                glDisable(GL_LIGHTING); glDisableClientState(GL_COLOR_ARRAY)
                glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA); glDepthMask(GL_FALSE)
                glColor4f(0.32, 0.26, 0.42, part.alpha)
            glDrawArrays(GL_TRIANGLES, 0, part.n)
            if mode:
                glEnable(GL_LIGHTING); glDisable(GL_BLEND); glDepthMask(GL_TRUE)
            glPopMatrix()
        pygame.display.flip()


if __name__ == "__main__":
    run(CatScene())
