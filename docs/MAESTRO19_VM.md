# IMMUNE · Plan maestro · Paso 19

## Objetivo
Ejecutar un banco conjunto de pruebas benignas y conservar los errores de detección. Separar tres resultados distintos: alertar sobre HTML, retener/restaurar una copia EICAR y denegar llamadas conocidas dentro del sandbox.

## Qué se construye y archivos
- `examples/social_cases_step19.json`: ocho HTML ficticios y etiquetas del proyecto. Incluye una omisión y una falsa alarma conocidas; no se modifica el detector para ajustar este lote.
- `immune_local/controlled_bench.py`: valida el lote, calcula recuentos sociales y comprueba coherencia de hashes y evidencia externa. Una declaración `passed` aislada no basta.
- `lab_controlled_bench.py`: coordina los laboratorios reales de los Pasos 16 y 17, sin cambiar sus decisiones. No acepta malware real ni URLs de navegación.
- `tests/test_master_controlled_bench.py` y `scripts/validar_paso19.sh`: pruebas nuevas de contabilidad, integridad, evidencia incompleta y etiquetas.

Los módulos Python anteriores permanecen intactos. El banco llama al adaptador existente de ClamAV y al observador existente del sandbox. No aprende reglas, elimina originales ni aprueba confianza. El HTML se procesa como datos: no se ejecuta JavaScript ni se abren enlaces o formularios.

## Preparar en Ubuntu VM
1. Descarga el ZIP en la VM.
2. Abre Archivos → Descargas → clic derecho al ZIP → Extraer aquí.
3. Mueve `immune_maestro_paso19` a `/home/charls/proyectos`. Dentro deben verse `lab_controlled_bench.py`, `immune_local`, `tests` y `examples`.
4. En Terminal, sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso19
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso19.sh
```

Esperado: `Ran 29 tests` y `OK`. Las pruebas de componentes usan dobles; no se presentan como medición real en el laboratorio.

## Prueba 1 · Solo HTML estático

```bash
python lab_controlled_bench.py
```

Esperado: `static_only`, antivirus y sandbox `not_run`. Ocho casos:
- 3 señales acertadas sobre etiquetas de revisión del proyecto.
- 1 omisión: P04, solicitud ficticia de identificación/tarjeta fuera de las frases soportadas.
- 1 falsa alarma: C03, cita educativa que contiene una solicitud de contraseña.
- 3 controles sin señal.

Las etiquetas indican el escenario ficticio redactado por el proyecto, no fraude acreditado. P04 puede depender del contexto, igual que un trámite real; C02 representa un login legítimo ficticio. Las cifras no son una estimación de eficacia real ni un conjunto independiente.

## Prueba 2 · Banco real con ClamAV y sandbox

```bash
python lab_controlled_bench.py --execute-benign
```

La opción autoriza únicamente las copias de los ejemplos benignos fijos del laboratorio. El comando reutiliza EICAR/control del Paso 16 y las tres muestras del Paso 17. ClamAV realiza cinco análisis en total: puede tardar aproximadamente un minuto o más según el equipo. La terminal imprime qué componente está trabajando. El límite de cinco segundos pertenece a cada auxiliar del sandbox, no a todo el banco.

Si las integraciones reales funcionan, el estado general esperado es **`completed_with_detection_errors`**. Ese estado conserva la omisión y falsa alarma: no significa protección aprobada.

| Componente | Resultado esperado |
| --- | --- |
| social | tp=3, fp=1, tn=3, fn=1 |
| antivirus | `passed_fixed_fixtures`, `measurement: real_clamav` |
| antivirus_metrics | `complete: true` |
| sandbox | `passed_own_fixtures` |
| boundary_metrics | 2 casos observados, 2 denegados, 0 sin puntuar; control validado |
| dataset_file_unchanged | true |

La proporción 2/2 se refiere solo a la escritura ficticia protegida y la conexión de documentación dentro del perfil probado. No incluye el control aritmético como intento bloqueado. `general_malware_block_rate` y `general_malware_detection_rate` permanecen `null`: no se han medido.

EICAR se analiza, retiene y restaura como copia; no se ejecuta. Los originales quedan intactos. Las muestras Python benignas se ejecutan únicamente como copias autorizadas en el perfil conocido.

## Ver el informe
Al terminar se imprimen las rutas de `report.html` y `report.json` dentro de `reports/controlled-bench-master19-...`. Abre Archivos → proyectos → immune_maestro_paso19 → reports → carpeta más reciente → report.html. No necesita localhost. El HTML escapa las salidas y no carga recursos remotos.

La misma carpeta conserva los archivos ficticios del laboratorio en `antivirus` y `sandbox`, además de la base privada y copias retenidas/restauradas del Paso 16. No ejecutes EICAR ni alteres los resultados para obtener un estado aprobado.

## Pruebas reales de esta entrega
- 29 pruebas nuevas aprobadas en el entorno de desarrollo.
- Evaluación HTML real completada: 3/1/3/1.
- Banco real intentado: `not_validated` porque falta ClamAV aquí. El Paso 17 bloqueó las copias antes del sandbox por esa ausencia.
- Dos casos de restricción quedaron sin puntuar; no se declaró una tasa de denegación con evidencia ausente.
- La ejecución de los motores reales para este paquete queda pendiente de tu VM, aunque validaste sus capas por separado.

## Fallos, análisis y correcciones
- `completed_with_detection_errors`: ejecución completa con límites visibles del detector. No ocultar P04/C03 ni cambiar sus etiquetas para mejorar cifras. Corregir el detector requeriría otra tarea y contrastes nuevos.
- `not_validated`: revisar el componente que falló. Motor ausente, bases antiguas, huellas incompatibles, traza incompleta o una llamada que no fue denegada impiden validar el banco.
- Denegación con evidencia incompleta: `denial_ratio_own_fixtures: null` y casos `unscored`. No sustituirlos por controles correctos ni por una tasa de 0%.
- `dataset_file_unchanged: false`: el lote cambió durante el banco; comparación inválida.
- No desactivar AppArmor, seccomp ni el aislamiento de red para forzar el resultado. Si falta una dependencia, utiliza el procedimiento del Paso 5 y conserva el diagnóstico.

Este banco no mide interceptación real en Chrome, navegación externa, ataques desconocidos, temperatura, estabilidad prolongada ni eficacia frente a malware real. Las metas del proyecto se conservan; la medición sirve para decidir qué corregir, no para certificar el producto.
