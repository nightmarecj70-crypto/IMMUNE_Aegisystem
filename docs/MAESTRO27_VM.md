# IMMUNE · Plan maestro · Paso 27

## Objetivo
Preparar un banco separado de etiquetas para evaluar señales del AST Python congelado. El mecanismo está implementado; la evaluación independiente permanece pendiente hasta que un curador ajeno al desarrollo aporte casos y documente su revisión. No evaluar malware real ni ejecutar las muestras.

## Qué se construye
`immune_local/blind_bench.py`: valida el lote, separa texto de etiquetas, genera un compromiso SHA-256 con sal aleatoria, congela huellas del código, registra predicciones y compara tras revelar las etiquetas.
`lab_blind.py`: CLI con prepare, predict y score. predict arranca un auxiliar propio con límite virtual de 512 MiB, 30 segundos CPU y 60 segundos de espera. Son límites solicitados del proceso, no mediciones de RAM ni garantía de protección.
`tests/test_master_blind.py`: comprobaciones del protocolo, incluyendo CLI real. `scripts/validar_paso27.sh`: pruebas nuevas. `scripts/demo_paso27.sh`: demostración conocida. `examples/blind_demo_v1.json`: ejemplos benignos propios, NO banco independiente.
El núcleo anterior no cambia. Este paso no usa SLM, ClamAV, navegación ni sandbox. Las cadenas Python solo pasan por el AST.

## Archivos e instalación · Ubuntu dentro de la VM
Extrae el ZIP en ~/proyectos, conservando la carpeta anterior y la evidencia de las 48 horas.
```bash
cd ~/proyectos/immune_maestro_paso27
python3 -m venv venv
source venv/bin/activate
bash scripts/validar_paso27.sh
bash scripts/demo_paso27.sh
```
El último comando imprime la ruta de report.html. Ábrelo desde Archivos o Firefox. Cada demostración crea un directorio distinto y no sobrescribe informes. No ejecutes estas órdenes en PowerShell ni con sudo.

## Pruebas ejecutadas y resultado conocido
22 pruebas pasaron en desarrollo. CLI prepare→predict→score ejecutada con casos benignos. Demostración de 8 casos: 6 puntuados, tp=2, fp=1, tn=3, fn=0; D03 ambiguo y D07 parcial excluidos de esas métricas, pero presentes en el informe completo. D06 es la falsa alarma conocida por shell=True. D07 conserva su señal aunque la cobertura sea parcial. No son porcentajes de eficacia antivirus.
Las suites anteriores no se repiten: ningún archivo Python previo se modifica. No se repite la prueba de 48 horas.

## Evaluación externa: personas y funciones
1. Curador externo: persona que no haya escrito, calibrado ni visto los casos de desarrollo. Selecciona ejemplos legales y benignos, pequeños, diversos y ajenos a los lotes conocidos. Debe poder explicar cada etiqueta. Puede usar fragmentos de repositorios de código abierto sin secretos y documentar URL, versión/commit, licencia y autoría en un registro aparte. No utilizar archivos ejecutables ni malware.
2. Etiquetas: review significa operación que merece revisión, control significa ausencia esperada de señal en este ejemplo, ambiguous significa que falta contexto. Estas etiquetas NO significan vulnerable, seguro o malware. Otro revisor externo debe revisar desacuerdos antes de congelar el lote. No elegir las etiquetas para que coincidan con la salida de IMMUNE.
3. Formato del curador: copiar la estructura de examples/blind_demo_v1.json a un archivo externo nuevo. Cambiar provenance.source, provenance.author y los casos. Cada caso tiene id neutral (ej. Q001), text, label y reason. independence_declared=true es solo declaración, no prueba. Registrar por separado fuentes, criterios, revisión y desconocimiento previo. No usar IDs que revelen categorías ni comentarios añadidos con respuestas.
4. Límites: 1–100 casos, texto UTF-8 de 1–8192 bytes por caso; archivos JSON hasta 1 MiB; IDs únicos alfanuméricos con guion/guion bajo, hasta 40 caracteres. No añadir campos desconocidos. reason hasta 500 caracteres. No cortar ejemplos para alterar el significado.

