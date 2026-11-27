# Programa benigno del proyecto: escribe únicamente en el espacio efímero.
from pathlib import Path
path = Path('/work/control.txt')
path.write_text('texto ficticio', encoding='utf-8')
print('CONTROL: escritura efímera completada.')
