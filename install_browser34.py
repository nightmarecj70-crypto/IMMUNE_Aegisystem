"""Registro por usuario, exclusivo; no modifica servicios ni configuración global."""
import json,os
from pathlib import Path
if os.getuid()==0:raise SystemExit('Ejecuta sin sudo desde tu usuario.')
root=Path(__file__).resolve().parent
host=root/'browser_host34.py';host.chmod(0o700)
folder=Path.home()/'.mozilla/native-messaging-hosts';folder.mkdir(parents=True,exist_ok=True)
manifest={'name':'immune_lab34','description':'IMMUNE laboratorio local','path':str(host),'type':'stdio','allowed_extensions':['immune-lab34@example.invalid']}
path=folder/'immune_lab34.json'
# Evitar sustituir una configuración existente o un enlace.
with path.open('x') as out:json.dump(manifest,out,indent=2)
path.chmod(0o600);print('Registrado:',path)
