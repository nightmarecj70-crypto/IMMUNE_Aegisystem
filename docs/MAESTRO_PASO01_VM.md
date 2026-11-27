# Objetivo: validar ClamAV real en la VM Ubuntu

Trabaja dentro de Ubuntu de Hyper-V, no en WSL ni PowerShell. Dos muestras
benignas fijas, nunca malware real. Conserva `immune_linux_slm_paso9` intacto.

## 1. Extraer y localizar

1. Descarga `immune_maestro_paso01.zip` en el navegador dentro de Ubuntu.
2. Abre **Archivos → Descargas**, clic derecho al ZIP → **Extraer aquí**.
3. Localiza la carpeta `immune_maestro_paso01` que contiene `immune.py`,
   `lab_clamav_validation.py` y `tests`. Si hay dos carpetas anidadas, usa la interior.
4. Mueve esa carpeta a **Carpeta personal → proyectos**.
5. Abre la terminal con Ctrl+Alt+T:

```bash
cd ~/proyectos/immune_maestro_paso01
pwd
ls lab_clamav_validation.py tests/test_master_clamav_validation.py
```

Si no existen esos archivos, corrige la ubicación antes de continuar.
No copies estados SQLite ni sobreescribas instalaciones anteriores.

## 2. Crear entorno virtual

```bash
python3 -m venv venv
source venv/bin/activate
python --version
```

Si falta `ensurepip` o soporte venv:

```bash
sudo apt update
sudo apt install python3-venv
python3 -m venv venv
source venv/bin/activate
```

No hace falta pip: el proyecto usa la biblioteca estándar de Python 3.10+.

## 3. Verificar ClamAV

```bash
/usr/bin/clamscan --version
```

Solo si no existe, con internet disponible:

```bash
sudo apt update
sudo apt install clamav clamav-freshclam
```

No se necesita clamd ni un daemon de análisis para clamscan. El motor analiza
localmente; instalar paquetes y descargar firmas oficiales requiere red antes.

## 4. Actualizar las bases

```bash
sudo systemctl start clamav-freshclam
sudo journalctl -u clamav-freshclam -n 30 --no-pager -l
```

Espera a que termine la descarga inicial y vuelve a consultar el registro.
Busca bases actualizadas o indicación de que están al día. El adaptador exige
bases de como máximo 7 días mediante `--fail-if-cvd-older-than=7`.
No ejecutes freshclam manualmente mientras está funcionando el servicio.

Si necesitas una actualización manual, ejecuta por separado:

```bash
sudo systemctl stop clamav-freshclam
sudo freshclam
sudo systemctl start clamav-freshclam
```

Conserva cualquier error del comando central e inicia de nuevo el servicio
aunque falle. Ante HTTP 429/403 no repitas descargas continuamente: revisa la
causa. No borres bases ni desactives protecciones. Si la actualización falla,
el verificador podrá documentarlo, pero el paso no estará aprobado.

## 5. Regresiones del módulo nuevo

Sin sudo, con `(venv)` activo:

```bash
python -m unittest discover -s tests -p test_master_clamav_validation.py -v
```

Esperado: `Ran 20 tests ... OK`. Usan dobles de ClamAV para validar lógica y
fallos. No acreditan una ejecución real del motor.

## 6. Validación real y registro

```bash
mkdir -p reports
set -o pipefail
python lab_clamav_validation.py --run 2>&1 | tee reports/paso01-terminal.txt
```

Puede tardar hasta aproximadamente dos minutos y medio: cada escaneo carga
bases y tiene 60 segundos de plazo, más la consulta de versión. Una VM lenta
puede agotarlo: se informa como no concluyente, nunca como archivo limpio.

Esperado:
- `control: no_match | passed`.
- `eicar: matched | passed`, con nombre de firma que contenga EICAR.
- `Resultado: passed`.

Se guarda una carpeta nueva `reports/clamav-...` con `report.json`, `report.html`
y `audit.jsonl`. Las dos muestras no se guardan ni se ejecutan; se envían al
escáner por entrada estándar. No se prueba cuarentena ni eliminación.

Alternativa automatizada (repite las 20 regresiones y ejecuta el motor real):

```bash
bash scripts/validar_paso01.sh
```

Elige una forma; no necesitas repetir el análisis real con ambas.

## 7. Ver el informe

Abre **Archivos → Carpeta personal → proyectos → immune_maestro_paso01 → reports**.
Entra a la carpeta `clamav-...` impresa en la terminal y abre `report.html` con
Firefox. No necesitas localhost, otro servidor ni token.

`passed`: los dos casos fijos dieron lo esperado.
`failed`: un resultado no coincide con lo esperado.
`unavailable`: falta el motor.
`inconclusive`/`error`: revisión técnica requerida; consulta los detalles.
Una aprobación simulada nunca reemplaza este informe real.

## 8. Suite completa

```bash
set -o pipefail
IMMUNE_TEST_OBSERVATION=1 IMMUNE_TEST_CLAMAV=1 python -m unittest discover -s tests -v 2>&1 | tee reports/suite-completa.txt
```

Se descubren 255 pruebas. Si motor y sandbox funcionan, se espera `Ran 255 tests
... OK`, sin omisiones. El perfil de AppArmor ya configurado se necesita para
las pruebas del sandbox, no para este escaneo ClamAV.

```bash
grep -nE 'skipped|FAIL|ERROR|Ran |^OK' reports/suite-completa.txt
```

Comparte: resumen de las 20 pruebas, filas control/EICAR y estado del informe,
y resumen/omisiones de la suite completa. Si falla, copia el error exacto.
