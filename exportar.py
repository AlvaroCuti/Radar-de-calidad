"""Genera la web estática en docs/ para GitHub Pages.

python exportar.py           -> con los datos reales de datos/
python exportar.py --demo    -> con los datos de demostración
"""
import json
import shutil
import sys
from datetime import date

import almacen
import config
import vistas

REPO = "AlvaroCuti/radar-de-calidad"


def _guardar(ruta, datos):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, default=str, separators=(",", ":")), encoding="utf-8")


def exportar(demo=False):
    if demo:
        almacen.usar_carpeta(config.DEMO)
    destino = config.RAIZ / "docs"
    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(config.RAIZ / "web", destino)
    (destino / ".nojekyll").write_text("")
    datos = destino / "data"
    hoy = date.today()
    _guardar(datos / "resumen.json", vistas.resumen(hoy, demo))
    _guardar(datos / "serie.json", vistas.serie())
    _guardar(datos / "ranking.json", vistas.ranking())
    _guardar(datos / "historial.json", vistas.historial())
    n = 0
    for tk, ficha in vistas.acciones(demo):
        _guardar(datos / "acciones" / f"{tk}.json", ficha)
        n += 1
    (destino / "modo.js").write_text(
        "window.RADAR_ESTATICO = " + json.dumps({"repo": REPO, "generado": hoy.isoformat(), "demo": demo}) + ";\n",
        encoding="utf-8")
    print(f"Web estática en {destino} ({n} fichas)")


if __name__ == "__main__":
    exportar("--demo" in sys.argv)
