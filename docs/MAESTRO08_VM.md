# IMMUNE · Plan maestro · Paso 8

## Objetivo → qué se construye

Controlar los presupuestos del conector llama-completion para un modelo Qwen2 GGUF cuantizado que ya tengas. Dos perfiles CPU fijan hilos, contexto, generación, entrada y tamaños de procesamiento interno. No se descarga ni se recuantiza ningún modelo automáticamente. Aceptar metadatos de cuantización es distinto de demostrar que un modelo funciona o que su precisión basta.

| Parámetro | cpu_small | cpu_balanced |
| --- | --- | --- |
| Hilos | 1 | 2 |
| Memoria virtual máxima solicitada al auxiliar | 2048 MiB | 4096 MiB |
| Tiempo del auxiliar | 180 s | 300 s |
| Contexto solicitado | 2048 tokens | 4096 tokens |
| Salida máxima | 256 tokens | 512 tokens |
| Entrada máxima | 1024 bytes | 4096 bytes |
| Batch / microbatch | 128 / 32 | 256 / 64 |
| Capas GPU solicitadas | 0 | 0 |

Estos son presupuestos elegidos, no mediciones de RAM ni garantías para una PC de 2 GB. Memoria virtual y RSS no son equivalentes. Un modelo puede no caber aunque su archivo pese menos que el límite. Reducir salida puede dejar JSON incompleto: se rechaza, no se repara inventando una respuesta.

## Archivos → propósito e integración

- `immune_local/slm_profiles.py`: inspección acotada de cabecera y metadatos GGUF, huella en bloques y creación exclusiva de una configuración privada. Arquitectura admitida qwen2 por la plantilla actual. Se admiten tipos declarados de las familias Q4_0/Q4_1/Q8_0/Q2_K/Q3_K/Q4_K/Q5_K/Q6_K dentro de la lista explícita del código; no todos los formatos GGUF. No inspecciona tensores para confirmar cada cuantización.
- `immune_local/slm.py`: única pieza del núcleo modificada. Conserva los seis campos anteriores, o acepta el conjunto completo de seis parámetros extra de rendimiento. Rechaza campos parciales, límites inválidos y entradas superiores al presupuesto sin truncarlas. Conserva aislamiento bubblewrap, hash y respuesta estricta.
- `slm_profile.py`: listar perfiles, inspeccionar y configurar un modelo local.
- `lab_slm_profile.py`: mostrar el plan, o solicitar explícitamente una inferencia real benigna.
- `tests/test_master_slm_profiles.py` y `scripts/validar_paso08.sh`: pruebas nuevas y regresión del conector cambiado.

No conecta automáticamente el SLM al motor por lotes del Paso 7. No cambia el AST, las reglas, ClamAV o confianza. Una salida válida sigue siendo una hipótesis sin razonamiento verificado.

## Cómo ejecutar/probar en Ubuntu de tu VM

1. Extrae `immune_maestro_paso08.zip` y mueve la carpeta `immune_maestro_paso08` a `Carpeta personal/proyectos`. Conserva tus carpetas anteriores.
2. Abre Terminal y ejecuta una línea a la vez, sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso08
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso08.sh
python slm_profile.py profiles
python lab_slm_profile.py
```

Espera **23 tests y OK**, después **27 tests y OK**, y una comprobación final **1 test y OK**. El laboratorio sin --run dice **plan_only**: prueba la presentación/configuración, no el modelo. Abre la ruta Informe visual en Firefox con `file://` seguido de la ruta absoluta. No requiere localhost ni otra terminal.

## Comprobar si tienes el modelo y motor en esta VM

WSL y la VM tienen carpetas distintas. No supongas que el motor/modelo instalados en WSL existen aquí. Ejecuta:

```bash
ls -l ~/proyectos/immune-tools/llama.cpp/build/bin/llama-completion
ls -lh ~/proyectos/immune-models/qwen-coder-1.5b-q4.gguf
```

Si alguno dice que no existe, termina primero las pruebas anteriores y comparte esas dos salidas. La inferencia real queda pendiente: no descargar archivos de origen desconocido ni copiar una configuración con rutas de WSL como si fueran de la VM. Puedes copiar desde tu instalación anterior los archivos conocidos con sus bibliotecas, pero sus rutas deben existir en la VM. Esta entrega no incluye llama.cpp ni pesos.

## Ejecución real, solo si los dos archivos existen

