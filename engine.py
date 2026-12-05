"""
Case engine: builds the three parts of a rugged 3-part phone case (PETG back shell, PETG front frame,
TPU outer sleeve) from a flat dict of parameters. Geometry is a signed-distance field meshed with
marching cubes, so every part comes out watertight. Units: mm.

Coordinates (assembled): X = width (+X = right as seen from the front, phone upright),
Y = length (+Y = top end), Z = thickness (outside of the back = 0, front of the phone = +Z).
Positions along the phone's length are given as "mm from the top end of the phone".
"""
import numpy as np
from skimage import measure

# group, key, label, default, min, max, step
SPEC = [
    ("Phone", "ph_w", "Phone width", 75.5, 40, 120, 0.1),
    ("Phone", "ph_l", "Phone length", 163.7, 80, 220, 0.1),
    ("Phone", "ph_t", "Phone thickness (incl. bump)", 8.8, 5, 16, 0.1),
    ("Phone", "corner_r", "Phone corner radius", 9.0, 2, 20, 0.5),

    ("Fit & walls", "clr", "Clearance around phone (each side)", 0.35, 0.0, 1.5, 0.05),
    ("Fit & walls", "wall", "Inner shell wall", 1.8, 1.0, 3.0, 0.1),
    ("Fit & walls", "floor", "Back floor thickness", 1.6, 1.0, 6.0, 0.1),
    ("Fit & walls", "lip_inset", "Front frame screen-window inset", 2.2, 0.5, 6.0, 0.1),
    ("Fit & walls", "lip_r", "Screen-window corner radius", 7.0, 2, 15, 0.5),
    ("Fit & walls", "sleeve_t", "TPU sleeve wall", 2.4, 1.2, 4.0, 0.1),
    ("Fit & walls", "sleeve_gap", "Gap between shell and sleeve", 0.15, 0.0, 0.6, 0.05),
    ("Fit & walls", "sleeve_open", "Sleeve opening inset (front & back)", 0.6, 0.0, 4.0, 0.1),
    ("Fit & walls", "rim_t", "Sleeve back rim thickness", 1.4, 0.8, 3.0, 0.1),
    ("Fit & walls", "front_lip_t", "Sleeve front lip thickness", 1.25, 0.6, 3.0, 0.05),
    ("Fit & walls", "grooves", "Grip grooves on sides (1 = on, 0 = off)", 1, 0, 1, 1),
    ("Fit & walls", "groove_depth", "Grip groove depth", 0.6, 0.2, 1.2, 0.1),

    ("Camera window (back)", "cam_cx", "Window centre X (0 = centred)", 0.0, -30, 30, 0.1),
    ("Camera window (back)", "cam_d0", "Window starts, mm from top end", 7.0, 0, 120, 0.5),
    ("Camera window (back)", "cam_d1", "Window ends, mm from top end", 60.0, 5, 160, 0.5),
    ("Camera window (back)", "cam_w", "Window width", 60.0, 10, 100, 0.5),
    ("Camera window (back)", "cam_r", "Window corner radius", 6.0, 1, 20, 0.5),

    ("Side buttons", "slot_zoff", "Button height above floor", 4.4, 1, 10, 0.1),
    ("Side buttons", "slot_hz", "Slot half-height", 3.5, 1.5, 6, 0.1),
    ("Side buttons", "rb1_s", "Right button 1 starts (from top end)", 46.5, 0, 160, 0.5),
    ("Side buttons", "rb1_e", "Right button 1 ends", 61.5, 0, 160, 0.5),
    ("Side buttons", "rb2_s", "Right button 2 starts", 68.5, 0, 160, 0.5),
    ("Side buttons", "rb2_e", "Right button 2 ends", 84.5, 0, 160, 0.5),
    ("Side buttons", "lv_s", "Left volume rocker starts", 51.5, 0, 160, 0.5),
    ("Side buttons", "lv_e", "Left volume rocker ends", 80.5, 0, 160, 0.5),
    ("Side buttons", "membrane", "TPU membrane thickness at buttons", 1.2, 0.6, 2.0, 0.1),
    ("Side buttons", "bump", "Button bump height", 0.6, 0.0, 1.5, 0.1),
    ("Side buttons", "nub_gap", "Nub gap to phone side", 0.5, 0.0, 1.5, 0.05),

    ("Bottom openings", "end_zoff", "Opening height above floor (all ends)", 4.4, 1, 10, 0.1),
    ("Bottom openings", "usb_x", "USB-C centre X", -2.5, -35, 35, 0.1),
    ("Bottom openings", "usb_w", "USB-C opening width", 17.0, 6, 40, 0.5),
    ("Bottom openings", "usb_h", "USB-C opening height", 6.8, 3, 12, 0.1),
    ("Bottom openings", "spk_x", "Speaker centre X", 18.5, -35, 35, 0.1),
    ("Bottom openings", "spk_w", "Speaker opening width", 17.0, 4, 40, 0.5),
    ("Bottom openings", "spk_h", "Speaker opening height", 5.0, 2, 12, 0.1),
    ("Bottom openings", "sim_x", "SIM tray centre X", -23.0, -35, 35, 0.1),
    ("Bottom openings", "sim_w", "SIM tray opening width", 18.0, 4, 40, 0.5),
    ("Bottom openings", "sim_h", "SIM tray opening height", 5.0, 2, 12, 0.1),

    ("Top openings", "mic3_x", "3-hole speaker/mic centre X", -6.6, -35, 35, 0.1),
    ("Top openings", "mic3_w", "3-hole opening width", 13.0, 3, 40, 0.5),
    ("Top openings", "mic3_h", "3-hole opening height", 5.0, 2, 12, 0.1),
    ("Top openings", "mic_x", "Small mic hole centre X", 24.0, -35, 35, 0.1),
    ("Top openings", "mic_w", "Small mic hole width", 6.0, 2, 20, 0.5),
    ("Top openings", "mic_h", "Small mic hole height", 4.0, 2, 12, 0.1),
]
DEFAULTS = {k: d for _, k, _, d, _, _, _ in SPEC}
LIMITS = {k: (lo, hi) for _, k, _, _, lo, hi, _ in SPEC}


