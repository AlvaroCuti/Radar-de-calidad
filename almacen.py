"""Lectura y escritura de los ficheros JSON de datos."""
import json
import os
import tempfile
from pathlib import Path

import config

_carpeta = config.DATOS


def usar_carpeta(ruta: Path) -> None:
    """Cambia la carpeta de estado (el modo demo usa la suya)."""
    global _carpeta
    _carpeta = Path(ruta)
    _carpeta.mkdir(parents=True, exist_ok=True)


def carpeta() -> Path:
    return _carpeta


def leer(nombre: str, defecto=None):
    ruta = _carpeta / nombre
    if not ruta.exists():
        return defecto
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return defecto


def escribir(nombre: str, datos) -> None:
    ruta = _carpeta / nombre
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1, default=str)
    os.replace(tmp, ruta)


def leer_ruta(ruta: Path, defecto=None):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return defecto


def escribir_ruta(ruta: Path, datos) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, default=str)
    os.replace(tmp, ruta)
