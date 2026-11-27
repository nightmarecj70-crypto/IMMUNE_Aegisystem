"""Actualizar únicamente el registro nativo de IMMUNE; guardar copia anterior."""
import json,os
from pathlib import Path
if os.getuid()==0:raise SystemExit('Sin sudo.')
root=Path(__file__).resolve().parent;host=root/'browser_host34.py'
folder=Path.home()/'.mozilla/native-messaging-hosts';target=folder/'immune_lab34.json'
if target.is_symlink():raise SystemExit('Registro enlazado: rechazado.')
old=json.loads(target.read_text())
if old.get('name')!='immune_lab34' or old.get('allowed_extensions')!=['immune-lab34@example.invalid']:raise SystemExit('Registro inesperado: no se cambia.')
backup=folder/'immune_lab34.before34b.json'
with backup.open('x') as f:json.dump(old,f,indent=2)
backup.chmod(0o600)
new={**old,'path':str(host)};temp=folder/'immune_lab34.new34b.json'
with temp.open('x') as f:json.dump(new,f,indent=2)
temp.chmod(0o600);host.chmod(0o700);temp.replace(target)
print('Actualizado:',target,'; copia anterior:',backup)
