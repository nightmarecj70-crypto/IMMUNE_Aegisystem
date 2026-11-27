#!/usr/bin/env bash
# Pruebas nuevas y regresión pertinente del conector modificado; sin modelo real.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_slm_profiles.py' -v
python3 -m unittest discover -s tests -p 'test_slm*.py' -v
PYTHONPATH=tests python3 -m unittest test_core.CoreTests.test_slm_output_is_only_candidate -v
