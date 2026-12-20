"""Métricas de calidad de cada empresa y filtros estrictos de entrada."""
import statistics as st

import config


def _ok(v):
    return v is not None


def _pares(a, b):
    return [(x, y) for x, y in zip(a, b) if _ok(x) and _ok(y)]


def _cagr(serie):
    vals = [v for v in serie if _ok(v)]
    if len(vals) < 2 or vals[0] <= 0 or vals[-1] <= 0:
        return None
    return (vals[-1] / vals[0]) ** (1 / (len(vals) - 1)) - 1


def _media(xs):
    xs = [x for x in xs if _ok(x)]
    return sum(xs) / len(xs) if xs else None


def _tasa_impuestos(a, i):
    imp, ai = a["impuestos"][i], a["antes_impuestos"][i]
    if _ok(imp) and _ok(ai) and ai > 0:
        return min(max(imp / ai, 0.10), 0.35)
    return 0.21


def _roic(a, i):
    ebit = a["ebit"][i]
    ci = a["capital_invertido"][i]
    if not _ok(ci):
        d, p, c = a["deuda"][i], a["patrimonio"][i], a["caja"][i]
        if _ok(p):
            ci = (d or 0) + p - (c or 0)
    if not _ok(ebit) or not _ok(ci) or ci <= 0:
        return None
    return ebit * (1 - _tasa_impuestos(a, i)) / ci


def piotroski(a):
    """F-score de Piotroski con los dos últimos años. None si faltan datos."""
    n = len(a["anios"])
    if n < 2:
        return None, 0
    t, p = n - 1, n - 2
    g = lambda k, i: a[k][i]  # noqa: E731
    puntos, medidos = 0, 0

    def regla(cond):
        nonlocal puntos, medidos
        if cond is None:
            return
        medidos += 1
        puntos += 1 if cond else 0

    def div(x, y):
        return x / y if _ok(x) and _ok(y) and y else None

    roa_t, roa_p = div(g("neto", t), g("activo", t)), div(g("neto", p), g("activo", p))
    regla(None if roa_t is None else roa_t > 0)
    regla(None if not _ok(g("flujo_operativo", t)) else g("flujo_operativo", t) > 0)
    regla(None if roa_t is None or roa_p is None else roa_t > roa_p)
    regla(None if not _ok(g("flujo_operativo", t)) or not _ok(g("neto", t)) else g("flujo_operativo", t) > g("neto", t))
    lev_t, lev_p = div(g("deuda_lp", t) or 0, g("activo", t)), div(g("deuda_lp", p) or 0, g("activo", p))
    regla(None if lev_t is None or lev_p is None else lev_t <= lev_p)
    cr_t, cr_p = div(g("activo_corriente", t), g("pasivo_corriente", t)), div(g("activo_corriente", p), g("pasivo_corriente", p))
    regla(None if cr_t is None or cr_p is None else cr_t > cr_p)
    regla(None if not _ok(g("acciones", t)) or not _ok(g("acciones", p)) else g("acciones", t) <= g("acciones", p) * 1.005)
    mb_t, mb_p = div(g("bruto", t), g("ventas", t)), div(g("bruto", p), g("ventas", p))
    regla(None if mb_t is None or mb_p is None else mb_t >= mb_p)
    at_t, at_p = div(g("ventas", t), g("activo", t)), div(g("ventas", p), g("activo", p))
    regla(None if at_t is None or at_p is None else at_t >= at_p)
    if medidos < 7:
        return None, medidos
    return round(puntos * 9 / medidos), medidos


