"""Separar curación, predicción congelada y revelación de etiquetas."""
import argparse,json
from pathlib import Path
from immune_local import blind_bench as b
from immune_local import external_eval as e

def main():
 p=argparse.ArgumentParser();sub=p.add_subparsers(dest='action',required=True)
 q=sub.add_parser('curate');q.add_argument('--curated',required=True);q.add_argument('--out',required=True)
 q=sub.add_parser('predict');q.add_argument('--public',required=True);q.add_argument('--protocol',required=True);q.add_argument('--out',required=True)
 q=sub.add_parser('score');q.add_argument('--public',required=True);q.add_argument('--answers',required=True);q.add_argument('--bundle',required=True);q.add_argument('--receipt',required=True);q.add_argument('--out',required=True)
 a=p.parse_args();out=Path(a.out);out.mkdir(mode=0o700,parents=True,exist_ok=False)
 if a.action=='curate':
  public,answers=b.prepare(b.load(a.curated));b.save(out/'public.json',public);b.save(out/'answers-private.json',answers)
  print('Curador: entrega únicamente public.json. Conserva answers-private.json fuera del equipo evaluador.')
 elif a.action=='predict':
  bundle=e.predict(b.load(a.public),b.load(a.protocol));b.save(out/'bundle.json',bundle);b.save(out/'receipt.json',bundle['receipt'])
  print('Entrega receipt.json y bundle.json al curador ANTES de recibir etiquetas. No modificar código ni protocolo.')
 else:
  report=e.evaluate(b.load(a.public),b.load(a.answers),b.load(a.bundle),b.load(a.receipt));b.save(out/'report.json',report)
  (out/'report.html').write_text(b.report_html(report).replace('Paso 27','Paso 35'),encoding='utf-8')
  print(json.dumps(report,ensure_ascii=False,indent=2))
 print('Salida:',out.resolve())
if __name__=='__main__':
 try:main()
 except (ValueError,OSError) as exc:raise SystemExit('ERROR: '+str(exc))
