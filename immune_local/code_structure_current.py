"""Analizador activo del Paso maestro 3; referencia anterior en code_structure.py."""
import ast

ANALYZER_VERSION = "master-03.0"
TRY_NODES = (ast.Try,) + ((ast.TryStar,) if hasattr(ast, "TryStar") else ())

SAFE_MATH = (ast.Expression, ast.Constant, ast.BinOp, ast.UnaryOp,
             ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod,
             ast.USub, ast.UAdd)

def constant_arithmetic(node):
    # Solo reconocer sintaxis aritmética acotada; nunca llamar a eval.
    if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
        return False
    if len(node.value)>200:
        return False
    try:
        tree=ast.parse(node.value, mode='eval')
        nodes=list(ast.walk(tree))
        return len(nodes)<=50 and all(isinstance(n, SAFE_MATH) for n in nodes) and all(
            type(n.value) in (int,float) for n in nodes if isinstance(n,ast.Constant))
    except (SyntaxError,ValueError,RecursionError):
        return False

class LocalBindings(ast.NodeVisitor):
    """Nombres del cuerpo actual; no mezclar locales de funciones/clases anidadas."""
    def __init__(self):self.names=set()
    def visit_Name(self,node):
        if isinstance(node.ctx,(ast.Store,ast.Del)):self.names.add(node.id)
    def visit_Import(self,node):
        for alias in node.names:self.names.add(alias.asname or alias.name.split('.')[0])
    def visit_ImportFrom(self,node):
        for alias in node.names:self.names.add(alias.asname or alias.name)
    def visit_FunctionDef(self,node):self.names.add(node.name)
    visit_AsyncFunctionDef=visit_FunctionDef
    visit_ClassDef=visit_FunctionDef
    def visit_ExceptHandler(self,node):
        # La variable de excepción también es local a la función completa.
        if node.name:self.names.add(node.name)
        self.generic_visit(node)
    def visit_Lambda(self,node):pass
    def visit_ListComp(self,node):pass
    visit_SetComp=visit_ListComp
    visit_DictComp=visit_ListComp
    visit_GeneratorExp=visit_ListComp

