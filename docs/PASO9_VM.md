# Paso 9 — guía incremental dentro de una VM Linux

## 0. Mantener la base de comparación
Termina la referencia del Paso 8 en su carpeta original. Estas capas usan otra carpeta y otro estado. La VM debe estar instalada; si todavía no existe, primero necesitamos los datos de Windows/RAM solicitados anteriormente. Esta guía no afirma que tu VM esté preparada.

Usa programas ficticios de esta entrega. No ejecutes malware ni archivos sospechosos descargados. Crea una instantánea del invitado antes de instalar herramientas. Durante la instalación necesitarás red; después desconéctala desde el hipervisor para estas pruebas locales.

## 1. Preparar dependencias en la terminal Ubuntu de la VM

```bash
sudo apt update
sudo apt install python3 python3-venv bubblewrap strace
```

La contraseña es la del usuario Linux creado en la VM. No necesitas instalar el modelo ni ClamAV para estas capas. No ejecutes IMMUNE con sudo. Si el sistema no permite user namespaces o ptrace, comparte el error; no desactives protecciones a ciegas.

## 2. Colocar el ZIP y activar entorno
Copia immune_linux_slm_paso9.zip a ~/proyectos dentro del invitado. No es la carpeta de WSL. Utiliza el mecanismo de transferencia que hayamos preparado para la VM y retira la compartición cuando termine.

Si aún no existe la carpeta Paso 9:

```bash
cd ~/proyectos
python3 -m zipfile -e immune_linux_slm_paso9.zip .
cd immune_linux_slm_paso9
python3 -m venv venv
source venv/bin/activate
pwd
```

Si ya estaba extraída, comienza por cd ~/proyectos/immune_linux_slm_paso9 y activa su venv. No se requieren paquetes de pip. La ruta de pwd debe terminar en immune_linux_slm_paso9.

## 3. Pruebas de contratos y referencia original

```bash
python -m unittest discover -s tests -v
python lab_vm_baseline.py
```

Esperamos 235 pruebas y OK, con omisiones explícitas de funciones opcionales. Esto todavía no verifica las nuevas pruebas dinámicas. El informe de referencia debe conservar los resultados conocidos del Paso 8 (6/10 review señalados en el lote nuevo y 3 controles alertados).

## 4. Probar reutilización sin ocultar alertas

```bash
python immune_layers.py --state ./estado_capas9 review-cached examples/code_sample.txt
python immune_layers.py --state ./estado_capas9 review-cached examples/code_sample.txt
python immune_layers.py --state ./estado_capas9 cache-status
```

Con estado nuevo: primero cache_hit=false y después true. Ambos conservan decision=review. sandbox.status=not_run. Si ya usaste esta entrada puede dar true desde la primera llamada; no es fallo. No se ejecuta el fragmento.

## 5. Aprobar un snapshot ficticio y detectar su cambio
Estos comandos NO visitan una página ni envían información. El dominio .invalid es ficticio.

```bash
python immune_layers.py --state ./estado_capas9 approve-snapshot https://portal.example.invalid examples/trust_control.html --hours 1 --confirm
python immune_layers.py --state ./estado_capas9 review-cached examples/trust_control.html --kind html --url https://portal.example.invalid
python immune_layers.py --state ./estado_capas9 review-cached examples/trust_changed.html --kind html --url https://portal.example.invalid
python immune_layers.py --state ./estado_capas9 revoke https://portal.example.invalid
```

La aprobación lleva hash y caduca. El control debería dar unknown, no safe. El contenido cambiado debe dar review, approved_content_changed y señales de solicitud de contraseña/formulario. Revocar elimina esa aprobación. El mismo mecanismo puede representar Pinterest si el operador aprueba un snapshot, pero no verifica reputación en internet ni declara confiable todo el dominio.

## 6. Medir caché

```bash
python lab_cache_benchmark.py
```

Abre report.html de la carpeta reports/cache-... usando el explorador de archivos de la VM y su navegador. No uses explorer.exe dentro de Linux nativo; ese comando era para WSL. Guarda report.json.

Revisa query_misses=0, warm_lookup y warm_review_including_filters_hashes_audit. Si algún máximo supera 5 ms, el informe debe decirlo: es una meta de rendimiento no alcanzada para esas mediciones, no algo que se deba ocultar. No mide temperatura ni rendimiento de navegación continua.

## 7. Ejecutar tres observaciones reales, una a una
Solo en la VM preparada, sin ejecutar otras cargas de laboratorio al mismo tiempo:

```bash
python immune_layers.py --state ./estado_capas9 observe-lab control --execute-benign
python immune_layers.py --state ./estado_capas9 observe-lab write_denied --execute-benign
python immune_layers.py --state ./estado_capas9 observe-lab network_denied --execute-benign
```

| Prueba | Resultado requerido | Qué acredita |
|---|---|---|
| control | control_observed | Escritura ficticia en área temporal observada en traza |
| write_denied | policy_denial_observed y original_intact=true | Error esperado al intentar escribir señuelo solo lectura |
| network_denied | policy_denial_observed | Error de red esperado visto en syscall del programa benigno |

En todas: trust_auto_added=false, malware_confirmed=false y zero_day_confirmed=false. No son pruebas de malware ni de descubrimiento de vulnerabilidades. Si dice unavailable, inconclusive o containment_failed, guarda la salida y detén esa etapa: no la cuentes como aprobada ni repitas fuera del aislamiento. No reemplaces estas órdenes por la ejecución del programa directamente en el host.

Después de esos resultados, prueba la integración live automatizada:

```bash
IMMUNE_TEST_OBSERVATION=1 python -m unittest discover -s tests -p test_evolution_layers.py -v
```

Son 40 pruebas nuevas. La observación optativa se ejecuta en vez de omitirse; si falta aislamiento debe fallar de forma visible. No habilita la prueba opcional de ClamAV del núcleo.

## 8. Evidencia y cierre
Guarda el resumen de suite, report.json del benchmark y las tres salidas JSON dinámicas. La auditoría se conserva en estado_capas9/immunesec.db, tabla events; no contiene los cuerpos completos de snapshots ni la traza bruta. El programa no crea reglas de malware a partir de estas tres pruebas.

Si todos los contratos se cumplen podemos evaluar más escenarios benignos. La siguiente mejora de análisis debe medirse contra los errores conocidos. Para volver al Paso 8, abre su carpeta y su entorno; no necesitas borrar esta entrega.
