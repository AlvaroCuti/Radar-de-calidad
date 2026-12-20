"""Actualiza los datos y, si hoy toca (días 1 y 15), revisa la cartera.

Pensado para el Programador de tareas de Windows: ejecútalo cada día por la noche.
  python revisar.py            -> revisa solo si toca
  python revisar.py --forzar   -> revisa hoy aunque no toque
  python revisar.py --demo     -> regenera los datos de demostración
"""
import sys
from datetime import datetime

if "--demo" in sys.argv:
    import demo
    demo.ejecutar()
    sys.exit(0)

import pipeline

inicio = datetime.now()
res = pipeline.ejecutar(forzar_revision="--forzar" in sys.argv,
                        progreso=lambda m: print(f"[{datetime.now():%H:%M:%S}] {m}", flush=True))
r = res.get("revision")
if r:
    print(f"\nRevisión del {r['fecha']}: {len(r['compras'])} entran, {len(r['ventas'])} salen, "
          f"{r['n_pasan']} de {r['n_universo']} pasan los filtros.")
    for c in r["compras"]:
        print(f"  + {c['ticker']:<12} {c['nombre']}  potencial {c['potencial'] * 100:.0f} %")
    for v in r["ventas"]:
        print(f"  - {v['ticker']:<12} {v['nombre']}  ({v['motivo']})")
else:
    print("\nHoy no toca revisión: datos actualizados.")
print(f"Tiempo: {(datetime.now() - inicio).seconds // 60} min")
