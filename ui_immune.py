"""CLI ligera y panel web local de solo lectura para IMMUNE."""
import argparse
import json
from pathlib import Path
from immune_local.local_panel import create_server, snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('status', 'serve'))
    parser.add_argument('--reports', default='reports', help='Carpeta de informes existentes.')
    parser.add_argument('--port', type=int, default=8766)
    args = parser.parse_args()
    try:
        if args.action == 'status':
            print(json.dumps(snapshot(args.reports), ensure_ascii=False, indent=2)); return 0
        if not 0 <= args.port <= 65535: raise ValueError('Puerto fuera del rango.')
        server, token = create_server(args.reports, args.port)
        print('Panel: http://127.0.0.1:' + str(server.server_port), flush=True)
        print('Clave de esta sesión: ' + token, flush=True)
        print('Deja esta terminal abierta. Ctrl+C detiene el panel.', flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: print('\nPanel detenido.')
        finally: server.server_close()
        return 0
    except (OSError, ValueError) as error:
        print('No se pudo iniciar/consultar: ' + str(error)); return 1

if __name__ == '__main__': raise SystemExit(main())
