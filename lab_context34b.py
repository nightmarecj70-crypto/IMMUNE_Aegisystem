"""Operador local: consultar, aprobar, revocar o leer texto aislado fijo."""
import argparse,json
from immune_local.browser_context import ContextMemory,default_state,SNAPSHOT,fingerprint

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['status','approve','revoke','preview']);p.add_argument('--ttl',type=int,default=60);a=p.parse_args()
    if a.action=='preview':
        if input('Escribe AISLAR para leer el snapshot fijo sin navegación: ')!='AISLAR':result={'status':'cancelled'}
        else:
            from immune_local.social_review import isolated_preview
            result=isolated_preview(SNAPSHOT)
    else:
        memory=ContextMemory(default_state())
        try:
            if a.action=='approve':
                print('Snapshot ficticio local. SHA-256:',fingerprint(SNAPSHOT))
                if input('Escribe APROBAR para recordar SOLO este snapshot: ')!='APROBAR':result={'status':'cancelled'}
                else:result=memory.approve(fingerprint(SNAPSHOT),True,a.ttl)
            elif a.action=='revoke':result=memory.revoke()
            else:result=memory.review()
        finally:memory.close()
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
