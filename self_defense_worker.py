#!/usr/bin/env python3
"""Auxiliar ficticio acotado: IPC local y lock; no analiza documentos ni red."""
import json
from pathlib import Path
import sys
# -I excluye rutas ambientales; solo añadimos la raíz conocida de este paquete.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from immune_local.self_defense_audit import worker

if __name__=='__main__':
    try:
        if len(sys.argv)!=3:raise ValueError('Dos argumentos requeridos')
        worker(Path(sys.argv[1]),sys.argv[2])
    except BlockingIOError:
        print(json.dumps({'state':'lock_refused'}),flush=True);raise SystemExit(1)
    except (OSError,ValueError) as exc:
        print(json.dumps({'state':'failed','reason':str(exc)}),flush=True);raise SystemExit(1)
