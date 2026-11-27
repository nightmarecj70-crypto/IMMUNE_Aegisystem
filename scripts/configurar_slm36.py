"""Perfil CPU pequeño del modelo ya usado, sin descargas ni sustituciones."""
import hashlib,json
from pathlib import Path
root=Path.home()/'proyectos';model=root/'immune-models/qwen-coder-1.5b-q4.gguf';engine=root/'immune-tools/llama.cpp/build/bin/llama-completion'
if not model.is_file() or not engine.is_file():raise SystemExit('Modelo/motor no encontrados en las rutas anteriores; comparte este error.')
h=hashlib.sha256()
with model.open('rb') as f:
 for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
sha=h.hexdigest()
if sha!='cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046':raise SystemExit('Modelo distinto del previamente probado: no se genera config automáticamente.')
config={'llama_cli':str(engine),'model':str(model),'model_sha256':sha,'threads':1,'memory_mb':2048,'timeout':180,'context_tokens':2048,'max_tokens':256,'max_input_bytes':1024,'batch_tokens':128,'microbatch_tokens':32,'gpu_layers':0}
path=Path('config36.local.json')
with path.open('x') as f:json.dump(config,f,indent=2)
path.chmod(0o600);print('Configuración:',path.resolve())