def calcular(ficha: dict, mercado, fecha: str) -> dict:
    """Métricas de una empresa a una fecha. Las cuentas son las últimas anuales publicadas."""
    a = ficha["anual"]
    n = len(a["anios"])
    m = {"anios": n}
    moneda = ficha.get("moneda")
    moneda_cap = "GBP" if moneda in ("GBp", "GBX") else moneda
    precio = mercado.precio(ficha["ticker"], fecha) or ficha.get("precio")
    m["precio"] = precio
    m["precio_eur"] = mercado.a_eur(precio, moneda, fecha)
    cap = ficha.get("cap")
    if cap and precio and ficha.get("precio"):
        cap = cap * precio / ficha["precio"]          # capitalización a la fecha
    m["cap_eur"] = mercado.a_eur(cap, moneda_cap, fecha)

    roics = [_roic(a, i) for i in range(n)]
    m["roic_serie"] = roics
    m["roic_medio"] = _media(roics)
    m["roic_minimo"] = min((r for r in roics if _ok(r)), default=None)
    roes = [x / y for x, y in _pares(a["neto"], a["patrimonio"]) if y > 0]
    m["roe_medio"] = _media(roes)
    m["roe_minimo"] = min(roes, default=None)

    fcf = [f if _ok(f) else (o - abs(c) if _ok(o) and _ok(c) else None)
           for f, o, c in zip(a["fcf"], a["flujo_operativo"], a["capex"])]
    m["fcf_serie"] = fcf
    m["fcf_positivo_todos"] = bool(fcf) and all(_ok(f) and f > 0 for f in fcf)
    conv = [min(f / ni, 2.0) for f, ni in _pares(fcf, a["neto"]) if ni > 0]
    m["conversion_fcf"] = _media(conv)

    margen_bruto = [b / v for b, v in _pares(a["bruto"], a["ventas"]) if v > 0]
    margen_op = [e / v for e, v in _pares(a["ebit"], a["ventas"]) if v > 0]
    m["margen_bruto"] = _media(margen_bruto)
    m["margen_operativo"] = margen_op[-1] if margen_op else None
    m["estabilidad_margen"] = st.pstdev(margen_op) if len(margen_op) >= 3 else None

    t = n - 1
    ebitda = a["ebitda"][t] if n else None
    deuda_neta = ((a["deuda"][t] or 0) - (a["caja"][t] or 0)) if n else None
    m["deuda_neta_ebitda"] = (deuda_neta / ebitda) if _ok(ebitda) and ebitda > 0 else None
    if n and deuda_neta is not None and deuda_neta <= 0:
        m["deuda_neta_ebitda"] = min(m["deuda_neta_ebitda"] or 0, 0)
    interes = abs(a["intereses"][t]) if n and _ok(a["intereses"][t]) else 0
    ebit = a["ebit"][t] if n else None
    m["cobertura_intereses"] = (ebit / interes) if _ok(ebit) and interes > 0 else (99.0 if _ok(ebit) and ebit > 0 else None)

    m["crecimiento_ventas"] = _cagr(a["ventas"])
    m["crecimiento_fcf"] = _cagr(fcf)
    acc = [x for x in a["acciones"] if _ok(x) and x > 0]
    m["dilucion"] = ((acc[-1] / acc[0]) ** (1 / (len(acc) - 1)) - 1) if len(acc) >= 2 else None
    m["piotroski"], _ = piotroski(a)

    # Momentum 12-1: rentabilidad de hace 12 meses a hace 1 mes
    from datetime import date, timedelta
    d = date.fromisoformat(fecha)
    m["momentum"] = mercado.rentabilidad(ficha["ticker"], (d - timedelta(days=365)).isoformat(),
                                         (d - timedelta(days=30)).isoformat())
    r = ficha.get("revisiones") or {}
    m["revision_eps"] = (r["actual"] / r["hace90"] - 1) if r.get("actual") and r.get("hace90") and r["hace90"] > 0 else None
    m["recomendacion"] = ficha.get("recomendacion")
    return m


def tipo_empresa(ficha) -> str:
    s = ficha.get("sector")
    if s in config.SECTORES_EXCLUIDOS:
        return "excluida"
    if s in config.SECTORES_FINANCIEROS:
        return "financiera"
    return "general"


