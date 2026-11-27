"""Trabajo benigno fijo y pequeño; sin entrada del usuario ni procesos secundarios."""
import ast
import json
import os
import resource
import time

def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (128 * 1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (1, 2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4096,) * 2)
    os.nice(10)
    start = time.monotonic()
    for _ in range(300):
        ast.parse('def add(a, b):\n    return a + b\n')
    usage = resource.getrusage(resource.RUSAGE_SELF)
    print(json.dumps({'status': 'fixed_ast_completed', 'iterations': 300,
                      'cpu_seconds': usage.ru_utime + usage.ru_stime,
                      'peak_rss_mib': usage.ru_maxrss / 1024,
                      'elapsed_seconds': time.monotonic() - start,
                      'virtual_memory_limit_mib': 128}))
    return 0
if __name__ == '__main__':raise SystemExit(main())
