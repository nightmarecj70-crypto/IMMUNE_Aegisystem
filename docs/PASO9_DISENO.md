# Capas evolutivas 0.9.0 sobre núcleo Paso 8 (0.8.0)

## Objetivo
Construir una primera capa de observación dinámica controlada y caché local, mientras el Paso 8 se prueba por separado en VM. Se conservan como objetivos los tres pilares: investigación de zero-days, mitigación/recuperación y arquitectura local eficiente. Ningún experimento de esta entrega demuestra cumplimiento universal de esos objetivos.

## Qué se construye y qué falta

| Petición | Implementado | Pendiente |
|---|---|---|
| Clonar contexto y observar syscalls | Contexto ficticio mínimo y efímero, 3 programas benignos fijos, tracer externo | Captura segura de contexto real, aplicaciones arbitrarias y dependencias |
| Aislamiento | Perfil bubblewrap con namespaces, montajes de sistema solo lectura, /work temporal y señuelo ficticio solo lectura | Prueba real en VM; no hay seccomp propio, garantía frente a kernel comprometido ni presupuesto global cgroup |
| Bloquear y aprender | El perfil intenta denegar operaciones concretas del laboratorio; auditoría de intento y resultado | Clasificación de malware general, aprendizaje validado y actuación automática sobre procesos externos |
| Liberar falsos positivos | Aprobación explícita del usuario para origen y huella con TTL; no se promueve automáticamente un resultado de sandbox | Evidencia suficiente para promoción automática sin falsos negativos |
| Caché ligera | Metadatos sin cuerpo de documentos, clave por hash/tipo/origen/analizador, TTL, índice, FIFO | Caché de inferencias SLM, integración continua con navegador y evaluación térmica |
| Menos de 5 ms | Benchmark reproducible, percentiles y máximo observados | Garantía absoluta no ofrecida; planificación del SO, disco y bloqueos varían |

## Arquitectura y archivos, pieza por pieza

### immune_local/result_cache.py
- `policy_key`: huella de la implementación del analizador, filtros y adaptador de caché. Un cambio produce otra clave. El tipo y origen exacto se añaden a la clave de cada revisión. Un resultado HTML depende del origen para resolver formularios; no puede reutilizarse entre sitios.
- `metadata`: elimina las expresiones y guarda códigos, líneas y límites. No conserva el fragmento completo.
- `valid_metadata`: valida estructura, tipos y consistencia. Una fila inválida no equivale a ausencia de amenazas.
- `ResultCache`: una tabla nueva en immunesec.db, con clave primaria compuesta e índice de expiración. Máximo 1000 entradas de hasta 4096 bytes de resultado cada una; el archivo SQLite completo también contiene otras tablas, índices y WAL, por lo que ese límite NO equivale a un límite de 4 MB en disco.
- `get`: consulta indexada sin escritura de LRU. Rechaza entradas expiradas, creadas en el futuro tras un retroceso de reloj, corruptas o de otra clave. Un error de lectura produce un fallo de caché y se recalcula.
- `put`: TTL de 1 a 86400 segundos; elimina expiradas y las más antiguas si supera la capacidad. El valor predeterminado es una hora. Si el resultado supera 4096 bytes se devuelve sin almacenarlo. Un bloqueo de escritura no convierte la muestra en segura.
- Conexión separada con timeout SQLite de 2 ms y objetivo de caché de páginas de 1 MiB. Este timeout es espera de bloqueo, NO límite total de ejecución de una consulta. No altera la conexión del núcleo.
- `review_cached`: snapshots de hasta 12000 bytes, tipos code/html/file. Ejecuta en cada llamada señales rápidas de texto, origen, cambio de huella y firmas locales. Solo reutiliza la parte AST/DOM/metadatos estáticos. Ante alerta conserva decision=review y no suprime la advertencia. No ejecuta ClamAV ni SLM en este comando.
- `approve_snapshot`: aprobación humana HTTPS de origen exacto y hash, de un minuto a 24 horas. No aprueba subdominios ni declara que el dominio sea seguro. Reutiliza la tabla trust del núcleo. No agrega dominios por defecto y no contacta con Pinterest ni otro sitio.

### immune_local/detonation_lab.py
- `PROBE`: código fijo incorporado. Ningún parámetro acepta una ruta a programa externo. Las muestras que analiza el AST siguen siendo datos.
- `build_argv`: strace se inicia fuera del contenedor y escribe en un directorio temporal no montado en el invitado. bubblewrap recibe namespaces explícitos de usuario, PID y red; entorno limpio, capacidades retiradas, /usr y bibliotecas solo lectura, /work y /tmp efímeros. No monta /home, estado SQLite ni carpetas personales.
- El contexto clonado contiene únicamente un programa benigno y un señuelo de texto ficticio. /protected/immune-decoy.txt se monta solo lectura. La escritura permitida se hace en /work. El intento de red utiliza una dirección reservada para documentación dentro del namespace aislado.
- `observations`: interpreta únicamente syscalls de esos tres contratos. Distingue retornos, errores y llamadas incompletas. No es un clasificador genérico de comportamiento.
- `assess`: exige finalización del programa, traza correspondiente y señuelo intacto. EINPROGRESS no se interpreta como bloqueo. Una escritura protegida exitosa se informa como containment_failed. Un control sin infracción observada no añade confianza.
- `observe_benign`: exige autorización, limita a una observación por directorio de estado y audita antes de iniciar. Si falta bubblewrap/strace, falla su sondeo o se agota el tiempo, no hay ejecución alternativa en el host.
- Reutiliza bounded_run del núcleo: 8 segundos por ejecución, prioridad reducida, 384 MiB de espacio virtual por proceso, salida hasta 64 KiB y límite de archivo de 8 MiB heredado. Se leen como máximo 1 MiB de traza. La lectura no es un límite exacto de escritura de strace. No es un presupuesto agregado de memoria de todos los procesos. Los programas fijos no crean árboles arbitrarios de procesos.
- La auditoría conserva observaciones resumidas y hash de traza; la traza bruta y los archivos temporales se eliminan. El resultado no autentica memoria ni demuestra ausencia de evasión. El kernel es compartido con el host Linux del contenedor; por eso se prueba primero dentro de una VM.

