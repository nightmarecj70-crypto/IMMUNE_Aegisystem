"""Paso 28: verificar entrega local sin instalar ni modificar el sistema."""
import argparse,json
from pathlib import Path
from immune_local.package_audit import verify,check_record
from immune_local.storage import read_bounded

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parent);args=parser.parse_args()
    try:
        result=verify(args.root);result['delivery_record']=check_record(json.loads(read_bounded(args.root/'delivery_record.json')))
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0 if result['status']=='verified_listed_files' else 1
    except (OSError,ValueError) as error:print('ERROR:',str(error));return 1
if __name__=='__main__':raise SystemExit(main())
