"""Paso 23: comparación SQLite en estados ficticios nuevos."""
import html
import json
from pathlib import Path
import tempfile
from immune_local.sqlite_lab import measure


def main():
    parent=Path(__file__).resolve().parent/'reports';parent.mkdir(exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='sqlite-master23-',dir=parent))
    try:report=measure(folder)
    except Exception as error:
        report={'stage':'master_step_23_sqlite_local_measurement','status':'failed',
                'checks_passed':False,'error':str(error),'active_rules_changed':False}
    text=json.dumps(report,ensure_ascii=False,indent=2)
    (folder/'report.json').write_text(text,encoding='utf-8')
    (folder/'report.html').write_text('<meta charset="utf-8"><h1>IMMUNE · Paso 23 · SQLite</h1>'
        '<p>Medición local; no prueba de disco lento real.</p><pre>'+html.escape(text)+'</pre>',encoding='utf-8')
    print(text);print('Informe visual:',folder/'report.html')
    return 0 if report['checks_passed'] else 1

if __name__=='__main__':raise SystemExit(main())
