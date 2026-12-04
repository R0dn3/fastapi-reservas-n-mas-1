"""Compara las dos versiones del listado: consultas SQL y tiempo de respuesta.

Uso (con la API corriendo en http://localhost:8000):
    python scripts/comparar_n_mas_1.py
"""
import os
import time

import httpx

BASE = os.getenv("API_URL", "http://localhost:8000")


def medir(ruta: str, limit: int, repeticiones: int = 5):
    tiempos, consultas = [], 0
    with httpx.Client(base_url=BASE, timeout=30) as http:
        for _ in range(repeticiones):
            inicio = time.perf_counter()
            r = http.get(ruta, params={"limit": limit})
            tiempos.append((time.perf_counter() - inicio) * 1000)
            r.raise_for_status()
            consultas = int(r.headers["X-Query-Count"])
    return consultas, sorted(tiempos)[len(tiempos) // 2]  # mediana


print(f"{'reservas':>9} | {'N+1: consultas':>15} {'tiempo':>9} | {'Optimizado: consultas':>22} {'tiempo':>9}")
print("-" * 75)
for limit in (10, 25, 50, 100):
    c1, t1 = medir("/reservas/n-mas-1", limit)
    c2, t2 = medir("/reservas", limit)
    print(f"{limit:>9} | {c1:>15} {t1:>7.1f}ms | {c2:>22} {t2:>7.1f}ms")
