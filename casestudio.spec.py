# PyInstaller recipe shared by build_linux.sh, build_windows.bat and the GitHub workflow.
# Run with:  python casestudio.spec.py
import os
import PyInstaller.__main__

sep = os.pathsep
args = ['--noconfirm', '--clean', '--windowed', '--name', 'CaseStudio', '--icon', 'icon.ico',
        '--add-data', f'case_cq.py{sep}.', '--add-data', f'icon.png{sep}.',
        '--collect-data', 'cadquery', '--collect-binaries', 'casadi', '--collect-binaries', 'nlopt',
        '--hidden-import', 'cadquery', '--collect-submodules', 'flask']
for name in ('matplotlib', 'scipy', 'skimage', 'numba', 'llvmlite', 'trame', 'tkinter', 'IPython', 'engine',
             'cadquery.vis', 'PIL'):
    args += ['--exclude-module', name]
PyInstaller.__main__.run(args + ['desktop.py'])

import make_notices  # noqa: E402  (writes LICENSE.txt and THIRD_PARTY_LICENSES.txt into dist/CaseStudio)
make_notices.main()