def clean_params(p):
    """Fill in defaults, drop unknown keys, clamp to limits."""
    out = dict(DEFAULTS)
    for k, v in (p or {}).items():
        if k in LIMITS:
            try:
                v = float(v)
            except (TypeError, ValueError):
                continue
            lo, hi = LIMITS[k]
            out[k] = min(max(v, lo), hi)
    return out


# ---------------------------------------------------------------- SDF helpers
def rr2(X, Y, prof):
    hw, hl, r = prof
    qx = np.abs(X) - (hw - r)
    qy = np.abs(Y) - (hl - r)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def ext(sd2, Z, z0, z1):
    return np.maximum(sd2, np.maximum(z0 - Z, Z - z1))


def union(*a):
    r = a[0]
    for x in a[1:]:
        r = np.minimum(r, x)
    return r


def diff(a, b):
    return np.maximum(a, -b)


def rbox3(X, Y, Z, c, h, r):
    r = max(0.0, min(r, h[0], h[1], h[2]))
    qx = np.abs(X - c[0]) - (h[0] - r)
    qy = np.abs(Y - c[1]) - (h[1] - r)
    qz = np.abs(Z - c[2]) - (h[2] - r)
    out = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
    return out + np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - r


def grid(res, hx, hy, z0, z1):
    x = np.arange(-hx, hx + res, res, dtype=np.float32)
    y = np.arange(-hy, hy + res, res, dtype=np.float32)
    z = np.arange(z0, z1 + res, res, dtype=np.float32)
    X, Y, Z = np.meshgrid(x, y, z, indexing='ij', sparse=True)
    return (float(x[0]), float(y[0]), float(z[0])), X, Y, Z


class Geo:
    """Derived dimensions for one parameter set."""
    def __init__(self, p):
        self.p = p
        self.cw = p['ph_w'] / 2 + p['clr']
        self.cl = p['ph_l'] / 2 + p['clr']
        self.cr = p['corner_r'] + p['clr']
        FL = p['floor']
        self.FL = FL
        self.cav_z1 = FL + p['ph_t'] + 0.4
        self.top_z = self.cav_z1 + 1.2
        self.split = FL + 4.8
        self.tongue = FL + 7.0
        self.band0 = FL + 4.9
        self.band1 = FL + 7.2
        self.xin = self.cw + p['wall'] + p['sleeve_gap']
        self.xout = self.xin + p['sleeve_t']
        self.yout = self.cl + p['wall'] + p['sleeve_gap'] + p['sleeve_t']
        self.back0 = -p['rim_t']
        self.front1 = self.top_z + p['sleeve_gap'] + p['front_lip_t']

    def prof(self, off):
        return (self.cw + off, self.cl + off, max(self.cr + off, 0.5))

    def slots(self):
        p = self.p
        out = []
        for side, s, e in [(+1, p['rb1_s'], p['rb1_e']), (+1, p['rb2_s'], p['rb2_e']), (-1, p['lv_s'], p['lv_e'])]:
            if e - s >= 3.5:
                yh, yl = p['ph_l'] / 2 - s, p['ph_l'] / 2 - e
                out.append((side, (yh + yl) / 2, (yh - yl) / 2))
        return out

    def ends(self):
        p = self.p
        return [(p['usb_x'], -1, p['usb_w'], p['usb_h']), (p['spk_x'], -1, p['spk_w'], p['spk_h']),
                (p['sim_x'], -1, p['sim_w'], p['sim_h']), (p['mic3_x'], +1, p['mic3_w'], p['mic3_h']),
                (p['mic_x'], +1, p['mic_w'], p['mic_h'])]


