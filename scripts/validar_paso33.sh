#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -p test_master_fanotify.py -v
python3 -I lab_fanotify.py --operator "$(id -un)"
