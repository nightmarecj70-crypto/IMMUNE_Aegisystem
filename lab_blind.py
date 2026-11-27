"""Paso 27: separar muestras y etiquetas, predecir y comparar."""
import argparse,json,os,resource,subprocess,sys
from pathlib import Path
from immune_local import blind_bench as b
from immune_local.local_setup import safe_directory

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('prepare','predict','score','_predict'))
 for name in ('curated','public','answers','predictions'):p.add_argument('--'+name,type=Path)
 p.add_argument('--out',required=True,type=Path);a=p.parse_args()
 try:
  out=safe_directory(a.out);out.mkdir(mode=0o700,parents=True,exist_ok=True)
  if a.action=='prepare':
   if a.curated is None:raise ValueError('Falta --curated.')
   public,answers=b.prepare(b.load(a.curated));b.save(out/'public.json',public);b.save(out/'answers.private.json',answers)
   print('El curador conserva answers.private.json; entrega solo public.json al evaluador.')
  elif a.action=='predict':
   if a.public is None:raise ValueError('Falta --public.')
   r=subprocess.run([sys.executable,str(Path(__file__).resolve()),'_predict','--public',str(a.public.resolve()),'--out',str(out.resolve())],stdin=subprocess.DEVNULL,capture_output=True,timeout=60)
   if r.returncode:raise ValueError('Auxiliar falló: '+(r.stderr+r.stdout).decode(errors='replace')[-1000:])
   print(r.stdout.decode(),end='')
  elif a.action=='_predict':
   # Límites de nuestro auxiliar; las muestras se leen como texto, nunca se ejecutan.
   resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,)*2);resource.setrlimit(resource.RLIMIT_CPU,(30,30));resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024*1024,)*2)
   b.save(out/'predictions.json',b.predict(b.load(a.public)));print('Predicciones:',out/'predictions.json')
  else:
   if any(x is None for x in (a.public,a.answers,a.predictions)):raise ValueError('Faltan public, answers o predictions.')
   r=b.score(b.load(a.public),b.load(a.answers),b.load(a.predictions));b.save(out/'report.json',r)
   fd=os.open(out/'report.html',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
   with os.fdopen(fd,'w') as f:f.write(b.report_html(r))
   print(json.dumps({k:r[k] for k in ('status','total','scored','counts_conclusive_only','excluded','independence_verified')},indent=2));print('Informe:',out/'report.html')
  return 0
 except (OSError,ValueError,subprocess.TimeoutExpired) as e:print('ERROR:',str(e));return 1
if __name__=='__main__':raise SystemExit(main())
