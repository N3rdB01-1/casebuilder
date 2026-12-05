#!/usr/bin/env python3
"""
Case Studio desktop launcher: opens the app in its own window (Qt + Chromium), no browser tab needed.

  CaseStudio                       open the window
  CaseStudio --browser             skip the window, serve on localhost and open your default browser instead
  CaseStudio --export preset.json [--out DIR]    no window: export STEP files for a preset
  CaseStudio --selftest result.txt run a quick build check and write the result to a file (exit code 0 = OK)
"""
import os
import subprocess
import sys
import threading
import time
import webbrowser


def _fix_streams():
    # A windowed (no-console) Windows exe has no stdout/stderr; make print() harmless.
    for name in ('stdout', 'stderr'):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, 'w'))


_fix_streams()


def start_server():
    """Run the Flask app on a free localhost port in a background thread."""
    import app as A
    from werkzeug.serving import make_server
    srv = make_server('127.0.0.1', 0, A.app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_port


def selftest(outfile):
    import tempfile
    import engine_door as E
    import app as A
    lines, ok = [], True
    try:
        for name, (v, f) in E.build({}, 0.6).items():
            good = len(f) > 500
            ok = ok and good
            lines.append(f'preview {name}: {len(f)} triangles, {"OK" if good else "FAIL"}')
        with tempfile.TemporaryDirectory() as tmp:
            for item in E.export_step({}, tmp, 'selftest'):
                ok = ok and item['valid']
                lines.append(f'{item["name"]}: {item["mb"]} MB, {item["solids"]} solid(s), {"OK" if item["valid"] else "FAIL"}')
    except Exception as ex:
        ok = False
        lines.append(f'{type(ex).__name__}: {ex}')
    r = A.app.test_client().get('/api/spec')
    lines.append(f'/api/spec: HTTP {r.status_code}')
    ok = ok and r.status_code == 200
    lines.append('SELFTEST ' + ('PASSED' if ok else 'FAILED'))
    with open(outfile, 'w') as fh:
        fh.write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    return 0 if ok else 1


def open_in_browser(url):
    if sys.platform.startswith('linux') and getattr(sys, 'frozen', False):
        import app as A
        subprocess.Popen(['xdg-open', url], env=A.system_env())   # don't hand our bundled libraries to the browser
    else:
        webbrowser.open(url)


ICON_PNG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'icon.png')


def install_desktop_entry():
    """Packaged Linux build: write ~/.local/share/applications/casestudio.desktop (rewritten if the folder moves).
    It puts Case Studio in the applications menu and gives the window its icon on Wayland."""
    if not (sys.platform.startswith('linux') and getattr(sys, 'frozen', False)):
        return
    try:
        folder = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'applications')
        path = os.path.join(folder, 'casestudio.desktop')
        exe = sys.executable.replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$')
        text = ('[Desktop Entry]\nType=Application\nName=Case Studio\nComment=Design and export a 3-part phone case\n'
                f'Exec="{exe}"\nIcon={ICON_PNG}\nTerminal=false\nCategories=Graphics;3DGraphics;\n'
                'StartupWMClass=CaseStudio\n')
        if os.path.isfile(path):
            with open(path, encoding='utf-8') as fh:
                if fh.read() == text:
                    return
        os.makedirs(folder, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(text)
    except OSError:
        pass


def run_window(url):
    from PySide6.QtCore import Qt, QTimer, QUrl
    from PySide6.QtGui import QIcon, QPixmap
    from PySide6.QtWidgets import QApplication, QMessageBox
    from PySide6.QtWebEngineCore import QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView

    if sys.platform.startswith('win'):
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('CaseStudio')
    qapp = QApplication(sys.argv)
    qapp.setApplicationName('Case Studio')
    qapp.setDesktopFileName('casestudio')
    # X11 drops icons over 256 px and icon.png is 512 px: hand Qt the usual smaller sizes too.
    src, icon = QPixmap(ICON_PNG), QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256, 512):
        icon.addPixmap(src.scaled(s, s, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
    qapp.setWindowIcon(icon)
    install_desktop_entry()
    view = QWebEngineView()
    view.setWindowTitle('Case Studio')
    view.resize(1500, 900)
    view.settings().setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
    view.load(QUrl(url))
    view.show()

    def fallback():
        open_in_browser(url)
        QMessageBox.information(view, 'Case Studio',
            'This window cannot run WebGL2 on this computer (no usable graphics driver), so the interface '
            'was opened in your web browser instead.\n\nKeep this window open while you use it; close it to quit.')

    def check():
        view.page().runJavaScript("!!document.createElement('canvas').getContext('webgl2')",
                                  lambda ok: None if ok else fallback())

    view.loadFinished.connect(lambda ok: QTimer.singleShot(2000, check))
    return qapp.exec()


def main():
    argv = sys.argv[1:]
    if '--selftest' in argv:
        i = argv.index('--selftest')
        out = argv[i + 1] if i + 1 < len(argv) else 'selftest.txt'
        sys.exit(selftest(out))
    if '--export' in argv or '-h' in argv or '--help' in argv:
        import app as A
        A.main()
        return
    srv, port = start_server()
    url = f'http://127.0.0.1:{port}/'
    if '--browser' not in argv:
        try:
            rc = run_window(url)
            srv.shutdown()
            sys.exit(rc)
        except ImportError as e:
            print(f'Built-in window not available ({e}); using your web browser instead.')
    open_in_browser(url)
    print(f'Case Studio running at {url}  (Ctrl+C to quit)')
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        srv.shutdown()


if __name__ == '__main__':
    main()