El valor SHA esperado predeterminado corresponde al modelo empleado anteriormente en IMMUNE: cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046. Es una referencia de continuidad, no autenticación del publicador. La herramienta no sobrescribe configuraciones anteriores.

```bash
python slm_profile.py inspect
python slm_profile.py configure --profile cpu_small
python lab_slm_profile.py --run --config examples/slm_config.paso08.json
```

No interrumpas solo porque tarde: el auxiliar puede tomar hasta 180 segundos, aparte del hash inicial. Una respuesta aceptada produce **response_validated**, con real_inference_validated true. Esto significa formato/evidencia literal aceptados, no seguridad, precisión ni zero-day demostrado.

Si dice not_validated, comparte result o error. No dar por aprobado el modelo solo por las pruebas unitarias. No hay reintentos automáticos ni reglas activadas.

Para comparar el segundo perfil si el primero está limitado y tu VM tiene memoria suficiente, crea una configuración distinta, sin reemplazar la anterior:

```bash
python slm_profile.py configure --profile cpu_balanced --output examples/slm_config.paso08_balanced.json
python lab_slm_profile.py --run --config examples/slm_config.paso08_balanced.json
```

Puede tardar hasta 300 segundos. Comparar formatos aceptados y tiempos no mide calidad en casos independientes. No es necesario ejecutar ambos perfiles repetidamente si el primero ya da una respuesta válida.

Para rutas distintas, configura `--engine /ruta/absoluta/llama-completion` y `--model /ruta/absoluta/modelo.gguf`. Para otro modelo, `--expected-sha` debe ser la huella que quieras fijar tras verificar procedencia. Calcular su hash local por sí solo no verifica al autor. No uses este paso para recomendar otro modelo sin comparar calidad y licencia.

## Pruebas → análisis de fallos → correcciones

Se ejecutaron 23 pruebas nuevas con GGUF ficticios y motor doblado, más 27 pruebas pertinentes del conector/respuesta anterior y una prueba específica del núcleo sobre hipótesis candidatas: todas aprobadas (51 comprobaciones en total). Se volvió a ejecutar la regresión porque slm.py cambió. No se repitieron las suites completas del núcleo sin cambios. El laboratorio plan_only también se ejecutó.

Las pruebas incluyen metadatos truncados, claves duplicadas, límites desproporcionados, enlaces, huella alterada, privacidad y conservación de configuraciones, CPU sin capas GPU, rechazo de entrada excesiva sin inferencia, JSON inválido y compatibilidad con configuraciones anteriores. No hubo fallos inesperados en las pruebas. Se comprobó también que pedir --run sin --config genera not_validated y salida de error, sin ejecutar ningún modelo. No hay inferencia real ejecutada en el entorno de desarrollo por falta del modelo y motor; tampoco se midieron RAM o temperatura.

## Límites y fallos esperables

- Memoria insuficiente o motor/aislamiento fallidos → error; nunca candidato por el mero hecho de arrancar.
- JSON cortado, contaminado o con evidencia incorrecta → invalid_output; el contrato anterior no se relaja.
- Entrada mayor que el presupuesto → inconclusive, sin inferencia ni truncación del adaptador.
- Los bytes de entrada no equivalen a tokens. No se integró un tokenizador para demostrar que cualquier prompt cabe; el modelo puede fallar o recortar contexto según versión. El CLI no expone un motivo de parada completo y complete true sigue siendo una declaración del modelo.
- La inspección limita metadatos a 16 MiB, 4096 entradas y arrays a 200000 elementos; la huella lee los pesos por bloques. Es una lectura de integridad local, no validación de todos los tensores ni instantánea atómica frente a cambios hostiles. El archivo se vuelve a hashear antes de cada inferencia; esa lectura inicial no está dentro del límite de tiempo del auxiliar.
- El perfil solicita presupuestos; no demuestra que un modelo Q2 sea mejor que Q4 ni que la cuantización extrema mantenga calidad. No se produce una nueva cuantización. La selección/calidad necesita casos y mediciones.
- No se garantiza una PC fría, detección de zero-days, resistencia a root ni soporte en tablets/celulares.

## Fuentes técnicas primarias consultadas

Parámetros de llama-completion: https://github.com/ggml-org/llama.cpp/blob/master/tools/completion/README.md

Estructura y metadatos GGUF: https://github.com/ggml-org/ggml/blob/master/docs/gguf.md

La versión instalada debe aceptar los flags; si no lo hace, se informa error en lugar de ignorarlos.
