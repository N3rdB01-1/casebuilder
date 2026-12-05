#!/usr/bin/env bash
# Build dist/CaseStudio/ and a .tar.gz of it. Run ON Linux; needs Python 3.12, python3-venv and internet.
# The result runs on that distro's glibc or newer, so build on the oldest system you want to support.
set -e
cd "$(dirname "$0")"
PY="${PYTHON:-python3.12}"
"$PY" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' || { echo "Python 3.12 is required (set PYTHON=/path/to/python3.12)"; exit 1; }
rm -rf buildenv build dist
"$PY" -m venv buildenv
./buildenv/bin/python -m pip install --upgrade pip
./buildenv/bin/python -m pip install -r requirements.txt -r requirements-build.txt
./buildenv/bin/python casestudio.spec.py

echo "Self-test..."
QT_QPA_PLATFORM=offscreen ./dist/CaseStudio/CaseStudio --selftest selftest.txt
cat selftest.txt

tar -czf dist/CaseStudio-linux-x86_64.tar.gz -C dist CaseStudio
echo "Built: dist/CaseStudio/CaseStudio  (and dist/CaseStudio-linux-x86_64.tar.gz to copy elsewhere)"