class Inspector:
    def __init__(self,text):
        self.text=text
        self.operations=[]
        self.limits=set()
        self.flow_context=[]

    def resolve(self,node,env):
        if isinstance(node,ast.Name):return env.get(node.id)
        if isinstance(node,ast.Attribute):
            base=self.resolve(node.value,env)
            return base+'.'+node.attr if isinstance(base,str) else None
        return None

    def forget_constants(self,env):
        # Los efectos desconocidos impiden conservar confianza en valores previos.
        for key,value in list(env.items()):
            if isinstance(value,tuple):env[key]=None

    def literal(self,node,env):
        if isinstance(node,ast.Constant) and isinstance(node.value,str):
            return node if len(node.value)<=200 else None
        if isinstance(node,ast.Name):
            value=env.get(node.id)
            if isinstance(value,tuple) and value[0]=='literal':return ast.Constant(value=value[1])
        return None

    def expression(self,node,env):
        if node is None:return
        if isinstance(node,(ast.ListComp,ast.SetComp,ast.DictComp,ast.GeneratorExp)):
            self.inspect_comprehension(node,env);return
        if isinstance(node,ast.Lambda):
            self.limits.add('expression_scope_not_supported');return
        if isinstance(node,ast.NamedExpr):
            self.forget_constants(env)
            self.limits.add('named_expression_not_resolved')
        if isinstance(node,ast.Call):
            name=self.resolve(node.func,env)
            if name in ('builtins.eval','builtins.exec'):name=name.split('.')[1]
            arg=node.args[0] if node.args else next((k.value for k in node.keywords if k.arg in ('source','args','data','file')),None)
            code=None
            if name in ('eval','exec'):
                if not (name=='eval' and constant_arithmetic(self.literal(arg,env))):
                    code='dynamic_execution_review'
            elif name=='os.system':
                code='os_system_review'
            elif name in ('pickle.loads','pickle.load'):
                code='pickle_deserialization_review'
            elif name in ('subprocess.run','subprocess.Popen','subprocess.call','subprocess.check_output','subprocess.check_call'):
                shell=next((k.value for k in node.keywords if k.arg=='shell'),None)
                expanded=any(k.arg is None for k in node.keywords)
                fixed_list=isinstance(arg,(ast.List,ast.Tuple)) and bool(arg.elts) and all(isinstance(x,ast.Constant) and isinstance(x.value,str) for x in arg.elts)
                if expanded or (shell is not None and not (isinstance(shell,ast.Constant) and shell.value is False)):
                    code='shell_or_unknown_options_review'
                elif not fixed_list:
                    code='variable_command_review'
            elif name is None:
                self.limits.add('unresolved_call')
            if code:
                self.operations.append({'code':code,'line':node.lineno,'end_line':node.end_lineno,
                    'col':node.col_offset,'end_col':node.end_col_offset,
                    'expression':ast.get_source_segment(self.text,node),
                    'flow_context':list(self.flow_context),
                    'execution_confirmed':False,
                    'condition':'Comprobar origen de datos, alcance y uso real; la operación no prueba explotabilidad.'})
        for child in ast.iter_child_nodes(node):self.expression(child,env)
        if isinstance(node,ast.NamedExpr):
            # El valor se analiza antes de invalidar el destino; no inferir el alias.
            for target in ast.walk(node.target):
                if isinstance(target,ast.Name):env[target.id]=None
        if isinstance(node,ast.Call):self.forget_constants(env)

    def invalidate_writes(self,node,env):
        # Recorrido conservador; incluye nombres asignados/importados en rutas no resueltas.
        for item in ast.walk(node):
            if isinstance(item,ast.Name) and isinstance(item.ctx,(ast.Store,ast.Del)):
                env[item.id]=None
            elif isinstance(item,ast.ExceptHandler) and item.name:
                env[item.name]=None
            elif isinstance(item,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
                env[item.name]=None
            elif isinstance(item,(ast.Import,ast.ImportFrom)):
                for alias in item.names:
                    if alias.name=='*':env.clear()
                    else:env[alias.asname or alias.name.split('.')[0]]=None

    def flow_body(self,body,env,label,method_env=None):
        self.flow_context.append(label)
        try:self.statements(body,env.copy(),method_env)
        finally:self.flow_context.pop()

    def inspect_flow(self,node,env,method_env=None):
        # Ver operaciones posibles no demuestra alcance, ruta ni número de iteraciones.
        self.limits.add('control_flow_not_resolved')
        self.forget_constants(env)
        if isinstance(node,ast.If):
            self.expression(node.test,env)
            if isinstance(node.test,ast.Constant) and type(node.test.value) is bool:
                # Solo True/False literales: no evaluar expresiones ni asumir datos.
                selected=node.body if node.test.value else node.orelse
                label='literal_if_body' if node.test.value else 'literal_if_else'
                self.flow_body(selected,env,label,method_env)
                # Una asignación en la rama imposible no modifica el ámbito exterior.
                # LocalBindings sigue conservando las reglas de ámbito de funciones.
                for statement in selected:self.invalidate_writes(statement,env)
                self.forget_constants(env)
                return
            self.flow_body(node.body,env,'if_body',method_env)
            self.flow_body(node.orelse,env,'if_else',method_env)
        else:
            # No confiar en valores previos que puedan cambiar en otra iteración.
            loop_env=env.copy()
            self.invalidate_writes(node,loop_env)
            if isinstance(node,ast.While):
                self.expression(node.test,loop_env)
            else:
                self.expression(node.iter,loop_env)
            self.flow_body(node.body,loop_env,'loop_body',method_env)
            self.flow_body(node.orelse,loop_env,'loop_else',method_env)
        # No unir ramas fingiendo una procedencia conocida. Mantener incertidumbre.
        self.invalidate_writes(node,env)
        self.forget_constants(env)

    def inspect_comprehension(self,node,env):
        # Recorrer posibles operaciones; no inferir iteraciones ni consumo del generador.
        self.limits.add('comprehension_flow_not_resolved')
        local=env.copy()
        self.flow_context.append('comprehension')
        try:
            for generator in node.generators:
                # El iterable se resuelve antes de ligar el objetivo de este for.
                self.expression(generator.iter,local)
                for target in ast.walk(generator.target):
                    if isinstance(target,ast.Name):local[target.id]=None
                if generator.is_async:self.limits.add('async_iteration_not_resolved')
                for condition in generator.ifs:self.expression(condition,local)
            if isinstance(node,ast.DictComp):
                self.expression(node.key,local)
                self.expression(node.value,local)
            else:self.expression(node.elt,local)
        finally:self.flow_context.pop()
        # Walrus puede escribir fuera del ámbito de la comprensión. No heredar alias.
        for item in ast.walk(node):
            if isinstance(item,ast.NamedExpr):
                for target in ast.walk(item.target):
                    if isinstance(target,ast.Name):env[target.id]=None
        self.forget_constants(env)

    def inspect_try(self,node,env,method_env=None):
        self.limits.add('exception_flow_not_resolved')
        self.forget_constants(env)
        self.flow_body(node.body,env,'try_body',method_env)
        # Una excepción puede ocurrir antes o después de cada asignación.
        uncertain=env.copy()
        for statement in node.body:self.invalidate_writes(statement,uncertain)
        for handler in node.handlers:
            branch=uncertain.copy()
            self.expression(handler.type,branch)
            if handler.name:branch[handler.name]=None
            self.flow_body(handler.body,branch,'except_body',method_env)
        self.flow_body(node.orelse,uncertain,'try_else',method_env)
        final_env=env.copy()
        self.invalidate_writes(node,final_env)
        self.flow_body(node.finalbody,final_env,'try_finally',method_env)
        self.invalidate_writes(node,env)
        self.forget_constants(env)

    def inspect_class(self,node,env,method_env=None):
        # Bases, decoradores y metaclase son expresiones del ámbito de definición.
        self.limits.add('class_dispatch_not_resolved')
        if node.bases:self.limits.add('inheritance_not_resolved')
        if node.keywords:self.limits.add('metaclass_options_not_resolved')
        if node.decorator_list:self.limits.add('decorators_not_resolved')
        for expression in (*node.decorator_list,*node.bases):self.expression(expression,env)
        for keyword in node.keywords:self.expression(keyword.value,env)
        # Los métodos NO cierran sobre el espacio de nombres de la clase.
        # Una clase anidada tampoco hereda los atributos de la clase exterior.
        lexical=(method_env if method_env is not None else env).copy()
        self.forget_constants(lexical)
        self.flow_context.append('class:'+node.name)
        try:self.statements(node.body,lexical.copy(),lexical)
        finally:self.flow_context.pop()
        env[node.name]=None
        self.forget_constants(env)

    def statements(self,body,env,method_env=None):
        for node in body:
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                # Los valores por defecto se evalúan en el ámbito de definición,
                # antes de crear los parámetros locales. No se heredan como constantes.
                for default in (*node.args.defaults,*node.args.kw_defaults):
                    self.expression(default,env)
                # Los nombres locales ocultan los externos incluso antes de asignarse.
                lexical=method_env if method_env is not None else env
                local={key:(None if isinstance(value,tuple) else value) for key,value in lexical.items()}
                bindings=LocalBindings()
                for statement in node.body:bindings.visit(statement)
                for name in bindings.names:local[name]=None
                for arg in (*node.args.posonlyargs,*node.args.args,*node.args.kwonlyargs):local[arg.arg]=None
                for arg in (node.args.vararg,node.args.kwarg):
                    if arg:local[arg.arg]=None
                if method_env is None:local[node.name]=None
                self.flow_context.append(('method:' if method_env is not None else 'function:')+node.name)
                try:self.statements(node.body,local)
                finally:self.flow_context.pop()
                env[node.name]=None
                if node.decorator_list:self.limits.add('decorators_not_resolved')
            elif isinstance(node,ast.Import):
                for alias in node.names:env[alias.asname or alias.name.split('.')[0]]=alias.name if alias.asname else alias.name.split('.')[0]
            elif isinstance(node,ast.ImportFrom):
                for alias in node.names:
                    if alias.name=='*':self.limits.add('star_import');env.clear()
                    else:env[alias.asname or alias.name]=(node.module+'.'+alias.name) if node.module and not node.level else None
            elif isinstance(node,(ast.Assign,ast.AnnAssign)):
                self.expression(node.value,env)
                literal=self.literal(node.value,env)
                value=('literal',literal.value) if literal is not None else self.resolve(node.value,env)
                targets=node.targets if isinstance(node,ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target,ast.Name):env[target.id]=value
                    else:
                        self.limits.add('complex_assignment')
                        for child in ast.walk(target):
                            if isinstance(child,ast.Name):env[child.id]=None
            elif isinstance(node,(ast.If,ast.For,ast.While,ast.AsyncFor)):
                self.inspect_flow(node,env,method_env)
            elif isinstance(node,ast.ClassDef):
                self.inspect_class(node,env,method_env)
            elif isinstance(node,TRY_NODES):
                self.inspect_try(node,env,method_env)
            elif isinstance(node,(ast.With,ast.AsyncWith,ast.Match)):
                # No unir ramas inventando una procedencia; avisar cobertura parcial.
                self.limits.add('compound_statement_not_resolved')
                self.forget_constants(env)
                for item in ast.walk(node):
                    if isinstance(item,ast.Name) and isinstance(item.ctx,(ast.Store,ast.Del)):env[item.id]=None
                if isinstance(node,ast.ClassDef):env[node.name]=None
            else:
                self.expression(node,env)
                if isinstance(node,(ast.AugAssign,ast.Delete)):
                    for item in ast.walk(node):
                        if isinstance(item,ast.Name) and isinstance(item.ctx,(ast.Store,ast.Del)):env[item.id]=None

def analyze_structure(text):
    if len(text.encode('utf-8'))>12000:
        return {'status':'incomplete','operations':[],'limitations':['sample_over_12000_bytes'],'safe':None}
    try:tree=ast.parse(text)
    except (SyntaxError,ValueError,RecursionError):
        return {'status':'incomplete','operations':[],'limitations':['python_parse_error'],'safe':None}
    inspector=Inspector(text)
    try:inspector.statements(tree.body,{'eval':'eval','exec':'exec'})
    except RecursionError:
        inspector.limits.add('ast_recursion_limit')
    return {'status':'review' if inspector.operations else 'incomplete' if inspector.limits else 'no_supported_signal',
            'operations':inspector.operations,'limitations':sorted(inspector.limits),
            'scope':'limited_python_ast_no_execution','safe':None,'zero_day_confirmed':False,
            'analyzer_version':ANALYZER_VERSION}

def quote_matches_operation(text, finding, operation):
    """Comparar ubicaciones UTF-8; no confundir texto igual en otra columna."""
    lines=text.splitlines()
    line=finding.get('line')
    quote=finding.get('quote')
    if type(line) is not int or not 1<=line<=len(lines) or not isinstance(quote,str) or not quote:
        return False
    if not operation['line']<=line<=operation['end_line']:
        return False
    source=lines[line-1].encode('utf-8');needle=quote.encode('utf-8')
    start=source.find(needle)
    # Sin columna de cita, varias apariciones son ambiguas: no elegir una.
    if start<0 or source.find(needle,start+1)>=0:
        return False
    end=start+len(needle)
    left=operation['col'] if line==operation['line'] else 0
    right=operation['end_col'] if line==operation['end_line'] else len(source)
    if right<=left:
        return False
    # Una cita contenida en la llamada o que cubre todo su tramo de línea.
    return (left<=start and end<=right) or (start<=left and right<=end)


def assess_evidence(text,slm_result,structure=None):
    """Correlación mecánica de cita con operación; NO valida la explicación libre."""
    structure=structure if structure is not None else analyze_structure(text)
    if slm_result.get('status')!='candidate':
        return {'status':'not_assessed','reason':slm_result.get('status','missing'),
                'findings':[],'safe':None,'active_rules_changed':False}
    checked=[]
    for finding in slm_result['review']['findings']:
        matches=[]
        for operation in structure['operations']:
            if quote_matches_operation(text,finding,operation):
                matches.append(operation['code'])
        checked.append({'line':finding['line'],'quote':finding['quote'],
                        'status':'operation_matched' if matches else 'unverified',
                        'operation_codes':matches})
    return {'status':'operation_matched' if any(f['operation_codes'] for f in checked) else 'unverified',
            'findings':checked,'safe':None,'active_rules_changed':False,
            'reasoning_validated':False,'evidence_version':'0.3.1','limitation':'Coincidencia de ubicación y operación; no confirma la interpretación del modelo.'}
