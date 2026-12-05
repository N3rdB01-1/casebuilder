"""
Case engine with the kickstand door: wraps the CadQuery script (case_cq.py) in the interface the app uses
(SPEC, DEFAULTS, clean_params, build, vertex_normals, to_print_orientation, export_step).

Every slider sets one named parameter of the script. For each parameter set the script is run again with those
values placed right after its own assignments, so everything it derives from them is recalculated.
The original signed-distance engine is still in engine.py (no door, STL only) and is not used by the app.
"""
import ast
import math  # noqa: F401  (used by case_cq.py; imported here so PyInstaller bundles it)
import os
from collections import OrderedDict

import cadquery as cq
import numpy as np

SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'case_cq.py')

# group, key, label, default, min, max, step
SPEC = [
    ("Phone", "ph_w", "Phone width", 75.5, 40, 120, 0.1),
    ("Phone", "ph_l", "Phone length", 163.7, 80, 220, 0.1),
    ("Phone", "ph_t", "Phone thickness (incl. bump)", 8.8, 5, 16, 0.1),
    ("Phone", "corner_r", "Phone corner radius", 9.0, 2, 20, 0.5),

    ("Kickstand door", "kickstand", "Kickstand door (1 = on, 0 = off)", 1, 0, 1, 1),
    ("Kickstand door", "ks_yc", "Door position along the phone (+ = toward the top)", -10.0, -60, 40, 0.5),
    ("Kickstand door", "ks_x", "Door position across the phone (hinge X, 0 = centre)", 0.0, -30, 25, 0.5),
    ("Kickstand door", "ks_gap", "Gap between door and case (3 free sides)", 0.40, 0.15, 1.2, 0.05),
    ("Kickstand door", "ks_len", "Door length (hinge length)", 50.0, 30, 100, 0.5),
    ("Kickstand door", "ks_w", "Door width (hinge to free edge)", 35.0, 12, 50, 0.5),

    ("Kickstand hinge", "hinge_clr", "Hinge barrel gap (radial)", 0.35, 0.2, 0.6, 0.05),
    ("Kickstand hinge", "hinge_ax", "Gap between knuckles (axial)", 0.35, 0.2, 0.6, 0.05),
    ("Kickstand hinge", "pin_clr", "Pin to socket gap", 0.35, 0.2, 0.5, 0.05),
    ("Kickstand hinge", "pin_d", "Pin cone diameter", 1.4, 0.8, 1.8, 0.1),
    ("Kickstand hinge", "hinge_od", "Hinge barrel diameter", 2.8, 2.0, 4.0, 0.1),
    ("Kickstand hinge", "stop_deg", "Opening angle of the hard stop (deg)", 55.0, 30, 80, 1),
    ("Kickstand hinge", "detent", "Detent overlap (holds the door shut)", 0.30, 0.1, 0.7, 0.05),

    ("Camera window (back)", "cam_cx", "Window centre X (0 = centred)", 0.0, -30, 30, 0.1),
    ("Camera window (back)", "cam_d0", "Window starts, mm from top end", 7.0, 0, 120, 0.5),
    ("Camera window (back)", "cam_d1", "Window ends, mm from top end", 60.0, 5, 160, 0.5),
    ("Camera window (back)", "cam_w", "Window width", 60.0, 10, 100, 0.5),
    ("Camera window (back)", "cam_r", "Window corner radius", 6.0, 1, 20, 0.5),
    ("Camera window (back)", "guard", "TPU camera guard (1 = on, 0 = off)", 1, 0, 1, 1),
    ("Camera window (back)", "guard_w", "Guard frame width", 2.794, 1.0, 6.0, 0.001),
    ("Camera window (back)", "guard_t", "Guard thickness", 1.5, 0.8, 3.0, 0.1),

    ("Fit & walls", "clr", "Clearance around phone (each side)", 0.35, 0.0, 1.5, 0.05),
    ("Fit & walls", "wall", "Inner shell wall", 1.8, 1.0, 3.0, 0.1),
    ("Fit & walls", "floor", "Back floor thickness", 3.0, 1.0, 6.0, 0.1),
    ("Fit & walls", "lip_inset", "Front frame screen-window inset", 2.2, 0.5, 6.0, 0.1),
    ("Fit & walls", "lip_r", "Screen-window corner radius", 7.0, 2, 15, 0.5),
    ("Fit & walls", "sleeve_t", "TPU sleeve wall", 2.4, 1.2, 4.0, 0.1),
    ("Fit & walls", "sleeve_gap", "Gap between shell and sleeve", 0.15, 0.0, 0.6, 0.05),
    ("Fit & walls", "sleeve_open", "Sleeve opening inset (front & back)", 0.6, 0.0, 4.0, 0.1),
    ("Fit & walls", "rim_t", "Sleeve back rim thickness", 1.4, 0.8, 3.0, 0.1),
    ("Fit & walls", "front_lip_t", "Sleeve front lip thickness", 1.25, 0.6, 3.0, 0.05),
    ("Fit & walls", "grooves", "Grip grooves on sides (1 = on, 0 = off)", 1, 0, 1, 1),
    ("Fit & walls", "groove_depth", "Grip groove depth", 0.6, 0.2, 1.2, 0.1),

    ("Sleeve feet", "feet", "Landscape feet (1 = on, 0 = off)", 1, 0, 1, 1),
    ("Sleeve feet", "foot_len", "Foot length", 18.0, 6, 25, 0.5),
    ("Sleeve feet", "foot_proud", "Foot stands out", 1.0, 0.4, 3.0, 0.1),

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

# slider key -> script parameter name (keys that need arithmetic are handled in _overrides)
DIRECT = dict(
    ph_w='PH_W', ph_l='PH_L', ph_t='PH_T', corner_r='CORNER_R', clr='CLR', wall='WALL', floor='FLOOR',
    lip_inset='LIP_INSET', lip_r='LIP_R', sleeve_t='SLEEVE_T', sleeve_gap='SLEEVE_GAP', sleeve_open='SLEEVE_OPEN',
    rim_t='RIM_T', front_lip_t='FRONT_LIP_T', groove_depth='GROOVE_DEPTH',
    ks_yc='KS_YC', ks_x='KS_X', ks_gap='KS_GAP', ks_len='KS_LEN', ks_w='KS_W', hinge_clr='HINGE_CLR',
    hinge_ax='HINGE_AX', pin_clr='PIN_CLR', pin_d='PIN_D', hinge_od='HINGE_OD', stop_deg='STOP_DEG',
    detent='DETENT_INTERF',
    cam_cx='CAM_X', cam_d0='CAM_TOP', cam_w='CAM_W', cam_r='CAM_R', guard_w='GUARD_W', guard_t='GUARD_T',
    foot_len='FOOT_LEN', foot_proud='FOOT_PROUD',
    slot_zoff='SLOT_DZ', slot_hz='SLOT_HZ', membrane='MEMBRANE', bump='BUMP', nub_gap='NUB_GAP', end_zoff='END_DZ',
    usb_x='USB_X', usb_w='USB_W', usb_h='USB_H', spk_x='SPK_X', spk_w='SPK_W', spk_h='SPK_H',
    sim_x='SIM_X', sim_w='SIM_W', sim_h='SIM_H', mic3_x='MIC3_X', mic3_w='MIC3_W', mic3_h='MIC3_H',
    mic_x='MIC_X', mic_w='MIC_W', mic_h='MIC_H')
SWITCHES = dict(kickstand='KICKSTAND', guard='CAM_GUARD', feet='FEET', grooves='GROOVES')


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


def _overrides(p):
    o = {name: p[key] for key, name in DIRECT.items()}
    o.update({name: p[key] >= 0.5 for key, name in SWITCHES.items()})
    o['CAM_H'] = p['cam_d1'] - p['cam_d0']
    slots = [(+1, p['rb1_s'], p['rb1_e']), (+1, p['rb2_s'], p['rb2_e']), (-1, p['lv_s'], p['lv_e'])]
    if any(e - s < 3.5 for _, s, e in slots):
        raise ValueError('Each side-button slot must end at least 3.5 mm after it starts.')
    o['SLOTS'] = slots
    return o


def _assigned_names(node):
    if not isinstance(node, ast.Assign):
        return []
    return [n.id for t in node.targets for n in ast.walk(t) if isinstance(n, ast.Name)]


def _load_script(params):
    """Run case_cq.py with the slider values applied; return its namespace."""
    with open(SOURCE, encoding='utf-8') as fh:
        tree = ast.parse(fh.read(), SOURCE)
    over = _overrides(params)
    body, done = [], set()
    for node in tree.body:
        body.append(node)
        for name in _assigned_names(node):
            if name in over:
                new = ast.parse(f'{name} = {over[name]!r}').body[0]
                body.append(ast.copy_location(new, node))
                done.add(name)
    missing = set(over) - done
    if missing:
        raise RuntimeError(f'case_cq.py no longer defines: {sorted(missing)}')
    tree.body = body
    ns = {'__name__': 'case_cq', '__file__': SOURCE}
    exec(compile(ast.fix_missing_locations(tree), SOURCE, 'exec'), ns)
    return ns


_CACHE = OrderedDict()       # params -> (namespace, parts); the caller serialises builds with a lock


def _solids(params):
    p = clean_params(params)
    key = tuple(sorted(p.items()))
    if key in _CACHE:
        _CACHE.move_to_end(key)
        return _CACHE[key]
    ns = _load_script(p)
    parts = ns['build']()
    _CACHE[key] = (ns, parts)
    while len(_CACHE) > 3:
        _CACHE.popitem(last=False)
    return ns, parts


def _compound(*shapes):
    return shapes[0] if len(shapes) == 1 else cq.Compound.makeCompound(list(shapes))


def _assembled(parts):
    back = [parts['back'].val()]
    if parts['flap'] is not None:
        back.append(parts['flap'].val())
    return dict(shell=_compound(*back), frame=parts['frame'].val(), sleeve=parts['sleeve'].val())


def _mesh(shape, tol, ang):
    """Triangles face by face, so edges stay crisp on screen."""
    verts, faces, base = [], [], 0
    shape.mesh(tol, ang)
    for face in shape.Faces():
        v, t = face.tessellate(tol, ang)
        if not t:
            continue
        verts.extend((q.x, q.y, q.z) for q in v)
        faces.extend((a + base, b + base, c + base) for a, b, c in t)
        base += len(v)
    return np.array(verts, np.float32), np.array(faces, np.uint32)


def build(params, res, which=('shell', 'frame', 'sleeve')):
    """Return {name: (verts, faces)} in assembled coordinates (for the preview). res = preview quality, mm."""
    _, parts = _solids(params)
    shapes = _assembled(parts)
    return {n: _mesh(shapes[n], res * 0.1, 0.25) for n in which}


def vertex_normals(v, f):
    tri = v[f]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n = np.zeros_like(v)
    for i in range(3):
        np.add.at(n, f[:, i], fn)
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    return (n / np.maximum(ln, 1e-12)).astype(np.float32)


def print_solids(params):
    """The exportable solids, each in its print orientation: {file label: CadQuery shape}."""
    ns, parts = _solids(params)
    shapes = _assembled(parts)
    out = {'1_back_shell_PETG': shapes['shell'],
           '2_front_frame_PETG': parts['frame_print'].val(),
           '3_outer_sleeve_TPU': parts['sleeve_print'].val()}
    if ns['KICKSTAND']:
        shell, flap = ns['build_coupon']()
        out['4_hinge_test_coupon_PETG'] = _compound(shell.val(), flap.val())
    return out


def export_step(params, folder, base):
    """Write one STEP file per part; return [{name, mb, solids, valid}]."""
    files = []
    for label, shape in print_solids(params).items():
        name = f'{base}_{label}.step'
        path = os.path.join(folder, name)
        cq.exporters.export(shape, path, exportType='STEP')
        if not os.path.isfile(path):
            raise OSError(f'Could not write {path}')
        files.append(dict(name=name, mb=round(os.path.getsize(path) / 1e6, 2),
                          solids=len(shape.Solids()), valid=bool(shape.isValid())))
    return files
