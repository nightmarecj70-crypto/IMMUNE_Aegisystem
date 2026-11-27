#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -p test_master_browserload36b.py -v
python3 lab_browserload36b.py
