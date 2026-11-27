# Diseño, evidencia y límites

## Clase y método son ámbitos diferentes

inspect_class analiza las expresiones de bases, decoradores y opciones de metaclase como parte del ámbito de definición. Después recorre el cuerpo con una copia de su entorno. Los atributos que se asignan allí no se copian al entorno léxico de los cuerpos de métodos: un nombre desnudo no equivale a self.nombre.

La documentación oficial de Python describe esta distinción en el modelo de ejecución, sección de resolución de nombres: https://docs.python.org/3/reference/executionmodel.html . Los ámbitos de anotaciones tienen reglas especiales que este analizador no resuelve completamente; no se extrapola la implementación a todo Python.

Los valores por defecto de métodos se inspeccionan en el entorno de definición de clase, mientras que sus parámetros y locales se establecen al analizar el cuerpo. Una clase anidada se examina sin heredar atributos de la clase exterior como nombres léxicos. Los métodos pueden ver imports externos conocidos y sus imports locales; un import hecho solo en la clase no se convierte automáticamente en un nombre desnudo del método.

## Recogida de nombres

LocalBindings visita asignaciones e imports del cuerpo actual, pero no baja al cuerpo de funciones, clases ni comprensiones anidadas para reunir sus locales. Esto evita falsas ocultaciones por variables que pertenecen a otro ámbito. Los parámetros y asignaciones propios sí ocultan nombres externos. Un método llamado eval no convierte por su nombre a la llamada desnuda eval en una llamada a sí mismo.

El método puede contener ramas y bucles del Paso 6. method_env se preserva al recorrer una rama que define métodos dentro de una clase. flow_context identifica clase, método, función y flujo de la operación; no demuestra ejecución.

## Qué NO se resuelve

Siempre se añade class_dispatch_not_resolved. Se agregan inheritance_not_resolved, metaclass_options_not_resolved o decorators_not_resolved cuando corresponde. No se instancian objetos, calculan MRO, ejecutan descriptores ni se resuelve self.eval/cls.eval automáticamente. Métodos estáticos o de clase se inspeccionan como texto, sin ejecutar sus decoradores.

Los cuerpos de métodos se visitan aunque no se llamen. execution_confirmed permanece false. Puede haber falsas alarmas, omisiones y resultados parciales. No hay resolución completa de global/nonlocal, cierres complejos, anotaciones, modificaciones del entorno ni procedencia de módulos. Los métodos decorados no tienen análisis completo de expresiones y efectos de sus decoradores; se marca el límite.

## Resultados

El mismo JSON del Paso 6 se mantiene byte por byte. Solo P07 cambia de sin señal/parcial a señal/parcial. Los aciertos de la tabla binaria no aumentan porque los casos parciales quedan excluidos de ella. Las mejoras son del analizador determinista, no del SLM. active_rules_changed false significa ausencia de promoción de reglas de respuesta; el código de análisis sí cambia.

## Pruebas y problemas encontrados

29 pruebas nuevas incluyen método ordinario, async, estático, classmethod, cuerpo de clase, defaults, nombres de parámetros, asignación local, atributos self/cls, imports, clases anidadas, funciones anidadas, bases, metaclases, decoradores de clase, constantes y controles legítimos.

Primera ejecución: 185 tests, un fallo y dos omitidos. test_still_no_class_analysis del Paso 6 esperaba incomplete. Ahora test_class_signal_keeps_dispatch_limit exige review, class_dispatch_not_resolved y execution_confirmed false. Resultado final: 183 aprobados, dos omitidos. No se ocultó el fallo ni se quitaron límites para mejorar métricas.

El baseline del Paso 6 y los bytes del dataset se verificaron intactos. La estructura HTML y su ausencia de scripts se comprobaron automáticamente; no hubo revisión visual de navegador aquí. No hubo inferencia real de SLM ni pruebas con malware.