def end_cuts(g, X, Y, Z):
    zc = g.FL + g.p['end_zoff']
    return union(*[rbox3(X, Y, Z, (cx, end * (g.cl + 4.0), zc), (w / 2, 6.5, h / 2), 1.5)
                   for cx, end, w, h in g.ends()])


def slot_cuts(g, X, Y, Z):
    zc = g.FL + g.p['slot_zoff']
    cuts = [rbox3(X, Y, Z, (side * (g.cw + 3.9), cy, zc), (5.5, hy, g.p['slot_hz']), 1.5)
            for side, cy, hy in g.slots()]
    return union(*cuts) if cuts else None


def button_parts(g, X, Y, Z):
    """TPU button covers: recess (cut) around a raised bump, plus nub reaching to the phone button (add)."""
    p = g.p
    zc = g.FL + p['slot_zoff']
    bh = max(p['slot_hz'] - 1.0, 0.5)
    nub_tip = p['ph_w'] / 2 + p['nub_gap']
    x0 = g.xout - p['membrane']
    recess, adds = [], []
    for side, cy, hy in g.slots():
        bl = hy - 1.5
        if bl < 0.5:
            continue
        Xs = side * X
        recess.append(rbox3(Xs, Y, Z, (x0 + 2.1, cy, zc), (2.1, bl + 2.2, bh + 1.8), 1.5))
        hx1 = (g.xout + p['bump'] - x0 + 0.1) / 2
        adds.append(rbox3(Xs, Y, Z, ((x0 - 0.1 + g.xout + p['bump']) / 2, cy, zc), (hx1, bl, bh), 0.9))
        hx2 = (g.xin + 0.15 - nub_tip) / 2
        if hx2 > 0.1:
            adds.append(rbox3(Xs, Y, Z, ((nub_tip + g.xin + 0.15) / 2, cy, zc), (hx2, bl, bh), 0.9))
    if not recess:
        return None, None
    return union(*recess), union(*adds)


# ---------------------------------------------------------------- meshing
def mesh(sd, origin, res):
    v, f, _, _ = measure.marching_cubes(sd, 0.0, spacing=(res,) * 3)
    v = (v + np.array(origin)).astype(np.float32)
    vol = np.einsum('ij,ij->', v[f[:, 0]].astype(np.float64), np.cross(v[f[:, 1]].astype(np.float64), v[f[:, 2]].astype(np.float64))) / 6
    if vol < 0:
        f = f[:, ::-1]
    return v, np.ascontiguousarray(f, dtype=np.uint32)


def vertex_normals(v, f):
    tri = v[f]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n = np.zeros_like(v)
    for i in range(3):
        np.add.at(n, f[:, i], fn)
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    return (n / np.maximum(ln, 1e-12)).astype(np.float32)


# ---------------------------------------------------------------- parts (assembled coordinates)
def back_shell(g, res):
    p = g.p
    hx, hy = g.cw + p['wall'] + 1.5, g.cl + p['wall'] + 1.5
    o, X, Y, Z = grid(res, hx, hy, -1.5, g.tongue + 1.5)
    S, T, C = rr2(X, Y, g.prof(p['wall'])), rr2(X, Y, g.prof(0.8)), rr2(X, Y, g.prof(0))
    body = union(ext(S, Z, 0, g.split), ext(T, Z, g.split, g.tongue))
    sd = diff(body, ext(C, Z, g.FL, g.tongue + 3.5))
    cw_, ch_ = p['cam_w'] / 2, (p['cam_d1'] - p['cam_d0']) / 2
    cy = p['ph_l'] / 2 - (p['cam_d0'] + p['cam_d1']) / 2
    cam = ext(rr2(X - p['cam_cx'], Y - cy, (cw_, ch_, min(p['cam_r'], cw_, ch_))), Z, -2, g.FL + 2.4)
    cuts = [cam, end_cuts(g, X, Y, Z)]
    sc = slot_cuts(g, X, Y, Z)
    if sc is not None:
        cuts.append(sc)
    return mesh(diff(sd, union(*cuts)), o, res)


