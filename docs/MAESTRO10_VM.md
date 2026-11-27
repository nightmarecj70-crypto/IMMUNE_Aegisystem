# IMMUNE · Plan maestro · Paso 10

## Objetivo → qué se construye

Guardar y reutilizar respuestas SLM de formato aceptado cuando coincidan contenido, configuración e identidad local del análisis. Evitar una inferencia repetida no mejora por sí mismo la precisión: una hipótesis errónea también puede reutilizarse hasta su caducidad.

La clave incluye SHA-256 de la muestra, configuración completa, motor, bibliotecas .so junto al motor y archivos de política/conector/respuesta/runtime/caché. Antes de cada consulta se vuelven a leer modelo y motor para comprobar huellas; no se reutiliza basándose solo en nombre o tamaño. Tras una inferencia aceptada se revalida la identidad antes de guardar. Esto no es una instantánea atómica contra un atacante concurrente.

## Archivos → propósito e integración

- `immune_local/hypothesis_cache.py`: caché SQLite separada y adaptador `cached_analyze`, que consulta la caché y solo llama al conector anterior si falta una respuesta reutilizable.
- `lab_hypothesis_cache.py`: demostración con doble, o dos consultas reales consecutivas a una muestra benigna del propio proyecto.
- `tests/test_master_hypothesis_cache.py` y `scripts/validar_paso10.sh`: identidad, caducidad, límites, corrupción, persistencia y bloqueo SQLite.

El núcleo, motor de lotes, correlación y conector SLM anteriores permanecen sin cambios. Este adaptador es optativo: immune.py worker y batch_immune.py no pasan automáticamente por esta nueva caché. La caché anterior de resultados y las reglas activas no se modifican. No hay dependencias nuevas.

La base admite hasta 256 entradas, caducidad de 24 horas, payload de hasta 16 KiB por entrada y límite solicitado de páginas equivalente a unos 8 MiB. Se eliminan vencidas al guardar y después las más antiguas por fecha de creación. Un hit hace SELECT y no renueva la caducidad ni escribe contadores; abrir una base puede configurar SQLite e inicializar su esquema. No se implementa LRU aquí: esa limpieza tiene su paso previsto.

La base es privada (600) dentro de una carpeta propia sin escritura de terceros (nueva carpeta 700). Se guardan citas y explicación del modelo, no la muestra completa ni logs del motor. Las citas sí pueden contener datos del usuario: no usar secretos para este laboratorio. La base no está cifrada y un administrador/usuario con acceso puede leerla o alterarla. Los hashes no son autenticación.

## Cómo ejecutar/probar en tu VM

