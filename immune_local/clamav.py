"""Adaptador estricto de clamscan: entrada por bytes, sin shell ni acciones de borrado."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import os
import re
import subprocess
import tempfile

MAX_BYTES = 1024 * 1024
MAX_OUTPUT = 65536


@dataclass(frozen=True)
class ScanResult:
    status: str
    sha256: str
    signature: str = ""
    engine: str = "ClamAV"
    version: str = ""
    detail: str = ""
    scanned_at: str = ""

    def to_dict(self):
        return asdict(self)


def run_clamscan(arguments, data, timeout):
    """Captura salida en archivos temporales para no acumularla en RAM.

    El proceso es únicamente el escáner del sistema. La muestra entra por stdin;
    no se usa su nombre como comando ni se ejecuta su contenido.
    """
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        completed = subprocess.run(arguments, input=data, stdout=output, stderr=errors,
            timeout=timeout, check=False, shell=False,
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C", "TZ": "UTC"})
        output.seek(0)
        errors.seek(0)
        stdout = output.read(MAX_OUTPUT + 1)
        stderr = errors.read(MAX_OUTPUT + 1)
        if len(stdout) > MAX_OUTPUT or len(stderr) > MAX_OUTPUT:
            raise RuntimeError("La salida del motor superó el límite")
        return completed.returncode, stdout.decode("utf-8", "replace"), stderr.decode("utf-8", "replace")


class ClamAVScanner:
    """Requiere el paquete del sistema y bases oficiales actualizadas.

    runner se inyecta únicamente en pruebas de Python, nunca desde HTTP.
    No se sustituye un motor ausente por una detección casera.
    """
    def __init__(self, runner=None):
        self._runner = runner or run_clamscan
        self.executable = "/usr/bin/clamscan"

    def scan(self, data):
        if type(data) is not bytes or len(data) > MAX_BYTES:
            raise ValueError("Se requieren bytes, hasta 1 MiB por archivo")
        digest = hashlib.sha256(data).hexdigest()
        now = datetime.now(timezone.utc).isoformat()
        version = ""
        def result(status, detail, signature=""):
            return ScanResult(status, digest, signature, version=version, detail=detail, scanned_at=now)
        try:
            code, version, warning = self._runner([self.executable, "--version"], b"", 10)
            version = version.strip()
            if code != 0 or warning.strip() or not re.fullmatch(r"ClamAV [^\r\n]{1,250}", version):
                return result("error", "No se pudo verificar la versión de ClamAV")
            arguments = [self.executable, "--stdout", "--no-summary", "--official-db-only=yes",
                "--fail-if-cvd-older-than=7", "--max-filesize=1M", "--max-scansize=4M",
                "--alert-exceeds-max=yes", "--alert-encrypted=yes", "-"]
            code, output, errors = self._runner(arguments, data, 60)
            lines = [line.strip() for line in output.splitlines() if line.strip()]
            # Una advertencia, error o salida inesperada impide autorizar una acción.
            if errors.strip() or len(lines) != 1 or code not in (0, 1):
                return result("error", (errors.strip() or output.strip() or "Salida inválida del motor")[:1000])
            if code == 0 and lines[0] == "stdin: OK":
                return result("no_match", "Sin coincidencias en este análisis; no garantiza ausencia de amenazas")
            match = re.fullmatch(r"stdin: ([A-Za-z0-9_.:@+()/-]{1,240}) FOUND", lines[0])
            if code != 1 or not match:
                return result("error", "Código de salida y diagnóstico inconsistentes")
            signature = match.group(1)
            if signature.startswith("Heuristics."):
                return result("inconclusive", "Alerta heurística, cifrado o límite: requiere revisión; no autoriza cuarentena", signature)
            return result("matched", "Coincidencia informada por ClamAV; no confirma una infección del equipo", signature)
        except FileNotFoundError:
            return result("unavailable", "No está instalado /usr/bin/clamscan. Instala clamav y actualiza sus bases.")
        except subprocess.TimeoutExpired:
            return result("error", "ClamAV excedió el tiempo permitido; análisis no completado")
        except (OSError, RuntimeError) as exc:
            return result("error", f"{type(exc).__name__}: {exc}"[:1000])
