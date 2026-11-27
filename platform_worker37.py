"""Auxiliar fijo: no importa ni ejecuta muestras del usuario."""
import json
from pathlib import Path
import resource
import socket
import sys
import tempfile
# El auxiliar aislado importa solo el proyecto situado junto a este archivo.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from immune_local.code_structure_current import analyze_structure
from immune_local.storage import Store

def fixed_checks(folder):
    results = {}
    # Analizar cadenas AST no ejecuta eval ni las otras instrucciones de esos textos.
    control = analyze_structure('value = 1 + 2\n')
    review = analyze_structure('value = eval(user_input)\n')
    results['ast'] = {'status': 'passed' if not control['operations'] and review['operations'] else 'failed',
                      'scope': 'two_fixed_strings_no_execution'}
    store = Store(folder / 'private-state')
    try:
        store.event('platform37_fixed', {'counter': 1})
        exact = store.db.execute('SELECT kind,data FROM events').fetchall()
        check = store.db.execute('PRAGMA quick_check').fetchone()[0]
        valid = len(exact) == 1 and exact[0]['kind'] == 'platform37_fixed' and json.loads(exact[0]['data']) == {'counter': 1} and check == 'ok'
    finally:
        store.close()
    reopened = Store(folder / 'private-state')
    try:
        valid = valid and reopened.db.execute('SELECT count(*) FROM events').fetchone()[0] == 1
    finally:
        reopened.close()
    results['private_sqlite'] = {'status': 'passed' if valid else 'failed',
                                 'scope': 'new_private_store_write_reopen_only'}
    # Socketpair local sin dirección IP: no prueba autenticación ni protocolo del broker.
    left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        left.settimeout(1); right.settimeout(1)
        left.sendall(b'IMMUNE37'); value = right.recv(32)
        results['local_socketpair'] = {'status': 'passed' if value == b'IMMUNE37' else 'failed',
                                      'scope': 'same_process_socketpair_only'}
    finally:
        left.close(); right.close()
    return results

def main():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))
    with tempfile.TemporaryDirectory(prefix='immune37-fixed-') as temp:
        checks = fixed_checks(Path(temp))
    print(json.dumps(checks))
    return 0 if all(x['status'] == 'passed' for x in checks.values()) else 1
if __name__ == '__main__':
    raise SystemExit(main())