1. Extrae el ZIP y mueve immune_maestro_paso10 a Carpeta personal/proyectos. Conserva el Paso 8 con su configuración local y el motor/modelo ya instalados.
2. Abre Terminal y ejecuta, una línea a la vez y sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso10
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso10.sh
python lab_hypothesis_cache.py
```

Espera **24 tests y OK**. El laboratorio predeterminado usa un doble, nunca un modelo real:

| Campo | Esperado |
| --- | --- |
| mode | test_double |
| status | passed |
| test_double_calls | 1 |
| first.cache_status | miss_stored |
| second.cache_status | hit |
| second.engine_invoked | false |
| reasoning_validated / active_rules_changed / zero_day_confirmed | false |

3. Abre Informe visual en Firefox escribiendo file:// seguido de su ruta absoluta. No necesitas localhost, otra terminal ni cargar el modelo para este primer laboratorio.

## Comprobar la caché con tu modelo real del Paso 8

Como ya configuraste y ejecutaste el perfil en la VM, reutiliza esa configuración sin copiar rutas ni volver a descargar pesos:

```bash
python lab_hypothesis_cache.py --run --config "$HOME/proyectos/immune_maestro_paso08/examples/slm_config.paso08.json"
```

Este comando crea una base de prueba nueva por ejecución y hace dos consultas. La primera solicita inferencia; si el formato/evidencia son aceptados, almacena la respuesta. La segunda debe dar hit sin invocar el motor. Si la primera falla, la segunda se deja not_run, evitando un reintento automático de una inferencia fallida.

Espera mode real, status passed, primera miss_stored y segunda hit. La primera puede tardar hasta el plazo configurado del auxiliar más las lecturas de integridad del modelo. La segunda todavía lee huellas, por lo que no es instantánea ni se garantiza menos de 5 ms. No se midió consumo térmico o ahorro energético.

El laboratorio informa current_call_seconds por consulta: incluye la preparación de caché y huellas. El elapsed_seconds que pueda traer la primera respuesta corresponde a la medición original del conector; no se copia como duración de la segunda. Cada nueva ejecución del laboratorio empieza con una base nueva. La API puede usar una misma ruta privada para conservar la caché entre procesos.

Si no encuentra la configuración, comprueba con:

```bash
ls -l ~/proyectos/immune_maestro_paso08/examples/slm_config.paso08.json
```

No sobrescribas la configuración ni cambies el modelo para forzar un hit. Si aparece error o not_validated, comparte first y second.

## Pruebas → análisis de fallos → correcciones

Se ejecutaron 24 pruebas nuevas, todas aprobadas, y la demostración con doble. Se comprobaron persistencia al reabrir, ausencia de escrituras en hits, caducidad y reloj que retrocede, límite de entradas, payload corrupto, evidencia falsa aunque coincida el checksum, rechazo de respuestas inválidas, cambios de código/configuración/motor/biblioteca/modelo, cambios durante inferencia, permisos, bloqueo SQLite y conservación de resultados no_finding sin tratarlos como seguridad.

No hubo fallos en estas pruebas. Los casos de error son simulaciones esperadas y no se ocultan como hits. No se repitieron suites completas del núcleo sin cambios ni se ejecutó un modelo real en el entorno de desarrollo: esa comprobación depende de tu VM. La prueba real del Paso 8 no demuestra todavía que esta caché funcione con tu motor; el comando anterior realiza esa comprobación nueva.

## Límites y resultados

- Se reutilizan candidate, completed_no_finding e inconclusive solo con respuesta de formato/evidencia literal válida, identidad esperada y banderas que niegan cambios activos/zero-day. No se guardan errores ni respuestas sin formato aceptado.
- Hit no significa seguro. No confirma razonamiento ni explotabilidad. No añade confianza de dominios, no aprende reglas, no bloquea procesos, no ejecuta muestras ni elimina archivos.
- La caché local no autentica al modelo, al informe ni al usuario. Cambios coherentes de un atacante con acceso a la base y permisos del usuario pueden generar registros válidos en formato. La evidencia literal no valida semántica.
- No se incluyen en la identidad todas las bibliotecas del sistema, hardware o cada estado externo que pueda afectar una inferencia. Se incluyen el ejecutable y las bibliotecas expuestas junto a él por el conector. Cambios de entorno externos pueden requerir usar una base nueva.
- El límite de páginas corresponde a la base, no a todos los informes/journals transitorios ni al almacenamiento global. No se midió RSS ni temperatura. SQLite ocupado o corrupto produce error: no se inicia una inferencia silenciosa como alternativa.
- Las consultas secuenciales reutilizan resultados. Procesos concurrentes que fallen a la vez en la caché pueden repetir inferencias; no hay bloqueo de inferencia único entre procesos en esta versión.
- Verificar huellas mantiene lecturas de disco. La primera inferencia aceptada vuelve a comprobar integridad antes de guardar, lo cual también consume tiempo. No se promete aceleración total en cada equipo.

Tras las comprobaciones de la VM, el Paso 10 estará probado dentro de este alcance. Completar 10 de 30 pasos no certifica que se haya alcanzado un tercio de la eficacia comercial objetivo.
