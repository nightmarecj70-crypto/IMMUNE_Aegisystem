# IMMUNE: arquitectura de los Pasos 31–40

## Base y objetivos
Base congelada IMMUNE-Linux-lab-rc1, núcleo 0.8.0. No alterar esa carpeta. Esta rama añade componentes y no convierte hipótesis en reglas ni ausencia de eventos en seguridad. Los ocho requisitos comerciales continúan abiertos hasta superar sus criterios con evidencia nueva.

## Modelo de amenaza y límites
Primero controlar solicitudes que pasan por IMMUNE; después ampliar a un alcance Linux documentado. Defender frente a entrada no confiable y procesos de usuario externos con separación de privilegios. No prometer resistencia a administrador root, kernel comprometido o cobertura universal. La cuenta del operador no debe poseer código del servicio. El SLM no recibe privilegios para bloquear, borrar o aprobar contenido. Ningún ensayo utiliza malware real ni destrucción real.

## Contratos y separación
- Ingestor: snapshot acotado, identificador y SHA-256; nunca confundir ruta cambiante con bytes revisados.
- Policy broker: decisión durable con estado, identidad de contenido, versión de política, motivo, caducidad y aprobación del operador cuando corresponda.
- Analizadores: AST/ClamAV/SLM devuelven observaciones; no ejecutan ni autorizan por sí solos. La cola admite backpressure y estados unavailable.
- Ejecutor: toma solicitud reclamada una sola vez, aplica aislamiento antes de iniciar y entrega salida como datos no confiables. Si falta aislamiento, no ejecuta.
- Almacén: SQLite privado, cuota, retención reversible y eventos. El núcleo de decisión no depende de confianza de dominio global.
- Servicio/IPC: cuenta dedicada, identificación de pares mediante credenciales locales, protocolo acotado y controles de acceso. UI de usuario sin privilegios; supervisor mínimo separado.
- Integraciones: adaptadores de navegador y eventos Linux; las capacidades dependen de plataforma y se detectan explícitamente.

## Paso 31 — Contención reversible del flujo propio
Construir puerta durable para solicitudes, snapshots y envío único; denegar envío antes de aprobación y recuperar bytes sin liberar automáticamente. Base entregada en active_flow.py. Estados held → approved → dispatching → completed/failed; revocar vuelve a held solo antes de consumir. No reintentar dispatching tras caída sin reconciliación humana. Matched/unavailable no aprobables en esta base. No_match requiere decisión explícita.

Aceptación inicial: bloqueo real de llamada al ejecutor, bytes iguales a los revisados, persistencia al reabrir, cuota, revocación, fallo de ejecutor, corrupción y doble envío. Base: dobles y un control fijo benigno. Pendiente antes de uso general: bitácora por transición, política/caducidad de permisos, reconciliación, toma de snapshots por descriptor y conexión al sandbox del Paso 14 bajo privilegios separados.

## Paso 32 — Servicio de producción y executor aislado
Separar UI, broker y workers. Instalar cuenta dedicada y código propiedad del administrador sin permitir escritura al usuario. Servicio systemd con restricciones compatibles: NoNewPrivileges, ProtectSystem, permisos privados, capacidades mínimas y reinicios acotados. Bubblewrap, seccomp, cgroups y AppArmor se verifican en ejecución; no desactivar controles globalmente.

Artefactos: unidad instalable, contrato IPC, adaptador sandbox y pruebas de permisos. Aceptación: cuenta incorrecta no cambia decisiones, restricciones activas comprobadas con auxiliares propios, caída de worker no mata broker, aislamiento ausente impide iniciar. Root queda fuera de la garantía. Depends:31.

## Paso 33 — Interceptación Linux de alcance explícito
Evaluar fanotify de permisos para archivos vigilados mediante un auxiliar mínimo separado del SLM. Un watcher de notificaciones por sí solo no bloquea antes de ejecutar. Cubrir aperturas/direct exec y definir el tratamiento de scripts interpretados y copias: FAN_OPEN_EXEC_PERM solo no basta para todos ellos. Manejar colas, expiración de decisiones, caída de analizador, montajes, formatos y descriptores sin bloquear el escritorio indefinidamente.

Artefactos: adaptador de eventos/permisos, mapa de cobertura y política de degradación por directorio protegido. Aceptación: operación ficticia pendiente no llega al consumidor, original intacto, error/cola llena reportados, recuperación verificada; medir falsos bloqueos y latencia. No bloquear todo el equipo por defecto. Depends:31–32.

## Paso 34 — Navegación real y memoria contextual
Extensión de navegador y host local por IPC. Definir eventos soportados: navegación, descarga y formulario; elegir navegador/versiones objetivo y sus APIs tras verificar documentación. Preservar privacidad, no enviar contenido a nube. Confianza por contenido/origen/política con TTL; una aprobación de Pinterest no exonera todas sus páginas. Redirecciones, cambios y formularios sensibles se revisan de nuevo.

