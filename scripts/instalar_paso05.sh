#!/usr/bin/env bash
# No invoca sudo: preparar el núcleo como el usuario que utilizará IMMUNE.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 setup_immune.py "$@"
