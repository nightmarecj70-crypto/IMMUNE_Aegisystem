#!/usr/bin/env bash
# Pruebas nuevas: HTML ficticio, consentimiento y backend doblado.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_social_review.py' -v