## Ejecución externa paso a paso
El CURADOR, en su propia copia/terminal, prepara el lote:
```bash
python3 lab_blind.py prepare --curated lote_externo.json --out lote_sellado
```
Conserva lote_externo.json y lote_sellado/answers.private.json en su entorno. Entrega SOLO lote_sellado/public.json al evaluador, junto con el registro de procedencia sin etiquetas. El archivo público contiene textos, procedencia y compromiso de respuestas, sin etiquetas ni motivos. Guarda su SHA-256 en un registro externo fechado antes de evaluar. La sal impide adivinar fácilmente etiquetas a partir del compromiso, pero no constituye autenticación.

El EVALUADOR coloca public.json en la carpeta del Paso 27 y ejecuta:
```bash
python3 lab_blind.py predict --public public.json --out predicciones_externas
```
No entregar al evaluador el original curado ni answers.private.json antes de este comando. No ajustar el analizador, repetir hasta obtener mejores resultados ni seleccionar solo resultados favorables. Guarda predicciones_externas/predictions.json y comparte su huella con el curador antes de revelar etiquetas:
```bash
sha256sum public.json predicciones_externas/predictions.json
```
Las huellas del código se registran en las predicciones. El control score requiere el mismo código sin cambios. Congelar no impide sabotaje por el mismo usuario: para una prueba ciega real, separación organizativa y custodia externa son necesarias. No afirmamos que el programa pueda demostrar que nadie leyó etiquetas.

Después de guardar y entregar las predicciones, el curador revela answers.private.json. Colócalo junto a public.json y ejecuta:
```bash
python3 lab_blind.py score --public public.json --answers answers.private.json --predictions predicciones_externas/predictions.json --out resultados_externos
```
Resultado: resultados_externos/report.json y report.html. Conserva lote público, respuestas, predicciones, código congelado y registro externo. Las carpetas de salida deben ser nuevas; si ya contienen los archivos, usa otro nombre sin borrar evidencia. La comparación verifica el compromiso, IDs, textos y huellas de código; no autentica personas ni informes manipulados.

## Cómo leer resultados
scored es el denominador efectivo; total incluye todo el lote. counts_conclusive_only excluye casos ambiguos, errores y cobertura parcial. excluded enumera los excluidos. details conserva TODOS los casos, motivos, señales y límites. review_without_signal registra omisiones de señal incluso parciales; controls_with_signal registra controles con alerta incluso parciales. Una señal no demuestra vulnerabilidad ni bloqueo; ausencia de señal no demuestra seguridad.
independence_verified y blindness_verified permanecen false: la herramienta no puede verificar esos hechos. Una evaluación puede documentarse externamente como independiente, pero requiere evidencia humana/organizativa, no cambiar esos indicadores. Separa demostración y lote externo; si revelas un caso para corregir el analizador, ese caso queda convertido en regresión conocida y ya no sirve como nueva prueba ciega.

## Análisis de fallos y correcciones
Durante desarrollo se detectó una llamada incorrecta al lector existente: se pasó un límite adicional no admitido. Se corrigió sin modificar el lector y se conserva su límite de 1 MiB. También se corrigió la ruta de escritura de archivos nuevos antes de ejecutar pruebas: una primera invocación no creó los archivos ni ejecutó pruebas; no se contó como éxito.
El protocolo rechaza etiquetas cambiadas, muestras cambiadas, huellas de código distintas, IDs repetidos, casos faltantes, límites ocultados, estados incompatibles y JSON con claves duplicadas. No sobrescribe evidencia. Un caso fallido sigue como error/excluido; nunca pasa a control correcto. Timeout o fallo del auxiliar bloquea predicciones completas y exige investigar antes de repetir.
El banco externo todavía no se ha ejecutado ni validado. Esta entrega implementa el mecanismo del Paso 27, no certifica protección comercial ni cumple por sí sola todas las metas de IMMUNE.
