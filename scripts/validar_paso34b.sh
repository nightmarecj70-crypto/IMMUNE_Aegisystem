#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -p test_master_context34b.py -v
python3 -m unittest discover -s tests -p test_master_browser34.py -v
