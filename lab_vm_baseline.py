"""Paso 8: referencia reproducible antes de la VM, sin ejecutar las muestras."""
import hashlib
import html
import json
import platform
from pathlib import Path
import tempfile
from immune_local.coverage_eval import evaluate, render_html

ROOT = Path(__file__).resolve().parent
FROZEN_FILES = (
    'immune_local/code_structure.py', 'immune_local/coverage_eval.py',
    'examples/coverage_cases_v1.json', 'examples/transfer_cases_v1.json',
)


def verify_frozen(root=ROOT):
    """Detectar cambios accidentales. Un manifiesto local NO autentica al autor."""
    manifest = json.loads((root / 'examples/step8_manifest.json').read_text())
    if set(manifest['files']) != set(FROZEN_FILES):
        raise ValueError('El manifiesto no contiene los cuatro archivos esperados')
    hashes = {}
    for name in FROZEN_FILES:
        digest = hashlib.sha256((root / name).read_bytes()).hexdigest()
        if digest != manifest['files'][name]:
            raise ValueError('Referencia modificada: ' + name)
        hashes[name] = digest
    return hashes


def signal_accounting(rows):
    """Contar también cobertura parcial; no convertir abstenciones en aciertos."""
    output = {}
    for label in ('review', 'control', 'ambiguous'):
        selected = [row for row in rows if row['label'] == label]
        output[label] = {
            'total': len(selected),
            'with_signal': [r['id'] for r in selected if r['signal']],
            'without_signal': [r['id'] for r in selected if not r['signal']],
            'partial': [r['id'] for r in selected if r['partial']],
        }
    return output


def build_report(root=ROOT):
    hashes = verify_frozen(root)
    groups = {}
    for group, name in (('known', 'coverage_cases_v1.json'),
                        ('new_project_cases', 'transfer_cases_v1.json')):
        dataset = json.loads((root / 'examples' / name).read_text(encoding='utf-8'))
        result = evaluate(dataset)
        result['all_labels_accounting'] = signal_accounting(result['details'])
        groups[group] = result
    # No confundir terminar el experimento con aprobar capacidad de defensa.
    return {
        'stage': 'pre_vm_project_baseline', 'evaluation_completed': True,
        'protection_certified': False, 'independent_validation': False,
        'analyzer_changed': False, 'slm_run': False,
        'samples_executed': False, 'active_rules_changed': False,
        'zero_day_confirmed': False, 'file_sha256': hashes,
        'environment': {'python': platform.python_version(),
                        'system': platform.system(), 'release': platform.release()},
        'groups': groups,
        'next_activity': 'benign_linux_vm_tests',
        'limitation': ('Ejemplos nuevos redactados por el mismo proyecto, no una prueba ciega '
                       'ni independiente. Etiquetas de revisión no equivalen a malware. '
                       'La VM debe prepararse y verificarse por separado; este informe no certifica su aislamiento.'),
    }


def render_report(report):
    sections = []
    for name, result in report['groups'].items():
        # Reutilizar las filas escapadas del informe existente, sin insertar código HTML de muestras.
        page = render_html(result)
        body = page[page.index('<h1>'):page.rindex('</html>')]
        body = body.replace('<h1>IMMUNE · evaluación de cobertura</h1>',
                            '<h2>' + ('Lote conocido · 20 casos' if name == 'known'
                                      else 'Lote nuevo del proyecto · 24 casos') + '</h2>')
        accounting = html.escape(json.dumps(result['all_labels_accounting'], ensure_ascii=False, indent=2))
        sections.append(body + '<h3>Todos los casos, incluidos los parciales</h3><pre>' + accounting + '</pre>')
    return '''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>IMMUNE · Paso 8 · referencia para VM</title><style>
body{font:16px system-ui;max-width:1100px;margin:32px auto;padding:0 20px;background:#101925;color:#e8edf3}
h1,h2{color:#7bddd1}table{border-collapse:collapse;width:100%}td,th{padding:10px;border:1px solid #405066;text-align:left}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#1b2939;padding:18px}.scroll{overflow:auto}
</style><h1>IMMUNE · Paso 8</h1><p>Referencia previa a las pruebas benignas en VM. Analizador del Paso 7 sin cambios.</p>
<p><strong>Evaluación completada no significa protección aprobada.</strong> No se ejecutaron muestras ni se cargó el SLM.</p><p>''' + html.escape(report['limitation']) + '</p>' + ''.join(sections) + '</html>'


def write_report(report, reports):
    reports.mkdir(parents=True, exist_ok=True)
    # Cada ejecución conserva los resultados anteriores.
    folder = Path(tempfile.mkdtemp(prefix='pre-vm-', dir=reports))
    (folder / 'report.json').write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding='utf-8')
    (folder / 'report.html').write_text(render_report(report), encoding='utf-8')
    return folder


def main():
    try:
        report = build_report()
        folder = write_report(report, ROOT / 'reports')
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        print('No se completó la evaluación: ' + str(exc))
        return 1
    brief = {k: v for k, v in report.items() if k != 'groups'}
    brief['groups'] = {name: {'summary': value['summary'],
                             'all_labels_accounting': value['all_labels_accounting']}
                       for name, value in report['groups'].items()}
    print(json.dumps(brief, ensure_ascii=True, indent=2))
    print('Informe visual: ' + str(folder / 'report.html'))
    print('Evidencia: ' + str(folder / 'report.json'))
    print('Siguiente actividad: pruebas benignas en una VM Linux; no certificación antivirus.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
