# Siguiente actividad — laboratorio benigno en VM Linux

Este paso termina la preparación. No se necesitan más entregas numeradas antes de comenzar la VM. La instalación y configuración concreta de la VM será la siguiente actividad guiada; este documento no afirma que ya exista una VM segura ni que se haya probado aquí.

## Objetivo del primer laboratorio
Reproducir la misma entrega en un Linux invitado limpio, verificar los mecanismos disponibles y conservar diferencias respecto a WSL. La versión actual es para Linux: ejecutar el host Windows con un invitado Linux no equivale a proteger Windows de forma nativa.

## Preparación que comprobaremos juntos
1. Confirmar memoria física del equipo Windows, edición, hipervisor disponible y espacio en disco. Los 7.7 GiB que mostró WSL no prueban cuánta RAM total tiene Windows. Detener el SLM durante la preparación.
2. Crear una VM Linux desde una imagen oficial y preparar Python/venv. Elegir recursos a partir de la memoria realmente disponible; no asignar toda la RAM del host.
3. Transferir el ZIP del Paso 8, crear un usuario de laboratorio y una instantánea de referencia. Desactivar carpetas compartidas, portapapeles y otras integraciones que no se necesiten durante las pruebas; desconectar la red durante las pruebas offline después de instalar dependencias. La configuración del hipervisor requiere comprobación, no basta marcar estas casillas en una lista.
4. No copiar documentos personales, credenciales ni modelos para la primera evaluación. No descargar ni ejecutar malware real. Los fragmentos del lote seguirán tratándose como texto.

## Primera sesión dentro de la VM, una vez instalada
Los comandos siguientes pertenecen a la terminal Linux de la VM, no a PowerShell. El ZIP debe estar en ~/proyectos.

```bash
cd ~/proyectos
python3 -m zipfile -e immune_linux_slm_paso8.zip .
cd immune_linux_slm_paso8
python3 -m venv venv
source venv/bin/activate
python -m unittest discover -s tests -v
python lab_vm_baseline.py
python immune.py --state ./estado_vm init
python immune.py --state ./estado_vm status
```

Extraer solo si esa carpeta no existe. Conservar el resultado de cada comando. No es necesario instalar dependencias de pip para la suite básica. status puede indicar componentes opcionales no disponibles. La ausencia de ClamAV/bubblewrap no impide el análisis AST, pero impide afirmar que esos mecanismos funcionan en esa VM.

## Registro de pruebas

| Prueba | Qué comprobaremos | Evidencia necesaria |
|---|---|---|
| Suite y referencia | Misma entrega, mismos hashes; resultados comparables | Resumen de unittest, omisiones y report.json |
| Análisis estático | Casos sin ejecución; omisiones conocidas siguen visibles | Dos grupos del informe y ausencia de cambios inesperados |
| Aislamiento real | Un proceso benigno no accede a recursos excluidos ni usa red según la configuración | Prueba live de sandbox ejecutada, no skipped; revisión de su alcance |
| Recursos | Duración y memoria suficientes para que el invitado responda | Medición en VM, no tiempos copiados de WSL |
| Reinicio y persistencia | Los informes y estado elegido siguen disponibles | Nueva lectura tras reiniciar el invitado |
| Restauración del laboratorio | Recuperar la instantánea del invitado | Estado esperado del entorno tras la restauración |

El motor ClamAV con EICAR benigno y el SLM se probarán por separado, si están instalados y hay recursos. No ejecutar todos los componentes a la vez durante la primera sesión. Una prueba omitida queda pendiente, no aprobada.

## Comparación con WSL
Comparar file_sha256 y cada grupo: counts_conclusive_only, IDs sin señal, falsas alarmas y cobertura parcial. Los tiempos y environment pueden cambiar. Si cambian las clasificaciones, conservar ambos informes y revisar versión de Python y archivos antes de tocar reglas. Que ambas plataformas repitan errores no convierte esos errores en comportamientos seguros.

## Criterio de cierre del laboratorio
Distinguir tres resultados: reproducibilidad del analizador, funcionamiento de mecanismos concretos y errores de detección pendientes. No mezclar los tres en una etiqueta “antivirus aprobado”. La VM permite comprobar mecanismos con cargas benignas; no demuestra bloqueo de todas las amenazas, aislamiento perfecto ni detección de zero-days.
