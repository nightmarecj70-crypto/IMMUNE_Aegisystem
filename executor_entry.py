"""Entrada root-owned del ejecutor separado."""
import sys
sys.path.insert(0,'/opt/immune-lab32-r1')
from immune_local.service_executor import serve_executor
serve_executor()
