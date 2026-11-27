"""Entrada instalada: ruta fija root-owned para modo aislado de Python."""
import sys
# -I no añade el directorio del script; solo admitir la ruta instalada fija.
sys.path.insert(0,'/opt/immune-lab32-r1')
from immune_local.service_broker import serve
import json
from pathlib import Path
config=json.loads(Path('/etc/immune-lab32/operator.json').read_text())
if set(config)!={'operator_uid'}:raise ValueError('Configuración incompatible.')
serve('/var/lib/immune-lab32','/run/immune-lab32',config['operator_uid'])
