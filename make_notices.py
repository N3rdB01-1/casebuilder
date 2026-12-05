"""
Write the licence files into dist/CaseStudio after a PyInstaller build:
  LICENSE.txt                 Case Studio's own licence (GPL-3.0-or-later)
  THIRD_PARTY_LICENSES.txt    every bundled Python package's licence texts, Python's licence,
                              the native-library table and the LGPL / Open CASCADE texts

The packages are taken from PyInstaller's own build record (build/CaseStudio/*.toc), so the list matches
what was actually bundled on this machine. casestudio.spec.py runs this; run it with the build environment's
Python (it reads the installed package metadata).
"""
import ast
import os
import re
import sys
import sysconfig
from importlib.metadata import distributions

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, 'build', 'CaseStudio')
DIST = os.path.join(HERE, 'dist', 'CaseStudio')
LICENCE_NAME = re.compile(r'(licen[cs]e|copying|notice|authors)', re.I)
RULE = '=' * 100


def _norm(path):
    return os.path.normcase(os.path.realpath(path))


def bundled_files():
    """Every source file path PyInstaller recorded in its table-of-contents files."""
    found = set()

    def walk(x):
        if isinstance(x, str):
            if os.path.isfile(x):
                found.add(_norm(x))
        elif isinstance(x, (list, tuple)):
            for y in x:
                walk(y)

    for name in os.listdir(BUILD):
        if name.endswith('.toc'):
            with open(os.path.join(BUILD, name), encoding='utf-8') as fh:
                walk(ast.literal_eval(fh.read()))
    return found


def _read(path):
    with open(path, encoding='utf-8', errors='replace') as fh:
        return fh.read().strip()


def package_sections(files):
    out = []
    for d in sorted(distributions(), key=lambda d: d.metadata['Name'].lower()):
        paths = [d.locate_file(f) for f in (d.files or [])]
        if not any(_norm(p) in files for p in paths):
            continue
        md = d.metadata
        lic = md.get('License-Expression') or (md.get('License') or '').split('\n')[0][:100]
        urls = [u.split(',', 1)[-1].strip() for u in (md.get_all('Project-URL') or [])]
        url = md.get('Home-page') or (urls[0] if urls else '')
        texts = [p for p in paths if LICENCE_NAME.search(os.path.basename(str(p)))
                 and not str(p).endswith(('.py', '.pyc')) and os.path.isfile(p)]
        part = [RULE, f"{md['Name']} {d.version}", f'Licence: {lic or "see text below"}']
        if url:
            part.append(f'Source: {url}')
        for t in texts:
            part += ['', f'--- {os.path.basename(str(t))} ---', _read(t)]
        if not texts:
            part += ['', '(No licence file is shipped with this package; see the licence named above.'
                         ' Full LGPL texts are at the end of this file.)']
        out.append('\n'.join(part))
    return out


def python_licence():
    for p in (os.path.join(sys.base_prefix, 'LICENSE.txt'),
              os.path.join(sysconfig.get_paths()['stdlib'], 'LICENSE.txt')):
        if os.path.isfile(p):
            return '\n'.join([RULE, f'Python {sys.version.split()[0]}', 'Licence: PSF-2.0', '', _read(p)])
    return '\n'.join([RULE, f'Python {sys.version.split()[0]}', 'Licence: PSF-2.0',
                      'See https://docs.python.org/3/license.html'])


def main():
    if not os.path.isdir(DIST):
        sys.exit(f'{DIST} not found: build first')
    lic_dir = os.path.join(HERE, 'licenses')
    head = ('Case Studio - third-party licences\n\n'
            'Case Studio is free software under the GNU General Public License version 3 or (at your option)\n'
            'any later version; see LICENSE.txt. Source: https://github.com/N3rdB01-1/casebuilder\n\n'
            'It bundles the components below, each under its own licence.\n')
    parts = [head, _read(os.path.join(lic_dir, 'NATIVE_LIBRARIES.txt')), python_licence()]
    parts += package_sections(bundled_files())
    for name, title in (('OCCT_LGPL_EXCEPTION.txt', 'Open CASCADE exception to the LGPL 2.1'),
                        ('LGPL-2.1.txt', 'GNU Lesser General Public License 2.1'),
                        ('LGPL-3.0.txt', 'GNU Lesser General Public License 3.0')):
        parts.append('\n'.join([RULE, title, '', _read(os.path.join(lic_dir, name))]))
    with open(os.path.join(DIST, 'THIRD_PARTY_LICENSES.txt'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n\n'.join(parts) + '\n')
    with open(os.path.join(HERE, 'LICENSE'), encoding='utf-8') as src, \
            open(os.path.join(DIST, 'LICENSE.txt'), 'w', encoding='utf-8', newline='\n') as dst:
        dst.write(src.read())
    print(f'Wrote {DIST}/THIRD_PARTY_LICENSES.txt ({len(parts) - 6} Python packages) and LICENSE.txt')


if __name__ == '__main__':
    main()