def _crit(clave, nombre, valor, umbral, ok, formato):
    return {"clave": clave, "nombre": nombre, "valor": valor, "umbral": umbral, "ok": bool(ok), "formato": formato}


def filtros(ficha, m) -> list:
    """Lista de criterios con su resultado. Para entrar hay que pasarlos todos."""
    F = config.FILTROS
    tipo = tipo_empresa(ficha)
    c = [
        _crit("cap", "Capitalización", m["cap_eur"], F["cap_min_eur"], _ok(m["cap_eur"]) and m["cap_eur"] >= F["cap_min_eur"], "eur"),
        _crit("anios", "Años de cuentas", m["anios"], F["anios_min"], m["anios"] >= F["anios_min"], "int"),
    ]
    if tipo == "excluida":
        c.append(_crit("sector", "Sector analizable", ficha.get("sector"), "no inmobiliario", False, "txt"))
        return c
    if tipo == "financiera":
        G = config.FILTROS_FINANCIERAS
        c += [
            _crit("roe_medio", "ROE medio", m["roe_medio"], G["roe_medio"], _ok(m["roe_medio"]) and m["roe_medio"] >= G["roe_medio"], "pct"),
            _crit("roe_minimo", "ROE peor año", m["roe_minimo"], G["roe_minimo"], _ok(m["roe_minimo"]) and m["roe_minimo"] >= G["roe_minimo"], "pct"),
            _crit("crecimiento_ventas", "Crecimiento de ingresos", m["crecimiento_ventas"], G["crecimiento_ventas"], _ok(m["crecimiento_ventas"]) and m["crecimiento_ventas"] >= G["crecimiento_ventas"], "pct"),
            _crit("dilucion", "Dilución anual", m["dilucion"], G["dilucion_max"], _ok(m["dilucion"]) and m["dilucion"] <= G["dilucion_max"], "pct"),
        ]
        return c
    c += [
        _crit("roic_medio", "ROIC medio", m["roic_medio"], F["roic_medio"], _ok(m["roic_medio"]) and m["roic_medio"] >= F["roic_medio"], "pct"),
        _crit("roic_minimo", "ROIC peor año", m["roic_minimo"], F["roic_minimo"], _ok(m["roic_minimo"]) and m["roic_minimo"] >= F["roic_minimo"], "pct"),
        _crit("fcf_positivo", "Caja libre positiva todos los años", m["fcf_positivo_todos"], True, m["fcf_positivo_todos"], "bool"),
        _crit("conversion_fcf", "Beneficio que se convierte en caja", m["conversion_fcf"], F["conversion_fcf"], _ok(m["conversion_fcf"]) and m["conversion_fcf"] >= F["conversion_fcf"], "pct"),
        _crit("deuda", "Deuda neta / EBITDA", m["deuda_neta_ebitda"], F["deuda_ebitda_max"], _ok(m["deuda_neta_ebitda"]) and m["deuda_neta_ebitda"] < F["deuda_ebitda_max"], "x"),
        _crit("cobertura", "Cobertura de intereses", m["cobertura_intereses"], F["cobertura_intereses"], _ok(m["cobertura_intereses"]) and m["cobertura_intereses"] > F["cobertura_intereses"], "x"),
        _crit("crecimiento_ventas", "Crecimiento de ventas", m["crecimiento_ventas"], F["crecimiento_ventas"], _ok(m["crecimiento_ventas"]) and m["crecimiento_ventas"] >= F["crecimiento_ventas"], "pct"),
        _crit("dilucion", "Dilución anual", m["dilucion"], F["dilucion_max"], _ok(m["dilucion"]) and m["dilucion"] <= F["dilucion_max"], "pct"),
        _crit("piotroski", "Piotroski F-score", m["piotroski"], F["piotroski_min"], _ok(m["piotroski"]) and m["piotroski"] >= F["piotroski_min"], "int"),
    ]
    return c
