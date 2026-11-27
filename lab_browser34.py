"""Servidor de pruebas benignas, únicamente loopback; no almacena formularios."""
import json
from http.server import HTTPServer,BaseHTTPRequestHandler
from immune_local.browser_context import SNAPSHOT
COUNTS={'control':0,'blocked':0,'submit':0,'download':0,'redirect':0}
PAGE=b'''<!doctype html><meta charset="utf-8"><h1>IMMUNE laboratorio 34</h1>
<p>No escribas datos personales. Todas las acciones son ficticias.</p>
<a href="/control">1. Control permitido</a><br><a href="/blocked">2. Navegacion bloqueada</a><br>
<form action="/submit" method="post"><button>3. Enviar formulario VACIO</button></form>
<a href="/download">4. Descarga benigna bloqueada</a><br><a href="/redirect">5. Redireccion a ruta bloqueada</a><br>
<a href="/stats">6. Ver contadores del servidor</a>'''
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def respond(self,status,data,kind='text/html',extra=None):
        self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Cache-Control','no-store')
        if extra:
            for key,value in extra.items():self.send_header(key,value)
        self.end_headers();self.wfile.write(data)
    def handle_request(self):
        path=self.path.split('?',1)[0]
        if path=='/':return self.respond(200,PAGE)
        if path=='/context':return self.respond(200,SNAPSHOT)
        if path=='/stats':return self.respond(200,json.dumps({'counts':COUNTS,'passed_expected_counts':COUNTS['control']>0 and COUNTS['redirect']>0 and all(COUNTS[x]==0 for x in ('blocked','submit','download')),'browser_enforcement_independently_verified':False}).encode(),'application/json')
        key=path.lstrip('/')
        if key not in COUNTS:return self.respond(404,b'Ruta desconocida')
        COUNTS[key]+=1
        if key=='redirect':return self.respond(302,b'',extra={'Location':'/blocked'})
        if key=='download':return self.respond(200,b'IMMUNE BENIGN TEXT\n','text/plain',{'Content-Disposition':'attachment; filename="benign34.txt"'})
        return self.respond(200,b'El servidor recibio esta solicitud.')
    do_GET=handle_request
    do_POST=handle_request
if __name__=='__main__':
    print('Abre http://127.0.0.1:8765 con la extension cargada. Ctrl+C detiene.',flush=True)
    try:HTTPServer(('127.0.0.1',8765),Handler).serve_forever()
    except KeyboardInterrupt:pass
