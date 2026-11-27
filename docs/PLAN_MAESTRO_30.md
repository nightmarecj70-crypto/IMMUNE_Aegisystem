# IMMUNE · Plan maestro de 30 pasos

## Las tres metas conservadas como objetivos

1. **Caza de zero-days y disección masiva de código**: ventanas/fragmentación,
   SLM local cuantizado bajo demanda, correlación e hipótesis para revisión.
2. **Blindaje contra malware y gestión de ingeniería social**: prevención,
   análisis local, contención y respuesta, sandbox y memoria de confianza.
3. **Eficiencia extrema, autoprotección y multiplataforma**: ejecución local,
   portabilidad y presupuestos de recursos, reducción de superficie de sabotaje.

Son metas de investigación/desarrollo; no garantías universales actuales.
"Cualquier ataque", "sin sobrecalentamiento" y "proceso imposible de terminar"
no pueden certificarse mediante un conjunto finito de pruebas ni en todo equipo.
Se conservarán los objetivos y se publicará el alcance demostrado por versión.
No se cambiará una métrica o etiqueta para declarar éxito artificialmente.

Este plan continúa el núcleo validado del Paso 9. La nueva numeración se llama
**Plan maestro**, y no borra la historia de las versiones anteriores.
Estado actual: Paso 1 comprobado por el usuario en VM (255 pruebas sin omisiones y EICAR/control aprobados). Paso 2 implementado y probado aquí; repetición en VM pendiente. Pasos 3–30 planificados; no se declaran implementados por existir esta tabla.

## Bloque 1 · Consolidación (1–5)

| Paso | Entrega | Criterio de aceptación |
|---|---|---|
| 1 | Verificador ClamAV EICAR/control e informes | Motor real reconoce EICAR, control no_match, errores explícitos, evidencia persistida. |
| 2 | Auditoría de los 24 casos nuevos | Explicar V05–V08 y controles con señales; preservar resultados antes/después y cobertura parcial. Este lote ya conocido es regresión, no prueba ciega. |
| 3 | Calibración AST | Reducir errores específicos con pruebas de contraste y sin ocultar nuevas omisiones. |
| 4 | Medición sostenida CPU/RAM/temperatura | Registrar percentiles, picos, duración y entorno; temperatura no expuesta en VM se marca no medida. |
| 5 | Instalación reproducible | VM limpia: instalación, diagnóstico, repetición idempotente y reversión. AppArmor específico revisado, sin desactivarlo globalmente. |

## Bloque 2 · Análisis masivo (6–12)

| Paso | Entrega | Criterio de aceptación |
|---|---|---|
| 6 | Fragmentación por estructura y ventanas | Memoria acotada; posiciones originales; no perder ni duplicar hallazgos sin registrar; límites de tamaño y tipos. |
| 7 | Cola de análisis estático por lotes | Cancelación y reanudación, trabajo secuencial, presupuestos de tiempo y archivos; no ejecutar repositorios. |
| 8 | Conector GGUF/llama.cpp optimizado | Comparar calidad, RAM y latencia por modelo/quantización; menor tamaño no implica misma precisión. |
| 9 | Correlación entre fragmentos | Trazabilidad de fuentes/destinos y dependencias; evidencia faltante explícita, sin afirmar zero-day por correlación. |
| 10 | Caché de hipótesis | Clave incluye contenido, modelo, prompt, esquema y versión; caducidad/invalidez comprobadas; hipótesis no son reglas activas. |
| 11 | Carga en repositorios medianos | Repositorios autorizados, versiones fijas, tamaños y resultados completos, sin ejecutar muestras ni instalar sus dependencias. |
| 12 | RAM bajo restricciones | Ensayos con presupuestos: detener/degradar con claridad, no usar swap o GPU de forma oculta en las comparaciones. |

## Bloque 3 · Sandbox y respuesta (13–20)

