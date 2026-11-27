# Paso35 · evaluación reservada

## Objetivo → qué se construye
Reutilizar el evaluador estático27 sin cambiar el analizador y añadir un protocolo acordado antes de puntuar, predicciones congeladas y recibo de sus huellas. Separar curación, predicción y revelación. No ejecuta muestras, SLM, ClamAV ni navegador. Mide señales AST de revisión, no bloqueo de malware ni eficacia general.

## Archivos
immune_local/external_eval.py: validación de protocolo y recibos; métricas sobre casos concluyentes. lab_external35.py: comandos curate/predict/score. examples/protocol35.json: plantilla a completar. scripts/validar_paso35.sh: pruebas. El resto del núcleo, extensión, memoria y servicios se conserva. No reinstalar servicios ni cambiar registro Firefox para35.

## Cómo ejecutar/probar
Extrae en ~/proyectos/immune_maestro_paso35 y ejecuta:

```bash
cd ~/proyectos/immune_maestro_paso35
bash scripts/validar_paso35.sh
```

Esto comprueba la infraestructura. NO completa una evaluación independiente. Para la parte externa hace falta un curador ajeno al ajuste del analizador. Debe redactar ejemplos benignos de Python y etiquetas review/control/ambiguous, con motivos y procedencia, sin malware real. Puede usar datos de código público no ejecutado con licencia/procedencia documentadas. No llamarlos malware por su etiqueta.

Antes del conjunto reservado, completar examples/protocol35.json con nombre/identidad del curador y conjunto. minimum_scored20 es un valor inicial modificable por acuerdo previo, no un tamaño estadístico suficiente ni umbral de certificación. Definir objetivos/criterios de aceptación externos en un documento separado; esta herramienta no decide eficacia comercial. Usar un conjunto de calibración distinto. Después de predecir no ajustar con casos reservados.

El CURADOR prepara curated.json con este esquema (ejemplo propio ilustrativo, no lote externo):

```json
{"provenance":{"source":"procedencia documentada","author":"curador","independence_declared":true},"cases":[{"id":"R01","text":"def f(x):\n    return eval(x)\n","label":"review","reason":"Entrada variable usada en ejecución dinámica; revisar procedencia."}]}
```

Máximo100 casos, texto hasta8192 bytes cada uno, totalJSON hasta1MiB. Identificadores únicos. El curador usa su equipo/directorio, separado del evaluador:

```bash
python3 lab_external35.py curate --curated curated.json --out custodia35
```

Entrega SOLO custodia35/public.json al evaluador. Conserva answers-private.json y curated.json fuera del equipo evaluador hasta recibir predicciones. No publiques etiquetas en la conversación antes de congelar; si ya se vieron, clasificar lote como conocido y solicitar otro. Declarar independencia true no la prueba.

El EVALUADOR coloca public.json en carpeta de trabajo y ejecuta:

```bash
python3 lab_external35.py predict --public public.json --protocol examples/protocol35.json --out predicciones35
```

Entrega al curador bundle.json y receipt.json ANTES de recibir etiquetas; ambos sin respuestas. El curador conserva copias y registra fecha/hora por su propio canal. La herramienta no envía nada ni autentica esa entrega. No cambies código/protocolo luego de predecir. No ejecutes score con el paquete en otro lugar modificado: freeze incluye fuentesPython.

Después el curador revela answers-private.json. El evaluador puntúa:

```bash
python3 lab_external35.py score --public public.json --answers answers-private.json --bundle predicciones35/bundle.json --receipt predicciones35/receipt.json --out resultado35
```

Comparte resultado35/report.json yHTML, más declaración de procedencia/custodia externa (sin datos privados innecesarios). Las carpetas de salida deben ser nuevas, no se sobrescriben resultados.

## Pruebas reales realizadas
10 pruebas automatizadas aprobadas con fixtures propios. Se rechazan cambios de protocolo/predicciones/etiquetas/recibo. Métricas sin denominador se presentan null, no cero. No hay auditoría ni curador externo verificados. No se repiten48h. Las pruebas no ejecutan muestras.

## Análisis de fallos → correcciones
Protocolo incompatible, código distinto, lote distinto, compromiso de etiquetas alterado o IDs ausentes se rechazan. ambiguous, errores y cobertura parcial quedan excluidos de métricas concluyentes y se publican por caso y fracción excluida. Publicar también review_without_signal y controls_with_signal incluye casos parciales; no esconderlos para mejorar cifras.

Los recibos y hashes locales no prueban anterioridad ni independencia: el mismo usuario puede recrearlos. Curador externo debe custodiar copia antes de revelar. independence_verified permanece false porque esta herramienta no autentica personas/documentos. minimum_scored_met solo indica tamaño mínimo acordado, NO aprobación. No fijamos precisión comercial a partir de10tests de infraestructura.

Paso35 externo sigue pendiente hasta obtener lote/custodia externos. Al descubrir un fallo se publica; corregir en rama de calibración y usar NUEVO reservado para medir la corrección. El AST no acredita zero-days, protección de navegación ni seguridad térmica. comercial_release_ready siemprefalse.
