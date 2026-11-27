#!/usr/bin/env python3
"""Pruebas benignas optativas y ejecución de copia autorizada por huella."""
import argparse
import html
import json
from pathlib import Path
import tempfile
from immune_local.authorized_sandbox import execute_authorized, read_snapshot

FIXTURES = {
    'control': 'import json\nfrom pathlib import Path\np=Path("/work/control.txt")\np.write_text("ficticio")\nprint(json.dumps({"scratch_write":p.read_text()=="ficticio"}))\n',
    'write_denied': 'import json\ntry:\n open("/protected/decoy.txt","w").write("ficticio")\n print(json.dumps({"denied":False}))\nexcept OSError as e:\n print(json.dumps({"denied":e.errno in (1,13,30),"errno":e.errno}))\n',
    'network_denied': 'import json,socket\ns=socket.socket()\ns.settimeout(0.5)\ne=s.connect_ex(("192.0.2.1",80))\ns.close()\nprint(json.dumps({"denied":e in (1,13,101),"errno":e}))\n',
    'process_denied': 'import json,os\ntry:\n os.fork()\n raise SystemExit(2)\nexcept PermissionError as e:\n print(json.dumps({"denied":e.errno==1,"errno":e.errno}))\n'
}


def run_demo(folder, authorized):
    if authorized is not True: raise ValueError('Indica --execute-benign para estas cuatro pruebas ficticias.')
    results = []
    for case, text in FIXTURES.items():
        print('Caso benigno:', case, flush=True)
        path = folder / (case + '.py'); path.write_text(text, encoding='utf-8')
        _, digest = read_snapshot(path)
        result = execute_authorized(path, digest, authorized=True)
        expected = 'scratch_write' if case == 'control' else 'denied'
        try: completion = json.loads(result.get('untrusted_sample_stdout', ''))
        except ValueError: completion = {}
        verified = (result['status'] == 'completed_unclassified' and isinstance(completion, dict)
                    and completion.get(expected) is True)
        # Solo pruebas incorporadas conocidas; stdout de un archivo ajeno no acredita comportamiento.
        results.append({'case': case, 'fixture_check_passed': verified, 'result': result})
    return {'stage': 'master_step_13_benign_demo', 'status': 'passed_own_fixtures' if all(x['fixture_check_passed'] for x in results) else 'not_validated',
            'cases': results, 'scope': 'four_known_benign_fixtures', 'syscall_trace_collected': False,
            'trust_auto_added': False, 'active_rules_changed': False, 'malware_confirmed': False,
            'zero_day_confirmed': False, 'limitation': 'Pruebas propias y resultados del programa; no trazas syscall ni clasificación de malware.'}


def main():
    parser = argparse.ArgumentParser(description='Paso 13: copias Python benignas autorizadas, proceso único.')
    parser.add_argument('action', choices=['demo', 'hash', 'run'])
    parser.add_argument('--file', type=Path)
    parser.add_argument('--sha256')
    parser.add_argument('--execute-benign', action='store_true')
    parser.add_argument('--timeout-seconds', type=int, default=5)
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    args = parser.parse_args()
    try:
        if args.action == 'hash':
            if not args.file: raise ValueError('Indica --file.')
            raw, digest = read_snapshot(args.file)
            print(json.dumps({'sha256': digest, 'bytes': len(raw), 'sample_executed': False}, indent=2)); return 0
        if not args.execute_benign: raise ValueError('Requiere --execute-benign; solo programas benignos revisados.')
        if args.action == 'run' and (not args.file or not args.sha256): raise ValueError('Indica --file y --sha256.')
        args.reports.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix='sandbox-master13-', dir=args.reports.resolve()))
        if args.action == 'demo': report = run_demo(folder, True)
        else: report = execute_authorized(args.file, args.sha256, True, args.timeout_seconds)
        (folder / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
        (folder / 'report.html').write_text('<!doctype html><meta charset="utf-8"><title>IMMUNE Paso 13</title>'
            '<h1>IMMUNE · Paso 13 · Sandbox autorizado</h1><p>Ejecutar una copia no demuestra seguridad. '
            'Salida del programa no confiable; ninguna regla o confianza se activa.</p><pre>'
            + html.escape(json.dumps(report, indent=2, ensure_ascii=False)) + '</pre>', encoding='utf-8')
        print(json.dumps(report, indent=2, ensure_ascii=False)); print('Informe visual:', folder / 'report.html')
        print('Evidencia:', folder / 'report.json')
        return 0 if report['status'] in ('passed_own_fixtures', 'completed_unclassified') else 1
    except (OSError, ValueError, SyntaxError, UnicodeError) as exc:
        print('ERROR:', str(exc)); return 1

if __name__ == '__main__': raise SystemExit(main())
