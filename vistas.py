"""Datos que muestra la interfaz. Los usan el servidor local (app.py) y la web estática (exportar.py)."""
from datetime import date

import almacen
import config
import motor


def resumen(hoy: date, demo=False, tarea=None) -> dict:
    cartera = almacen.leer("cartera.json")
    analisis = almacen.leer("analisis.json") or {}
    revisiones = almacen.leer("revisiones.json", []) or []
    serie = almacen.leer("valor_diario.json", []) or []
    fondos = almacen.leer("fondos.json") or {}
    filas = {a["ticker"]: a for a in analisis.get("acciones", [])}
    posiciones, valor = [], None
    if cartera:
        valor = cartera["liquidez"] + sum(p.get("valor_eur", p["importe_eur"]) for p in cartera["posiciones"])
        for p in sorted(cartera["posiciones"], key=lambda p: -(p.get("rentabilidad") or 0)):
            a = filas.get(p["ticker"], {})
            dias = (hoy - date.fromisoformat(p["fecha_entrada"])).days
            posiciones.append({**p, "dias": dias, "bloqueada": dias < config.MIN_DIAS_EN_CARTERA,
                               "pasa": a.get("pasa"), "puesto": a.get("puesto"), "potencial": a.get("potencial"),
                               "peso": p.get("valor_eur", 0) / valor if valor else 0,
                               "alerta": (p.get("rentabilidad") or 0) <= -0.20})
    ultimo = serie[-1] if serie else None
    return {
        "demo": demo, "hoy": hoy.isoformat(), "fecha_datos": analisis.get("fecha"),
        "proxima_revision": motor.proxima_revision(hoy).isoformat(),
        "ultima_revision": {k: v for k, v in revisiones[-1].items() if k != "pasan"} if revisiones else None,
        "n_universo": len(analisis.get("acciones", [])),
        "n_pasan": sum(1 for a in analisis.get("acciones", []) if a["pasa"]),
        "valor": valor, "capital_inicial": cartera["capital_inicial"] if cartera else config.CAPITAL_INICIAL,
        "inicio": cartera["inicio"] if cartera else None, "liquidez": cartera["liquidez"] if cartera else None,
        "indice": ultimo["indice"] if ultimo else None, "nombre_indice": config.NOMBRE_INDICE,
        "posiciones": posiciones, "max_posiciones": config.MAX_POSICIONES,
        "min_dias": config.MIN_DIAS_EN_CARTERA, "gestoras": fondos.get("gestoras", []),
        "tarea": tarea or {"activa": False},
    }


def serie() -> list:
    return almacen.leer("valor_diario.json", []) or []


def ranking() -> dict:
    analisis = almacen.leer("analisis.json") or {"acciones": []}
    filas = sorted(analisis["acciones"], key=lambda a: (not a["pasa"], a.get("puesto") or 9999,
                                                       -((a.get("puntos") or {}).get("total") or 0)))
    return {"fecha": analisis.get("fecha"), "acciones": filas, "filtros": config.FILTROS}


def acciones(demo=False):
    """Genera (ticker, ficha completa) de todas las acciones analizadas."""
    analisis = almacen.leer("analisis.json") or {"acciones": []}
    detalle = almacen.leer("detalle.json") or {}
    series = almacen.leer("series.json") or {}
    cartera = almacen.leer("cartera.json") or {"posiciones": []}
    picks = almacen.leer("picks.json", []) or []
    fichas_demo = (almacen.leer("demo_fichas.json") or {}) if demo else {}
    for fila in analisis["acciones"]:
        tk = fila["ticker"]
        ficha = fichas_demo.get(tk, {}) if demo else (almacen.leer_ruta(config.EMPRESAS / f"{tk}.json") or {})
        yield tk, {**fila, **detalle.get(tk, {}), "serie": series.get(tk, []),
                   "posicion": next((p for p in cartera["posiciones"] if p["ticker"] == tk), None),
                   "picks": [p for p in picks if p["ticker"] == tk], "descripcion": ficha.get("descripcion"),
                   "web": ficha.get("web"), "n_analistas": ficha.get("n_analistas")}


def accion(ticker, demo=False):
    for tk, datos in acciones(demo):
        if tk == ticker:
            return datos
    return None


def historial() -> dict:
    picks = almacen.leer("picks.json", []) or []
    cartera = almacen.leer("cartera.json") or {"posiciones": []}
    abiertas = {p["ticker"]: p for p in cartera["posiciones"]}
    for p in picks:
        if not p.get("fecha_salida") and p["ticker"] in abiertas:
            p["rentabilidad"] = abiertas[p["ticker"]].get("rentabilidad")
    revisiones = [{k: v for k, v in r.items() if k != "pasan"} for r in almacen.leer("revisiones.json", []) or []]
    return {"picks": list(reversed(picks)), "revisiones": list(reversed(revisiones))}
