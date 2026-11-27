# IMMUNE · Paso40 · Candidata de laboratorio

**Objetivo:** consolidar `IMMUNE-Linux-lab-rc2-step40`, núcleo `0.8.0`, con fuentes congeladas, firmas Ed25519 y un inventario explícito de las ocho brechas. No se declara versión comercial.

## Qué se construye e integración

Se conserva el núcleo, los motores y los supervisores anteriores. La nueva auditoría comprueba todos los archivos fuente inventariados, incluidas extensiones distintas de Python, contra el paquete firmado. Detecta archivos añadidos, modificados o ausentes fuera de exclusiones declaradas. La firma del registro vincula identidad, paquete y brechas. No instala servicios, modifica originales, contacta sitios ni ejecuta modelos o muestras.

| Archivo nuevo | Propósito y funcionamiento |
| --- | --- |
| `lab_candidate40.py` | Entrada sencilla. Sin argumentos muestra el plan; `--run` verifica y guarda JSON/HTML en un directorio privado nuevo. |
| `immune_local/candidate40.py` | Inventario acotado, comprobación criptográfica con los módulos39 y comparación byte a byte. La función de construcción se usó al preparar esta entrega; no sobrescribe una congelación existente. |
| `dist40/candidate.json` y `candidate.sig` | Identidad y brechas, con firma separada. |
| `dist40/source.zip` y `public.der` | Instantánea firmada de fuentes y clave pública de laboratorio. La clave privada temporal no se distribuye. |
| `docs/step40/operator_evidence.json` | Síntesis identificada de tus resultados anteriores; no informes originales autenticados. |
| `docs/step40/blockers.json` | Ocho brechas pendientes o parciales, sin ascenso automático a aprobadas. |
| `docs/step40/CRITERIOS.md` | Evidencia que todavía debe obtenerse antes de evaluar lanzamiento. |
| `tests/test_master_candidate40.py` | Treinta controles, con firmas reales y alteraciones de archivos temporales propios. |
| `VALIDACION_PASO40.json` | Pruebas efectivamente ejecutadas al preparar esta entrega y límites de su alcance. |

El formato interno del ZIP reutiliza el empaquetador39; su etiqueta interna `lab-39.40` pertenece a ese formato. La identidad actual es la de `dist40/candidate.json`. Los registros30 y `dist39` son históricos; no son la congelación vigente40.

## Ejecutar en Linux

Descomprime el ZIP **nuevo**, sin mezclarlo con otra versión, en `~/proyectos/`. No copies un venv ni informes antiguos dentro de las fuentes. Los requisitos son Python3 y `/usr/bin/openssl` con Ed25519, ya utilizados en39. No necesitas Selenium para esta auditoría.

```bash
cd ~/proyectos/immune_maestro_paso40
python3 lab_candidate40.py
python3 -m unittest discover -s tests -p test_master_candidate40.py -v
python3 lab_candidate40.py --run
```

Resultado esperado:

```text
Ran 30 tests ... OK
"status": "candidate_integrity_verified_commercial_blocked"
"source_differences": []
"commercial_release_ready": false
```

`--run` imprime las rutas del informe JSON y HTML. Abre el HTML desde Archivos. Código de salida0 significa integridad de candidata comprobada dentro del alcance; **no aprobación comercial**. Código1 requiere revisar el error y conservar el informe. El modo plan no crea archivos.

## Pruebas y límites

Las treinta pruebas cubren firmas reales, clave sustituida, truncamiento, archivos extra de Python y otros tipos, eliminaciones, enlaces, congelación no sobrescrita, declaración comercial rechazada, brechas ausentes/duplicadas, HTML escapado y recibos48h rechazados por errores, discontinuidades, tiempo insuficiente o fuentes distintas. Las pruebas que construyen recibos son dobles: **no son ejecuciones48h**.

No se ha repetido aquí la pila real de tu VM, ni ARM, Firefox, ClamAV, SLM o los servicios instalados. El fichero de validación distingue desarrollo de resultados históricos aportados por ti. No ejecutes toda la batería histórica para validar únicamente40: algunos ensayos necesitan entorno nativo y otros conservan expectativas de versiones anteriores.