| Paso | Entrega | Criterio de aceptación |
|---|---|---|
| 13 | Contexto aislado ampliado | Primero programas benignos autorizados; montajes, red, permisos, hijos y recuperación. Clonar contextos arbitrarios sigue condicionado a soporte y aislamiento comprobado. |
| 14 | Monitor de llamadas del sistema | Operaciones y resultados atribuibles al proceso correcto, límites y pérdidas de traza explícitas. |
| 15 | Alertas con continuación controlada | Explicar qué se sabe; verificar aislamiento efectivo antes de ofrecer continuar dentro de él. |
| 16 | Integración ClamAV/respuesta | Autorización, identidad de bytes y acción, cuarentena recuperable, fallos de disco/concurrencia, control de falsos positivos. Borrado permanente requiere confirmación explícita. |
| 17 | Ventana de observación de cinco segundos | Medir señales, ausencia de señales, timeout y desconocido por separado. Sin actividad observada NO libera ni añade confianza automáticamente. |
| 18 | Confianza persistente | Origen exacto, huella, caducidad y revocación; una aprobación no anula señales nuevas. |
| 19 | Ataques simulados benignos | Denominadores completos, controles legítimos, omisiones y falsos positivos, sin malware real. |
| 20 | Autoprotección | Modelo de amenazas por privilegios; separación de usuarios, permisos y servicio; auditoría de intentos. No prometer resistencia a root/kernel. |

**Decisión de ingeniería necesaria para el Paso 17:** no es posible inferir
que una muestra sea benigna porque cinco segundos de observación sean silenciosos.
Esa regla podría aprobar un programa que espere seis segundos. La meta de reducir
falsos positivos permanece, pero el resultado silencioso será no concluyente;
la continuación requerirá una política independiente y explícita. Se documenta
esta discrepancia con el mecanismo propuesto, en lugar de ocultarla.

Bubblewrap comparte el kernel de Linux: no equivale a una VM ni proporciona
por sí solo una barrera contra cualquier escape. No se ejecutará malware real.

## Bloque 4 · Portabilidad y gama baja (21–26)

| Paso | Entrega | Criterio de aceptación |
|---|---|---|
| 21 | Compatibilidad ARM/x86 | Matriz real de SO/arquitectura/versiones. ARM Linux no equivale automáticamente a Android o iOS. |
| 22 | CLI/panel local ligero | Acceso autenticado, manejo de errores y estados reales, pruebas de uso; no animar bloqueos inexistentes. |
| 23 | SQLite en almacenamiento lento | Contención de escrituras, busy/disk-full, integridad y recuperación; medir en medio descrito. |
| 24 | Entornos 2–4 GB | Presupuesto y capacidad degradada explícitos; puede impedir SLM si no cabe. |
| 25 | Limpieza LRU | Cota de tamaño, caducidad, desempates y fallos; medir costo de escribir accesos frente al FIFO actual. |
| 26 | Estabilidad 48 horas | Corrida real de 48 h con tendencias RSS, disco, CPU, errores y reinicios; no sustituirla por un bucle acelerado. |

La navegación continua, la batería y la temperatura necesitan equipos reales.
Las restricciones de aplicaciones en móviles requieren diseño específico,
permisos de plataforma y validación separada; no se anuncian por compilar ARM.

## Bloque 5 · Validación y lanzamiento (27–30)

| Paso | Entrega | Criterio de aceptación |
|---|---|---|
| 27 | Banco ciego independiente | Autores/procedencia externos al ajuste, etiquetas revisadas, conjunto sellado y reporte completo. Nosotros no podemos declarar independientes nuestros propios ejemplos. |
| 28 | Documentación y empaquetado | Inventario de dependencias/licencias, privacidad, instalación, actualización y recuperación; cumplimiento sujeto a revisión competente y mercado concreto. |
| 29 | Ensayo integral | Navegación y amenazas simuladas autorizadas, análisis masivo y recursos, regresiones y errores completos. |
| 30 | Release Candidate | Congelar hashes/versiones, incidencias conocidas, actualizaciones verificables, alcance comercial y criterios cumplidos. RC es candidato, no certificación automática. |

## Ciclo y cuatro resultados de producto

Cada paso entrega: objetivo → código/archivos → comandos → pruebas → fallos →
correcciones → límites. Las comparaciones usan una base congelada. Si falla un
criterio, se corrige o queda pendiente; no se avanza con una garantía inventada.

- **Protección:** qué operación se evitó realmente y bajo qué condiciones.
- **Precisión:** TP/FP/TN/FN, cobertura parcial y casos no evaluados, con etiquetas justificadas.
- **Facilidad:** tiempo de instalación, errores, tareas completadas y alertas repetidas.
- **Ventaja:** comparación con la misma carga/base, calidad, recursos y coste.

## Coste y operación local

Prioridad a biblioteca estándar, SQLite, herramientas abiertas y equipo existente.
Cualquier coste se discutirá en pesos mexicanos antes de contratar servicios.
No se suben muestras ni se requiere inferencia en la nube. Descargar modelos,
paquetes y bases oficiales es una actividad de aprovisionamiento con internet,
separada de la ejecución local del análisis.
