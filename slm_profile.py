#!/usr/bin/env python3
"""Crear configuración CPU para un Qwen2 GGUF ya disponible en la VM."""
import argparse
import json
from pathlib import Path
from immune_local.slm_profiles import configure_profile,inspect_model,PROFILES
from configure_slm import EXPECTED_SHA


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['profiles','inspect','configure'])
    home=Path.home()
    parser.add_argument('--engine',type=Path,default=home/'proyectos/immune-tools/llama.cpp/build/bin/llama-completion')
    parser.add_argument('--model',type=Path,default=home/'proyectos/immune-models/qwen-coder-1.5b-q4.gguf')
    parser.add_argument('--expected-sha',default=EXPECTED_SHA)
    parser.add_argument('--profile',choices=PROFILES,default='cpu_small')
    parser.add_argument('--output',type=Path,default=Path('examples/slm_config.paso08.json'))
    args=parser.parse_args()
    try:
        if args.action=='profiles':result={'profiles':PROFILES,'inference_run':False}
        elif args.action=='inspect':result=inspect_model(args.model)
        else:result=configure_profile(args.engine,args.model,args.output,args.expected_sha,args.profile)
        print(json.dumps(result,indent=2,ensure_ascii=False))
        return 0
    except (OSError,ValueError) as exc:
        print('No se completó:',str(exc));return 1

if __name__=='__main__':raise SystemExit(main())
