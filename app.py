"""Radar de calidad: servidor local con interfaz de app móvil.

python app.py          -> datos reales (la primera descarga tarda un rato)
python app.py --demo   -> empresas ficticias, para probar la app
Ábrelo en http://localhost:5057 o, desde el móvil en la misma wifi, en la IP que se muestra.
"""
import socket
import sys
import threading
import traceback
from datetime import date

from flask import Flask, jsonify, request, send_from_directory

import almacen
import config
import vistas

DEMO = "--demo" in sys.argv
if DEMO:
    almacen.usar_carpeta(config.DEMO)

app = Flask(__name__, static_folder=None)
WEB = config.RAIZ / "web"
TAREA = {"activa": False, "mensaje": "", "error": None, "fin": None}


@app.get("/")
def inicio():
    return send_from_directory(WEB, "index.html")


@app.get("/<path:nombre>")
def estatico(nombre):
    return send_from_directory(WEB, nombre)


def _hoy():
    analisis = almacen.leer("analisis.json") or {}
    return date.fromisoformat(analisis["fecha"]) if DEMO and analisis.get("fecha") else date.today()


@app.get("/api/resumen")
def resumen():
    return jsonify(vistas.resumen(_hoy(), DEMO, TAREA))


@app.get("/api/serie")
def serie():
    return jsonify(vistas.serie())


@app.get("/api/ranking")
def ranking():
    return jsonify(vistas.ranking())


@app.get("/api/accion/<ticker>")
def accion(ticker):
    datos = vistas.accion(ticker, DEMO)
    return jsonify(datos) if datos else (jsonify({"error": "No encontrada"}), 404)


@app.get("/api/historial")
def historial():
    return jsonify(vistas.historial())


def _trabajo(revisar):
    TAREA.update(activa=True, mensaje="Empezando", error=None)
    try:
        if DEMO:
            import demo
            TAREA["mensaje"] = "Generando datos de demostración"
            demo.ejecutar()
        else:
            import pipeline
            pipeline.ejecutar(forzar_revision=revisar, progreso=lambda m: TAREA.update(mensaje=m))
        TAREA["mensaje"] = "Listo"
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        TAREA.update(error=str(e), mensaje="Error")
    finally:
        TAREA.update(activa=False, fin=date.today().isoformat())


@app.post("/api/actualizar")
def actualizar():
    if TAREA["activa"]:
        return jsonify(TAREA), 409
    revisar = bool((request.get_json(silent=True) or {}).get("revisar"))
    threading.Thread(target=_trabajo, args=(revisar,), daemon=True).start()
    return jsonify({"ok": True})


@app.get("/api/tarea")
def tarea():
    return jsonify(TAREA)


def _ip_local():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "localhost"


if __name__ == "__main__":
    if DEMO and not almacen.leer("analisis.json"):
        import demo
        demo.ejecutar()
    print(f"\n  Radar de calidad{' (DEMO)' if DEMO else ''}")
    print(f"  En este ordenador: http://localhost:{config.PUERTO}")
    print(f"  Desde el móvil (misma wifi): http://{_ip_local()}:{config.PUERTO}\n")
    app.run(host="0.0.0.0", port=config.PUERTO, debug=False)
