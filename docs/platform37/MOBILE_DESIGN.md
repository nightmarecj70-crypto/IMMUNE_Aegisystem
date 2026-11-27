# Diseño móvil del Paso37: contrato, sin aplicación móvil implementada

El núcleo0.8.0 y la ruta Linux de laboratorio no se presentan como una aplicación Android/iOS. No se presupone disponibilidad de bubblewrap, seccomp, daemon, socket del broker ni acceso global a archivos de otras aplicaciones.

| Capa | Linux de laboratorio | Backend móvil actual | Trabajo pendiente |
|---|---|---|---|
| Análisis AST | Dos controles propios y analizador existente | unsupported | Parser local y pruebas de sus límites en el dispositivo |
| Almacenamiento | Store SQLite privado, prueba de reapertura | unsupported | Contenedor de datos propio, permisos, TTL y migraciones |
| IPC | Primitiva socketpair de un proceso | unsupported | Contrato y autenticación ajustados a la plataforma, revisión de permisos |
| Aislamiento/observación | Filtro fijo; bubblewrap opcional anterior | unsupported | Mecanismo permitido por el SO o desactivar la función |
| Motores locales | Escáner/SLM propios del equipo si se solicitan | unsupported | Empaquetado nativo, licencias, RAM, rendimiento y calidad |
| Navegación | No se prueba en37 | unsupported | Integración específica con navegador y permisos verificables |

La interfaz CapabilityPort devuelve capacidades, no un permiso para ejecutar. Una implementación futura debe pasar pruebas propias y declarar un alcance reducido cuando no exista API permitida. No habrá fallback de un aislamiento ausente a ejecutar el contenido directamente. No se aprobará confianza por ausencia de observaciones. SLM bajo demanda y caché local siguen siendo los objetivos; esta entrega no mide consumo térmico ni entrenamiento.

Criterio de salida del Paso37: las herramientas y contratos están implementados; LinuxARM64 físico y móviles permanecen pendientes. Se puede avanzar al38sin cambiar ese estado. Las pruebas de hardware y su alcance deben revisarse antes del cierre comercial40.
