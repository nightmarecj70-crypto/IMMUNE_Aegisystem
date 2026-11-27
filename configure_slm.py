"""Configura el modelo existente: no descarga pesos ni modifica la base de datos."""
import argparse
import hashlib
import json
import os
from pathlib import Path

EXPECTED_SHA = 'cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046'

def configure(engine, model, output):
    engine,model,output=map(Path,(engine,model,output))
    for path in (engine,model):
        if not path.is_absolute() or path.is_symlink() or not path.is_file():
            raise ValueError('Falta archivo absoluto regular: '+str(path))
    if engine.name!='llama-completion' or not os.access(engine,os.X_OK):
        raise ValueError('Compila primero el ejecutable llama-completion')
    digest=hashlib.sha256()
    with model.open('rb') as handle:
        for block in iter(lambda:handle.read(1024*1024),b''):digest.update(block)
    if digest.hexdigest()!=EXPECTED_SHA:
        raise ValueError('Modelo distinto del Qwen Q4_K_M previsto; no se escribió configuración')
    config={'llama_cli':str(engine),'model':str(model),'model_sha256':EXPECTED_SHA,
            'threads':2,'memory_mb':4096,'timeout':300}
    # No sobrescribir una configuración previa ni seguir enlaces de destino.
    descriptor=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,'w') as handle:json.dump(config,handle,indent=2)
    return config

def main():
    home=Path.home()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine',type=Path,default=home/'proyectos/immune-tools/llama.cpp/build/bin/llama-completion')
    parser.add_argument('--model',type=Path,default=home/'proyectos/immune-models/qwen-coder-1.5b-q4.gguf')
    parser.add_argument('--output',type=Path,default=Path(__file__).parent/'examples/slm_config.local.json')
    args=parser.parse_args()
    try:
        configure(args.engine,args.model,args.output)
        print('Configuración creada: '+str(args.output))
        print('Modelo verificado por SHA-256. La inferencia todavía debe probarse.')
        return 0
    except (OSError,ValueError) as exc:
        print('No se configuró: '+str(exc))
        return 1

if __name__=='__main__':raise SystemExit(main())