Se excluyen directorios `reports`, `venv`, `.venv`, `__pycache__`, `.git`, `.pytest_cache`, `node_modules`, `build`, `dist`, `dist39`, `dist40`; también `*.local.json`, `MANIFEST.sha256` y archivos auxiliares de editor/control de versiones enumerados en `IGNORED_FILES`. Ningún archivo excluido queda autenticado por esta comparación. Se excluye `dist40` para evitar una referencia circular; sus cuatro artefactos se verifican por separado. No se aceptan artefactos40 adicionales.

La clave pública incluida permite comprobar coherencia criptográfica de la entrega; no autentica a un distribuidor independiente. Quien pueda sustituir el verificador, la clave y los metadatos puede reconstruir todo. Esta auditoría no es protección contra root ni una instantánea atómica frente a cambios concurrentes. Verifica en una carpeta inactiva y conserva una copia original de la descarga.

## Análisis de fallos y correcciones

- **`source_differences` no vacío:** muestra las rutas alteradas o añadidas. No recalcules firmas para ocultarlo. Conserva tu carpeta y extrae una copia nueva en otra ubicación; compara el cambio.
- **Firma, ZIP o clave inválidos:** resultado bloqueado. Usa una copia íntegra de esta entrega; no desactives verificaciones.
- **Permiso denegado en `reports`:** ejecuta sin sudo, en tu carpeta de proyectos. No reutilices una carpeta de informes de root.
- **OpenSSL ausente:** comprueba `openssl version`; instala el paquete `openssl` de Ubuntu si falta. No se sustituye una firma fallida por una huella simple.
- **No se ejecutaron pruebas:** comprueba `pwd` y que existe `tests/test_master_candidate40.py`. `Ran 0 tests` no aprueba40.
- **36D falló:** permanece pendiente; una auditoría40 aprobada no cambia esos resultados.

En desarrollo se corrigió una referencia a evidencia ausente para devolver un error explícito; también se corrigió la ruta del primer comando de pruebas que no había descubierto ningún caso. La ejecución posterior realizó las30 pruebas indicadas. No se cambió el analizador, el supervisor36D ni las políticas de los servicios.

## Después de40: retomar36D sin repetir a ciegas

El último resultado conocido no fue aprobado:25 ciclos,15262.237 segundos y una discontinuidad entre relojes. Su causa y la del ciclo fallido siguen sin verificar. Antes de lanzar otro piloto, recupera **desde Linux**:

```bash
python3 -m json.tool ~/proyectos/immune_maestro_paso36d_r1/reports/scheduled36d-4he5_4hv/cycle-0025/cycle.json
```

Conserva ese informe; no vuelvas a usar el fallo antiguo como evidencia aprobada. Primero revisaremos el detalle de motores/navegador que señale y corregiremos la causa comprobada. Además, revisaremos suspensión/guardado de VM y del host; la discontinuidad es un indicio, no prueba de una causa concreta.

Tras resolverlo: piloto nuevo de al menos300 segundos con dos ciclos, desde la candidata final y con la configuración real externa. Después48 horas programadas usando `--pilot` de **ese** piloto. Los pilotos de versiones previas no sirven porque cambiaron las huellas Python. No se inicia nada largo en40. La carga36D es periódica, no motores continuamente activos durante48 horas; no sustituye validación térmica ni auditoría externa.

Si una corrección modifica las fuentes firmadas, habrá que emitir otra candidata identificada antes del piloto final. No alteres esta congelación y la presentes como la misma entrega.

La revisión opcional de un recibo futuro es solo lectura:

```bash
python3 lab_candidate40.py --run \
  --long-run-report /ruta/al/trabajo/report.json \
  --config /ruta/a/config36.local.json
```

Exige etapa36D correcta, finalización, al menos172800 segundos, cero errores/discontinuidades, huellas Python actuales y configuración coincidente. Solo informa coherencia de campos locales; no comprueba todos los subinformes ni autentica autoría. Mantiene `full_stack_validated=false` y las ocho brechas sin aprobar. Sin configuración el recibo no se acepta; nunca se suman intentos fallidos para completar48h.
