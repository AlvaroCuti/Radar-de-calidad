"""Proceso completo: descarga, evaluación y, si toca, revisión de la cartera."""
from datetime import date

import almacen
import config
import descarga
import fondos
import motor
import universo
from mercado import Mercado


def registrar_desde(mercado, fichas, hasta: str):
    """Apunta el valor de la cartera cada día de mercado desde el último registro."""
    serie = almacen.leer("valor_diario.json", []) or []
    ultimo = serie[-1]["fecha"] if serie else (almacen.leer("cartera.json") or {}).get("inicio")
    if not ultimo:
        return
    dias = sorted(f for f in (mercado.precios.get(config.INDICE_REFERENCIA) or {}) if ultimo < f <= hasta)
    for f in dias or [hasta]:
        motor.registrar_valor(mercado, fichas, f)


def ejecutar(forzar_revision=False, progreso=print, hoy=None) -> dict:
    hoy = hoy or date.today()
    progreso("Preparando el universo de acciones")
    tickers = universo.construir()
    progreso(f"Universo: {len(tickers)} acciones")
    fichas = descarga.actualizar_fundamentales(tickers, progreso=progreso)
    progreso("Descargando precios y tipos de cambio")
    precios = descarga.precios(list(fichas) + [config.INDICE_REFERENCIA])
    fx = descarga.tipos_cambio()
    almacen.escribir("precios_indice.json", precios.get(config.INDICE_REFERENCIA, {}))
    mercado = Mercado(precios, fx)
    fecha = mercado.ultima_fecha() or hoy.isoformat()
    progreso("Consultando las carteras de las gestoras")
    try:
        por_accion = fondos.actualizar(fichas, progreso=progreso)
    except Exception as e:  # noqa: BLE001
        progreso(f"Aviso: sin datos de fondos ({e})")
        por_accion = {}
    progreso("Evaluando calidad y valoración")
    analisis = motor.evaluar(fichas, mercado, por_accion, fecha)
    motor.guardar_analisis(analisis, fecha)
    _guardar_series(mercado, analisis)
    resultado = {"fecha": fecha, "revision": None}
    pendiente = motor.revision_pendiente(hoy)
    if forzar_revision or pendiente:
        registrar_desde(mercado, fichas, fecha)
        progreso("Revisando la cartera")
        resultado["revision"] = motor.revisar(analisis, mercado, fichas, fecha)
    registrar_desde(mercado, fichas, fecha)
    progreso("Listo")
    return resultado


def _guardar_series(mercado, analisis):
    """Precios de 1 año de las acciones que pasan los filtros o están en cartera (para las fichas)."""
    cartera = almacen.leer("cartera.json") or {"posiciones": []}
    picks = almacen.leer("picks.json", []) or []
    interes = {a["ticker"] for a in analisis.values() if a["pasa"]}
    interes |= {p["ticker"] for p in cartera["posiciones"]} | {p["ticker"] for p in picks}
    series = {}
    for tk in interes:
        s = mercado.precios.get(tk) or {}
        fechas = sorted(s)[-260:]
        series[tk] = [[f, s[f]] for f in fechas[::2]]
    almacen.escribir("series.json", series)