### immune_layers.py
CLI optativo: review-cached, approve-snapshot, revoke, cache-status y observe-lab. Aplica harden como el núcleo. Los estados no disponibles/inconclusos devuelven código de salida 2; errores de uso devuelven 1. No modifica el comportamiento de immune.py, sus jobs, ClamAV ni sus políticas. El CLI antiguo sigue anunciando 0.8.0 y el nuevo muestra layers_version=0.9.0.

### lab_cache_benchmark.py
Usa un estado temporal propio; siembra 250 entradas, reabre la conexión, mide 500 lecturas y 30 revisiones con caché, filtros, hashes y auditoría. Informa inicio, primera lectura, p50/p95/p99 y máximo. No incluye arranque de un proceso nuevo ni lectura de archivo en cada revisión. No vacía la caché del SO: no llamarlo prueba de disco frío. No mide temperatura.

### tests/test_evolution_layers.py
40 pruebas adicionales: caducidad, invalidación, FIFO, corrupción, bloqueos, firmas nuevas, separación entre orígenes/tipos, confianza manual, escapes de resultados, timeout y auditoría, exclusión de procesos externos y parsing de evidencia. Una de las 40 es una prueba live optativa con los tres programas benignos. Dobles de procesos prueban contratos; no demuestran aislamiento real.

## Integración y reversión
El ZIP es el proyecto completo en una carpeta nueva. Todos los archivos del Paso 8 salvo README se mantienen byte por byte. El manifiesto y los conjuntos de referencia del Paso 8 siguen válidos. No copies sobre la VM que esté midiendo Paso 8 ni reutilices su estado; comienza con ./estado_capas9. Para volver a la base, ejecuta su copia anterior. No es necesario borrar tablas ni desinstalar nada.

## Pruebas y resultados de esta entrega
Python 3.12.14: 235 pruebas, 232 aprobadas y 3 omitidas. Omisiones: sandbox anterior por sondeo no disponible, ClamAV real opcional y nueva observación live opcional. Se ejecutó además observe-lab control realmente: devolvió unavailable por `NETLINK_ROUTE ... Operation not permitted`. Por tanto, no se afirma que las tres observaciones dinámicas hayan pasado aquí. La VM debe ejecutar esa parte.

Benchmark final: 500 lecturas, 0 fallos de caché, máximo 0.056906 ms; 30 revisiones con caché, máximo 0.177948 ms. Son medidas de esta corrida en este entorno. No prueban la meta en el equipo del usuario ni temperatura. El tiempo de proceso nuevo, la lectura de archivo y la carga del modelo no están incluidos en esas 30 revisiones.

Se comprobaron comandos reales: primera revisión cache_hit=false; segunda true; ambas conservaron decision=review sin lanzar sandbox. Aprobar snapshot ficticio produjo unknown con el mismo contenido; cambiarlo por petición de contraseña produjo review con señales de cambio de contenido y formulario inseguro. La referencia del Paso 8 se volvió a generar con hashes intactos y sus errores conocidos.

## Fallos encontrados y correcciones
- El entorno impidió crear la red aislada. Se conservó unavailable; no se relajó el aislamiento.
- Una invocación de unittest se hizo desde la carpeta superior y no encontró tests. Se corrigió el directorio; la guía usa cd explícito.
- Durante la revisión de implementación se reforzó el tratamiento de JSON escalar en la salida del programa y se evitó que una aprobación suprimiera una alerta del DOM/AST almacenada. Sus pruebas pasaron.
- No hubo fallos en las suites completas ejecutadas sobre el proyecto. Hay mecanismos live pendientes; no se ocultan como éxitos.

## Límites de seguridad y de producto
No se ejecuta un archivo sospechoso real, no se clona una sesión de navegador, no se confirma malware/zero-days, no se elimina automáticamente ni se aprende una regla activa. No hay vigilancia pasiva permanente: las comprobaciones ocurren cuando se presenta un snapshot. La confianza sigue siendo una preferencia humana limitada. Un atacante con permisos de root o control del mismo usuario puede alterar el estado; no hay blindaje del kernel ni firma de base de datos. No se promete ausencia de sobrecalentamiento.

## Referencias técnicas consultadas
- https://github.com/containers/bubblewrap/blob/main/README.md — bubblewrap es una herramienta para construir perfiles, no una política de seguridad completa.
- https://github.com/containers/bubblewrap/blob/main/bwrap.xml — namespaces y montajes.
- https://github.com/strace/strace/blob/master/doc/strace.1.in — observación de syscalls.
- https://www.sqlite.org/wal.html — WAL puede devolver SQLITE_BUSY.
- https://www.sqlite.org/pragma.html — busy_timeout y cache_size.
