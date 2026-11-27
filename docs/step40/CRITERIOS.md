# Ocho brechas: criterios para revisión posterior

La siguiente evidencia está **pendiente**, aunque existan demostraciones parciales. No se ha ejecutado esta lista en40. La decisión comercial requiere revisión de alcance, resultados originales y riesgos residuales; ningún número de paso habilita por sí mismo la venta como protección completa.

| Brecha | Evidencia necesaria para reconsiderarla |
| --- | --- |
| Contención operativa | Definir flujo protegido y límites; ensayar carreras, archivos abiertos, copias, caída del vigilante y recuperación reversible con dobles benignos. Demostrar qué accesos quedan efectivamente denegados y los que quedan fuera. |
| Servicio protegido | Auditar IPC, autorización, permisos y separación de cuentas activos; inyectar fallos benignos en un entorno duplicado del broker/ejecutor, comprobar recuperación y trabajos inciertos sin repetición. No prometer resistencia a root. |
| Navegación real | Matriz de Firefox soportado, HTTPS, redirecciones, formularios, descargas y fallos del host nativo; pruebas benignas fuera del servidor fijo, métricas de falsas alarmas y controles positivos. Delimitar navegadores y tipos de solicitud cubiertos. |
| Auditoría independiente | Curador externo, casos reservados, protocolo y etiquetas previos a los resultados, separación verificable, revisión de omisiones y falsos positivos. Seguridad del software e investigación de vulnerabilidades requieren revisión adicional del código. |
| Estabilidad de pila | Diagnosticar los fallos36D, piloto actual y nueva ejecución48h completa sin discontinuidades, con todos los subinformes y recursos observados. Distinguir ciclos periódicos de carga continua y validar recuperación de componentes reales. |
| ARM y móviles | Ejecutar artefactos y motores en ARM64 físico objetivo y registrar rendimiento/ABI/dependencias. Android/iOS necesitan diseño e implementación propios; no se anuncian como soportados por controles x86. |
| Térmica | Sensores fiables del hardware objetivo/host, políticas acordes al fabricante, cargas representativas sostenidas con motores y batería/consumo cuando corresponda. La VM sin sensores no demuestra ausencia de sobrecalentamiento. |
| Distribución segura | Inventario y revisión de licencias de código/modelos/dependencias, procedencia e identidad del firmante, custodia/revocación de claves, canal y actualizador de producción, migraciones reales y recuperación ante interrupción. No equivale a asesoramiento ni certificación legal. |

## Estado de las tres metas

1. Disección masiva: fragmentación, AST y correlación limitada, con SLM local y caché disponibles como prototipos. Correlación por cercanía no prueba flujo de datos, vulnerabilidad ni zero-day.
2. Malware e ingeniería social: integración ClamAV, sandbox y alertas sobre alcance conocido. Persisten diferencias entre alerta, retención de copia y bloqueo operativo; una observación benigna no acredita seguridad ni libera automáticamente una muestra.
3. Eficiencia y autoprotección: mediciones y cuentas separadas parciales. Sin validación móvil/ARM físico ni térmica del host; el resultado sintético48h del Paso26 no valida toda la pila.

Solo se utilizan controles benignos, simulaciones y dobles. La memoria de confianza no debe convertirse en una lista blanca global ni aprobar un dominio por ausencia de señales. Las hipótesis del SLM no se promueven automáticamente a reglas activas.
