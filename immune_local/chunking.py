"""Ventanas UTF-8 acotadas: leer texto local sin importar ni ejecutar muestras."""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import stat


@dataclass(frozen=True)
class Chunk:
    index: int
    start_byte: int
    end_byte: int
    start_line: int
    end_line: int
    start_column: int
    text: str
    boundary: str

    def metadata(self):
        # El informe conserva ubicación y huella; nunca el contenido del usuario.
        return {'index': self.index, 'start_byte': self.start_byte,
                'end_byte': self.end_byte, 'start_line': self.start_line,
                'end_line': self.end_line, 'start_column': self.start_column,
                'bytes': len(self.text.encode('utf-8')), 'boundary': self.boundary,
                'sha256': hashlib.sha256(self.text.encode('utf-8')).hexdigest()}


def _stamp(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def iter_chunks(path, window_bytes=8192, overlap_bytes=512,
                max_file_bytes=64*1024*1024, max_chunks=20000):
    """Consumir secuencialmente; no acumular todos los textos en una lista.

    Los cortes prefieren saltos de línea. Una línea demasiado larga se divide
    respetando UTF-8. El solapamiento aporta contexto, no semántica completa.
    Si aparece un error tras varias ventanas, toda la lectura queda incompleta.
    """
    if any(type(x) is not int for x in (window_bytes, overlap_bytes, max_file_bytes, max_chunks)):
        raise ValueError('Los límites deben ser enteros.')
    if not 64 <= window_bytes <= 65536 or not 0 <= overlap_bytes <= window_bytes//4:
        raise ValueError('Ventana: 64..65536 bytes; solapamiento: 0..un cuarto.')
    if not 0 <= max_file_bytes <= 1024*1024*1024 or not 1 <= max_chunks <= 100000:
        raise ValueError('Límite de archivo o cantidad de ventanas inválido.')
    path=Path(path).absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('No se aceptan rutas con enlaces simbólicos.')
    descriptor=os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as source:
        initial=os.fstat(source.fileno())
        if not stat.S_ISREG(initial.st_mode):
            raise ValueError('Se requiere un archivo regular.')
        if initial.st_size > max_file_bytes:
            raise ValueError('Archivo supera el límite de lectura.')
        buffer=b''; offset=0; line=1; column=0; total_read=0; index=0; eof=False
        while True:
            # Como máximo ventana + un byte de anticipación en el búfer.
            while len(buffer) <= window_bytes and not eof:
                block=source.read(window_bytes+1-len(buffer))
                if not block:
                    eof=True
                else:
                    total_read+=len(block)
                    if total_read > max_file_bytes:
                        raise ValueError('Archivo creció por encima del límite.')
                    buffer+=block
            if not buffer:
                break
            cut=min(len(buffer),window_bytes)
            # No cortar dentro de un carácter multibyte.
            while cut < len(buffer) and cut > 0 and buffer[cut] & 0xc0 == 0x80:
                cut-=1
            boundary='end' if eof and cut==len(buffer) else 'byte_window'
            if boundary!='end':
                newline=buffer.rfind(b'\n', window_bytes//2, cut)
                if newline>=0:
                    cut=newline+1;boundary='newline'
            raw=buffer[:cut]
            text=raw.decode('utf-8',errors='strict')
            if '\x00' in text:
                raise ValueError('Contenido binario con NUL no admitido.')
            if index>=max_chunks:
                raise ValueError('Cantidad de ventanas supera el límite.')
            end_line=line+text.count('\n')-(1 if text.endswith('\n') else 0)
            yield Chunk(index,offset,offset+cut,line,end_line,column,text,boundary)
            index+=1
            if eof and cut==len(buffer):
                break
            advance=cut-min(overlap_bytes,cut-1)
            while advance<cut and buffer[advance] & 0xc0 == 0x80:
                advance+=1
            consumed=buffer[:advance].decode('utf-8',errors='strict')
            newlines=consumed.count('\n')
            line+=newlines
            column=len(consumed.rsplit('\n',1)[-1]) if newlines else column+len(consumed)
            offset+=advance;buffer=buffer[advance:]
        # Detectar cambios ordinarios; no equivale a una instantánea atómica.
        if _stamp(initial)!=_stamp(os.fstat(source.fileno())) or _stamp(initial)!=_stamp(path.stat()):
            raise ValueError('Archivo modificado durante la lectura; descartar el resultado.')
