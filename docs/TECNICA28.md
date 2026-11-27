# Documentación técnica y matriz de evidencia · Paso 28

## Arquitectura e integración
Componentes heredados sin cambios: filtros, AST, SQLite/cachés, conector SLM y auxiliares. lab_* son laboratorios separados, no un demonio de producción. Panel lee informes históricos; no acredita protección actual.
Nuevos package_immune.py y immune_local/package_audit.py verifican huellas de archivos listados y coherencia del registro. Solo lectura; no ejecutan muestras ni instalan dependencias. tests/test_master_package.py valida casos de integridad en temporales propios.

## Metas conservadas y brechas
| Meta | Evidencia/capacidades disponibles | Brechas |
|---|---|---|
| Investigación de vulnerabilidades y disección masiva | Ventanas UTF-8, AST por lotes, proximidad entre operaciones, SLM local bajo demanda y caché de hipótesis | Cortes pierden contexto; cercanía no prueba flujo; calidad SLM sin validar; ningún zero-day confirmado; evolución autónoma no validada |
| Malware, ingeniería social y confianza | EICAR/control, HTML estático, retención/restauración de copias, sandbox benigno con eventos seleccionados y snapshots aprobados con TTL | Sin bloqueo universal/residente, original preservado, navegación activa no implementada en esos flujos, falsas alarmas y omisiones conocidas |
| Localidad, eficiencia y autoprotección | Cachés, carga parcial VM 2/4 GB, 48 horas del auxiliar, no_new_privs/dumpable y filtro x86 nativo | Temperatura no medida, latencia no garantizada, mismo UID puede terminar procesos, root no resistido, servicio solo plantilla, ARM físico y móviles pendientes |

## Evidencia reciente compartida por el operador
Paso 26: completed_48h_in_scope, 172800.0223 segundos, 2881 muestras, 34490 ciclos, cero errores/huecos detectados. RSS final 26.83984375 MiB y crecimiento mediano 1.4629 MiB; recencia guardada y código sin cambios. Alcance AST/filtros/SQLite/LRU/lector de panel, sin SLM/ClamAV/navegación/servidor/temperatura. No excluye todas las fugas. JSON compartido en conversación, no autenticado independientemente ni copiado íntegro al paquete.
Paso 27: 22 pruebas y demo propio de 8 casos; 6 puntuados, tp2/fp1/tn3/fn0. D03 y D07 excluidos; falsa alarma D06. Banco externo ciego pendiente. Mover sus archivos no vuelve independiente el demo.
No sumar cifras antiguas como número vigente de toda la suite. Solo se declaran pruebas realmente ejecutadas para esta entrega.

## Datos y compatibilidad
SQLite conserva metadatos, auditoría y cachés según flujo; caché SLM guarda citas/explicaciones que pueden ser sensibles. Estado e informes privados excluidos del paquete. Instalar/actualizar modelos o bases puede requerir red; análisis local no implica que todo el SO esté desconectado.
Permisos y huellas no resisten procesos del mismo usuario/root. SHA-256 local no es firma digital. Verificador no audita archivos nuevos no listados, autenticidad, dependencias instaladas o eficacia del programa.
CLI core informa 0.8.0. Paso 28 es nombre de entrega, no v1.0 comercial. Entorno de evidencia del operador: Ubuntu/Hyper-V Python3.12 Linux x86-64. No certificar Windows nativo, Android/iOS ni ARM físico. Servicio systemd existente es plantilla, no instalación activa validada.
