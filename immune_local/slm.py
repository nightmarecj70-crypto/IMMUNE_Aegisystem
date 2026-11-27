"""SLM local opcional: un proceso por trabajo, sin herramientas ni promoción de reglas."""
import hashlib
import json
from pathlib import Path
import tempfile
import time
from .slm_response import SCHEMA, ResponseError, make_prompt, validate_response
from .runtime import bounded_run, sandbox_argv


def load_config(path):
    with open(path,'rb') as handle:
        raw = handle.read(8193)
    if len(raw)>8192:
        raise ValueError('Configuración demasiado grande')
    config = json.loads(raw)
    required = {'llama_cli','model','model_sha256','threads','memory_mb','timeout'}
    performance={'context_tokens','max_tokens','max_input_bytes','batch_tokens','microbatch_tokens','gpu_layers'}
    if not isinstance(config,dict) or set(config) not in (required,required|performance):
        raise ValueError('Campos de configuración incorrectos')
    for key, low, high in [('threads',1,4),('memory_mb',512,16384),('timeout',10,300)]:
        if type(config[key]) is not int or not low<=config[key]<=high:
            raise ValueError('Límite inválido: '+key)
    if performance<=set(config):
        for key,low,high in [('context_tokens',1024,4096),('max_tokens',128,768),
                             ('max_input_bytes',256,12000),('batch_tokens',32,512),('microbatch_tokens',16,128)]:
            if type(config[key]) is not int or not low<=config[key]<=high:
                raise ValueError('Límite inválido: '+key)
        if type(config['gpu_layers']) is not int or config['gpu_layers']!=0:
            raise ValueError('Los perfiles del Paso 8 son CPU; gpu_layers debe ser cero.')
        if config['microbatch_tokens']>config['batch_tokens']:
            raise ValueError('Microbatch supera batch.')
    for key in ('llama_cli','model'):
        if not isinstance(config[key],str):
            raise ValueError(key+' debe ser texto')
        path = Path(config[key])
        if not path.is_absolute() or path.is_symlink() or not path.is_file():
            raise ValueError(key+' debe ser un archivo local absoluto, sin enlace')
    if not isinstance(config['model_sha256'],str) or len(config['model_sha256'])!=64:
        raise ValueError('Se requiere huella del modelo')
    return config


def analyze(text, config_path):
    if not config_path:
        return {'status':'unavailable','reason':'SLM no configurado; no hubo inferencia'}
    try:
        config = load_config(config_path)
        profiled='context_tokens' in config
        if profiled and len(text.encode('utf-8'))>config['max_input_bytes']:
            return {'status':'inconclusive','reason':'Entrada supera el presupuesto del perfil; no hubo inferencia',
                    'inference_run':False,'active_rules_changed':False,'zero_day_confirmed':False}

        # La huella fija evita cambiar inadvertidamente de modelo entre pruebas.
        digest = hashlib.sha256()
        with open(config['model'],'rb') as model:
            for block in iter(lambda:model.read(1024*1024),b''):
                digest.update(block)
        if digest.hexdigest()!=config['model_sha256']:
            raise ValueError('La huella del modelo no coincide')
        prompt = make_prompt(text)
        started = time.monotonic()
        with tempfile.TemporaryDirectory(prefix='immune-slm-') as temp:
            file = Path(temp)/'prompt.txt'
            file.write_text(prompt,encoding='utf-8')
            schema_file=Path(temp)/'response.schema.json'
            schema_file.write_text(json.dumps(SCHEMA),encoding='utf-8')
            executable = Path(config['llama_cli'])
            if executable.name != 'llama-completion':
                raise ValueError('Configura llama-completion; llama-cli interactivo no sirve para este contrato')
            bindings = [(file,'/input/prompt.txt'),(config['model'],'/model.gguf'),(executable,'/engine/llama-completion'),(schema_file,'/input/schema.json')]
            # Solo bibliotecas junto al ejecutable; nunca se expone todo HOME.
            for library in executable.parent.glob('*.so*'):
                if library.is_file():
                    bindings.append((library.resolve(),'/engine/'+library.name))
            command = ['/engine/llama-completion','--offline','-m','/model.gguf','-f','/input/prompt.txt',
                       '-t',str(config['threads']),'-c',str(config.get('context_tokens',4096)),'-n',str(config.get('max_tokens',768)),
                       '--no-conversation','--no-display-prompt','--simple-io','--no-escape',
                       '--json-schema-file','/input/schema.json','--temp','0','--seed','42']
            if profiled:
                command+=['-b',str(config['batch_tokens']),'-ub',str(config['microbatch_tokens']),'-ngl','0']
            argv = sandbox_argv(command,bindings)
            boundary = argv.index('--chdir')
            argv[boundary:boundary] = ['--setenv','LD_LIBRARY_PATH','/engine']
            code, output, diagnostics = bounded_run(argv, timeout=config['timeout'],memory_mb=config['memory_mb'],separate_stderr=True)
        elapsed=round(time.monotonic()-started,3)
        if code!=0:
            return {'status':'error','reason':'El motor o el aislamiento fallaron',
                    'diagnostic':diagnostics[:2000], 'elapsed_seconds':elapsed}
        # El ejecutable añade este cierre fuera del JSON. Retirar una sola
        # aparición terminal exacta; NO rescatar JSON entre banners ni logs.
        # El validador estricto sigue comprobando todo el contenido restante.
        trimmed_output = output.rstrip(' \t\r\n')
        transport_suffix_removed = trimmed_output.endswith(' [end of text]')
        if transport_suffix_removed:
            output = trimmed_output[:-len(' [end of text]')]
        try:
            response=validate_response(output,text)
        except ResponseError as exc:
            return {'status':'invalid_output','reason':str(exc), 'elapsed_seconds':elapsed,
                    'active_rules_changed':False, 'response_format_valid':False}
        status={'review':'candidate','no_finding':'completed_no_finding',
                'insufficient_context':'inconclusive'}[response['decision']]
        return {'status':status,'model_sha256':config['model_sha256'], 'review':response,
                'validation':'unverified_hypothesis','response_format_valid':True,
                'evidence_check':'literal_quote_at_line_only', 'elapsed_seconds':elapsed,
                'zero_day_confirmed':False,'active_rules_changed':False,
                'input_scope':'entire_supplied_sample_with_profile_limit' if profiled else 'first_12000_bytes', 'adapter_version':'0.8.0' if profiled else '0.2.1',
                'resource_profile_applied':profiled,'input_truncated_by_adapter':False,
                'transport_suffix_removed':transport_suffix_removed,
                'stop_reason':'not_exposed_by_completion_cli',
                'diagnostic_bytes':len(diagnostics.encode('utf-8'))}
    except (OSError, ValueError, TimeoutError) as exc:
        return {'status':'error','reason':str(exc)}
