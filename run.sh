#!/usr/bin/env bash
# Start Case Studio. First run creates a private Python environment (needs internet once).
set -e
cd "$(dirname "$0")"
if [ ! -d venv ]; then
  echo "First run: setting up (a few minutes, needs internet)..."
  python3 -m venv venv || { echo "Install venv support first:  sudo apt install python3-venv python3-pip"; exit 1; }
  ./venv/bin/pip install --upgrade pip
  ./venv/bin/pip install -r requirements.txt
fi
exec ./venv/bin/python app.py "$@"
