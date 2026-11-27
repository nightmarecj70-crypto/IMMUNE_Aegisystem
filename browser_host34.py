#!/usr/bin/python3 -I
"""Host stdio local: política fija, sin contenido de páginas ni confianza."""
import json,struct,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
HEADER=struct.Struct('@I')
ALLOW={'/','/control','/stats','/redirect','/favicon.ico'}

def decide(message):
    # No admitir URL, código, cuerpo de formulario ni comandos arbitrarios.
    if not isinstance(message,dict) or set(message)!={'path','method'}:return {'decision':'deny'}
    path=message['path'];method=message['method']
    if path=='/context' and method=='GET':
        from immune_local.browser_context import ContextMemory,default_state
        memory=ContextMemory(default_state())
        try:report=memory.review()
        finally:memory.close()
        return {'decision':'allow' if report['repeat_prompt_suppressed'] else 'deny','context':report}
    return {'decision':'allow' if type(path) is str and path in ALLOW and method=='GET' else 'deny','trust_auto_added':False}

def serve(source,target):
    raw=source.read(4)
    if len(raw)!=4:raise ValueError('Cabecera truncada.')
    size=HEADER.unpack(raw)[0]
    if not 0<size<=1024:raise ValueError('Mensaje fuera de límite.')
    body=source.read(size)
    if len(body)!=size:raise ValueError('Cuerpo truncado.')
    result=decide(json.loads(body));reply=json.dumps(result).encode()
    target.write(HEADER.pack(len(reply))+reply);target.flush()

if __name__=='__main__':
    try:serve(sys.stdin.buffer,sys.stdout.buffer)
    except Exception:sys.exit(1)