def front_frame(g, res):
    p = g.p
    hx, hy = g.cw + p['wall'] + 1.5, g.cl + p['wall'] + 1.5
    o, X, Y, Z = grid(res, hx, hy, g.band0 - 1.0, g.top_z + 1.5)
    S, B1, C = rr2(X, Y, g.prof(p['wall'])), rr2(X, Y, g.prof(1.0)), rr2(X, Y, g.prof(0))
    LIP = rr2(X, Y, (g.cw - p['lip_inset'], g.cl - p['lip_inset'], p['lip_r']))
    upper = ext(S, Z, g.band1, g.top_z)
    band = diff(ext(S, Z, g.band0, g.band1), ext(B1, Z, g.band0 - 1.5, g.band1))
    sd = union(upper, band)
    sd = diff(sd, union(ext(C, Z, g.FL + 6.4, g.cav_z1), ext(LIP, Z, g.cav_z1 - 0.5, g.top_z + 2.0)))
    cuts = [end_cuts(g, X, Y, Z)]
    sc = slot_cuts(g, X, Y, Z)
    if sc is not None:
        cuts.append(sc)
    return mesh(diff(sd, union(*cuts)), o, res)


def sleeve(g, res):
    p = g.p
    hx, hy = g.xout + p['bump'] + 1.5, g.yout + 1.5
    o, X, Y, Z = grid(res, hx, hy, g.back0 - 1.6, g.front1 + 1.5)
    OUT = rr2(X, Y, g.prof(p['wall'] + p['sleeve_gap'] + p['sleeve_t']))
    POCKET = rr2(X, Y, g.prof(p['wall'] + p['sleeve_gap']))
    OPEN = rr2(X, Y, g.prof(-p['sleeve_open']))
    sd = ext(OUT, Z, g.back0, g.front1)
    if p['grooves'] >= 0.5:
        wy = np.mod(Y + 3.0, 6.0) - 3.0
        groove = np.maximum(np.maximum(np.abs(wy) - 0.9, (g.xout - p['groove_depth']) - np.abs(X)), np.abs(Y) - 45)
        sd = diff(sd, groove)
    recess, adds = button_parts(g, X, Y, Z)
    cuts = [ext(POCKET, Z, 0.0, g.top_z + p['sleeve_gap']),
            ext(OPEN, Z, g.back0 - 1.6, 0.2),
            ext(OPEN, Z, g.top_z - 0.5, g.front1 + 2.0),
            end_cuts(g, X, Y, Z)]
    if recess is not None:
        cuts.append(recess)
    sd = diff(sd, union(*cuts))
    if adds is not None:
        sd = union(sd, adds)
    return mesh(sd, o, res)


PARTS = {'shell': back_shell, 'frame': front_frame, 'sleeve': sleeve}


def build(params, res, which=('shell', 'frame', 'sleeve')):
    """Return {name: (verts, faces)} in assembled coordinates."""
    g = Geo(clean_params(params))
    out = {}
    for name in which:
        try:
            out[name] = PARTS[name](g, res)
        except ValueError:      # empty surface, e.g. impossible parameter combination
            pass
    return out


def to_print_orientation(name, v, params):
    """Move a part into its print orientation (shell as-is, frame flipped lip-down, sleeve rim on the bed)."""
    g = Geo(clean_params(params))
    v = v.copy()
    if name == 'frame':
        v[:, 0] = -v[:, 0]
        v[:, 2] = g.top_z - v[:, 2]
    elif name == 'sleeve':
        v[:, 2] -= g.back0
    return v


def write_stl(path, v, f):
    tri = v[f].astype(np.float32)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(f), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
    rec['n'] = n
    rec['v'] = tri
    with open(path, 'wb') as fh:
        fh.write(b'Case Studio'.ljust(80, b' '))
        fh.write(np.uint32(len(f)).tobytes())
        fh.write(rec.tobytes())


def mesh_report(v, f):
    e = np.sort(np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    _, cnt = np.unique(e, axis=0, return_counts=True)
    return int((cnt != 2).sum())
