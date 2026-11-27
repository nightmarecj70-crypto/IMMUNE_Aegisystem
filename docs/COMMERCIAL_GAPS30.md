# Requisitos para avanzar al lanzamiento comercial

Esta candidata termina el empaquetado de laboratorio del plan; no completa todas las metas comerciales. Ninguna ausencia de señales prueba seguridad.

## independent_benchmark
Evaluación externa ciega pendiente; Paso 27 es una demostración propia.

## real_browser_protection
Vista textual aislada y HTML estático; interceptación de navegación real no implementada ni validada.

## operational_malware_containment
Retener una copia no impide ejecutar el original; falta contención operativa verificable.

## production_service_self_defense
Servicio auditado como plantilla; aislamiento activo con cuenta dedicada pendiente. No resiste root ni señales del mismo UID.

## full_stack_long_run
48 horas de auxiliar sintético; la prueba combinada de motores duró 60.44 segundos.

## arm_mobile_hardware
Linux x86 nativo probado parcialmente; ARM y plataformas móviles requieren implementación y pruebas propias.

## thermal_validation
Temperatura no disponible; no se ha validado consumo térmico del host.

## redistribution_review
Revisión de licencias de dependencias/modelos, procedencia, firma y canal de actualización pendiente.

## Criterios de aceptación siguientes
- Un curador externo prepara casos nuevos y etiquetas separadas; congelar predicciones antes de abrir etiquetas, reportar exclusiones, omisiones y falsas alarmas.
- Integrar navegación y contención de archivos con mecanismos reales; comprobar en VM mediante solicitudes ficticias y archivos benignos que la acción se impide antes de ejecutarse y que puede revertirse.
- Instalar y verificar un servicio con cuenta dedicada, permisos y aislamiento efectivos. Probar únicamente auxiliares propios; declarar el límite de privilegios del administrador.
- Medir carga combinada sostenida, RAM, CPU, errores y sensores disponibles en equipos objetivo. Las mediciones parciales no sustituyen pruebas de la pila completa.
- Ejecutar en hardware ARM y diseñar integración propia para sistemas móviles. Bubblewrap de Linux no acredita portabilidad móvil.
- Revisar materiales redistribuidos, firmar artefactos y comprobar actualizaciones versionadas. Las huellas sin firma no autentican al productor.

Estas actividades requieren desarrollo y evidencia nueva; cambiar una bandera no habilita protección comercial. Las hipótesis del SLM conservan revisión humana, no se convierten automáticamente en reglas ni confianza. Una ejecución breve sin eventos no confirma falso positivo.
