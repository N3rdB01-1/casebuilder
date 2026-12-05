#!/usr/bin/env python3
"""
Case Studio - local app for designing and exporting a 3-part rugged phone case.

  python3 app.py                       start the app and open it in your browser
  python3 app.py --port 5057           choose a port
  python3 app.py --export preset.json  no GUI: export STEP files for a saved preset
                [--out ~/case_studio_exports]
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import threading
import time
import webbrowser

import numpy as np
from flask import Flask, jsonify, request

import engine_door as E
from ui import INDEX_HTML

HOME = os.path.expanduser('~')
PRESET_DIR = os.path.join(HOME, '.case_studio', 'presets')
DEFAULT_EXPORT = os.path.join(HOME, 'case_studio_exports')
os.makedirs(PRESET_DIR, exist_ok=True)

app = Flask(__name__)
LOCK = threading.Lock()          # one heavy build at a time


def safe_name(s, default='case'):
    s = re.sub(r'[^A-Za-z0-9_.-]+', '_', (s or '').strip()).strip('._')
    return s or default


def b64(a):
    return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode('ascii')


@app.route('/')
def index():
    return INDEX_HTML


@app.route('/api/spec')
def spec():
    return jsonify(spec=E.SPEC, defaults=E.DEFAULTS, default_folder=DEFAULT_EXPORT)


@app.route('/api/preview', methods=['POST'])
def preview():
    j = request.get_json(force=True)
    res = min(max(float(j.get('res', 0.6)), 0.4), 0.8)   # coarser than 0.8 mm can leave holes in the thin frame
    try:
        with LOCK:
            t0 = time.time()
            parts = E.build(j.get('params', {}), res)
            out, lo, hi = {}, np.full(3, 1e9), np.full(3, -1e9)
            for name, (v, f) in parts.items():
                n = E.vertex_normals(v, f)
                out[name] = dict(pos=b64(v), nrm=b64(n), idx=b64(f), tris=int(len(f)))
                lo, hi = np.minimum(lo, v.min(axis=0)), np.maximum(hi, v.max(axis=0))
        if not out:
            return jsonify(error='Nothing to show - check the numbers (is a size zero or negative?).')
        return jsonify(parts=out, bbox=[float(x) for x in list(lo) + list(hi)], ms=int((time.time() - t0) * 1000))
    except Exception as ex:                      # keep the UI alive on bad parameter combos
        return jsonify(error=f'{type(ex).__name__}: {ex}')


def do_export(params, folder, name):
    params = E.clean_params(params)
    stamp = time.strftime('%Y%m%d_%H%M%S')
    outdir = os.path.join(os.path.expanduser(folder or DEFAULT_EXPORT), f'{safe_name(name)}_{stamp}')
    t0 = time.time()
    with LOCK:
        E.print_solids(params)          # fail on bad numbers before creating the folder
        os.makedirs(outdir, exist_ok=True)
        files = E.export_step(params, outdir, safe_name(name))
    with open(os.path.join(outdir, 'params.json'), 'w') as fh:
        json.dump(params, fh, indent=2)
    return dict(folder=outdir, files=files, seconds=round(time.time() - t0, 1))


@app.route('/api/export', methods=['POST'])
def export():
    j = request.get_json(force=True)
    try:
        return jsonify(do_export(j.get('params', {}), j.get('folder'), j.get('name')))
    except Exception as ex:
        return jsonify(error=f'{type(ex).__name__}: {ex}')


def system_env():
    """Environment for launching system programs from a packaged build (without the bundled libraries)."""
    env = dict(os.environ)
    if getattr(sys, 'frozen', False):
        original = env.pop('LD_LIBRARY_PATH_ORIG', None)
        env.pop('LD_LIBRARY_PATH', None)
        if original:
            env['LD_LIBRARY_PATH'] = original
        for key in ('QT_PLUGIN_PATH', 'QML2_IMPORT_PATH'):
            env.pop(key, None)
    return env


@app.route('/api/open_folder', methods=['POST'])
def open_folder():
    folder = request.get_json(force=True).get('folder', '')
    if os.path.isdir(folder):
        try:
            if sys.platform.startswith('win'):
                os.startfile(folder)
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', folder])
            else:
                subprocess.Popen(['xdg-open', folder], env=system_env())
        except Exception:
            pass
    return jsonify(ok=True)


@app.route('/api/presets', methods=['GET', 'POST'])
def presets():
    if request.method == 'GET':
        names = sorted(os.path.splitext(f)[0] for f in os.listdir(PRESET_DIR) if f.endswith('.json'))
        return jsonify(names=names)
    j = request.get_json(force=True)
    name = safe_name(j.get('name'), '')
    if not name:
        return jsonify(error='Give the preset a name.')
    with open(os.path.join(PRESET_DIR, name + '.json'), 'w') as fh:
        json.dump(E.clean_params(j.get('params', {})), fh, indent=2)
    return jsonify(name=name)


@app.route('/api/presets/<name>')
def preset(name):
    path = os.path.join(PRESET_DIR, safe_name(name) + '.json')
    if not os.path.isfile(path):
        return jsonify(error='No such preset.')
    with open(path) as fh:
        return jsonify(params=json.load(fh))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--port', type=int, default=5057)
    ap.add_argument('--no-browser', action='store_true')
    ap.add_argument('--export', metavar='PRESET.json', help='export STEP files for a preset and exit')
    ap.add_argument('--res', type=float, help='ignored: STEP files are exact (kept so old commands still run)')
    ap.add_argument('--out', default=DEFAULT_EXPORT)
    a = ap.parse_args()
    if a.export:
        with open(a.export) as fh:
            params = json.load(fh)
        r = do_export(params, a.out, os.path.splitext(os.path.basename(a.export))[0])
        print(json.dumps(r, indent=2))
        return
    url = f'http://127.0.0.1:{a.port}'
    print(f'Case Studio running at {url}  (Ctrl+C to quit)')
    if not a.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    app.run(host='127.0.0.1', port=a.port, threaded=True, debug=False)


if __name__ == '__main__':
    main()
