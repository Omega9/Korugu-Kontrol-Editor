#!/usr/bin/env bash
# Launch Korugu Kontrol Editor (GUI) from the project folder.
# Usage: ./run-linux.sh [extra korugu_gui options, e.g. --lang ru]
set -e
cd "$(dirname "$(readlink -f "$0")")"

PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
    echo "Python 3 not found. Install Python 3.10+ first." >&2
    exit 1
fi
if ! "$PY" -c "import PySide6" >/dev/null 2>&1; then
    echo "PySide6 is not installed. Run:" >&2
    echo "  $PY -m pip install PySide6-Essentials mido python-rtmidi" >&2
    exit 1
fi
if ! "$PY" -c "import mido" >/dev/null 2>&1; then
    echo "mido is not installed. Run:" >&2
    echo "  $PY -m pip install mido python-rtmidi" >&2
    exit 1
fi
exec "$PY" -m korugu_gui --connect "$@"
