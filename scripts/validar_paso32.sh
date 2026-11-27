#!/usr/bin/env bash
# No instala ni requiere sudo; pruebas específicas y regresión del flujo conectado.
set -eu
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -p 'test_master_separate_executor.py' -v
python3 -m unittest discover -s tests -p 'test_master_service_broker.py' -v
python3 -m unittest discover -s tests -p 'test_master_service_install.py' -v
python3 -m unittest discover -s tests -p 'test_master_active_flow.py' -v