Artefactos: extensión mínima, host, UI y flujo de cancelación. Aceptación: servidor ficticio local registra que formulario/descarga bloqueados no se enviaron, continuación limitada en aislamiento, sin escape por redirección ensayada, exclusiones publicadas. No interceptar TLS con certificados propios por defecto. Depends:32; puede desarrollarse aparte de33.

## Paso 35 — Evaluación externa y calibración
Congelar versión y predicciones antes de revelar etiquetas de curador ajeno al desarrollo. Separar conjuntos de calibración y prueba; admitir ambiguous y partial. Medir precisión, recall de señales, falsas alarmas, exclusiones y cobertura por mecanismo; no llamar tasa de bloqueo a una señal AST.

Artefactos: protocolo predefinido, banco separado, informe por caso y procedencia. Aceptación: curación externa comprobable, ningún ajuste usando el conjunto reservado, fallos publicados y umbrales acordados antes de medir. Una pequeña demo no basta. Depends:31–34; evaluación puede empezar con módulos congelados.

## Paso 36 — Estabilidad de pila completa
Cargas benignas combinadas y acotadas de navegador local, AST, ClamAV, SLM, broker, sandbox y SQLite. Ejecutar pruebas cortas primero y después 48 horas con código congelado, latidos, contabilidad de trabajos, latencias, errores, procesos, descriptores, RAM y almacenamiento. No repetir las48h antiguas como si incluyeran motores.

Aceptación: finalización registrada, recuperación tras fallos inyectados propios, límites efectivos, colas acotadas y tendencias dentro de criterios predefinidos. Una caída no se oculta; pruebas interrumpidas se clasifican. Depends:32–35.

## Paso 37 — ARM y diseño móvil
Probar en hardware Linux ARM64 y x86-64 real con motores nativos. Interfaces de plataforma para sandbox, IPC, almacenamiento y observación. Android e iOS requieren diseño propio según capacidades y permisos; no asumir que el daemon/bubblewrap Linux funcionará. Sin API disponible, declarar función unsupported.

Artefactos: matriz de capacidades, builds y pruebas hardware. Aceptación: mismas pruebas relevantes en hardware objetivo y mediciones; simulación ARM no sustituye hardware. La primera entrega móvil puede tener un alcance menor, declarado. Depends:32; alimenta36/38.

## Paso 38 — Recursos y validación térmica
Equipos objetivo de2/4GB; presupuestos por proceso y sistema, concurrencia limitada, SLM bajo demanda, cooldown y presión de memoria. Medir sensores del host real cuando la VM no expone temperatura, registrar disponibilidad y referencia en reposo. No confundir temperatura del invitado con CPU física.

Artefactos: recolector, política de recursos y reporte por dispositivo. Aceptación: medición sostenida con condiciones documentadas, latencia y fallos sin saturación acordada. No garantizar <5ms universal; reportar percentiles y máximos. Depends:36–37.

## Paso 39 — Construcción y actualización firmadas
Inventario de dependencias/modelos y revisión de permisos de redistribución; claves privadas fuera del repositorio/ZIP. Firmar artefactos y metadatos de versión, verificar antes de instalar; antirollback, rotación/revocación, instalación atómica y restauración de versión compatible con esquema SQLite. Actualización importada localmente mantiene operación soberana.

Aceptación: paquete alterado, firma incorrecta, versión vieja y actualización truncada rechazados; clave de laboratorio no se presenta como identidad comercial. Revisión de licencias requiere evidencia propia, no una bandera. Depends:35–38.

## Paso 40 — Auditoría final y decisión de lanzamiento
Auditoría externa del IPC, privilegios, parser, contención, sandbox, actualizador y UI. Congelar alcance por plataforma, documentación y evidencias. Puertas independientes para ocho brechas: passed/partial/pending respaldadas, nunca sumar pasos para inferir preparación.

Aceptación: hallazgos críticos resueltos y verificados, brechas y exclusiones visibles, artefactos firmados, pruebas externas y operativas aprobadas dentro del alcance comercial declarado. Si falta evidencia, entregar candidata y conservar commercial_release_ready=false. El calendario depende de resultados; diez pasos no garantizan lanzamiento.

## Referencias técnicas consultadas
- https://man7.org/linux/man-pages/man7/fanotify.7.html : permisos, cola y alcance de fanotify.
- https://github.com/systemd/systemd/blob/main/man/systemd.exec.xml : aislamiento y NoNewPrivileges.
Documentación actual debe contrastarse con versiones instaladas antes de instalar servicios.
