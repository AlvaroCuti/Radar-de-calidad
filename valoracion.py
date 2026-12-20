"""Valor razonable por tres métodos independientes, todo en euros.

1. Flujo de caja descontado del flujo de caja libre, con crecimiento que se desvanece.
2. Múltiplos (EV/EBIT y precio/caja libre) frente a la mediana de su sector.
3. Precio objetivo medio de los analistas (si lo cubren al menos 5).
El valor razonable es la mediana; el rango va del método más bajo al más alto.
"""
import statistics as st

import config


def _ultimo(serie):
    for v in reversed(serie or []):
        if v is not None:
            return v
    return None


def base(ficha, m, mercado, fecha) -> dict:
    """Magnitudes en euros que necesitan los métodos."""
    a = ficha["anual"]
    mc = ficha.get("moneda_cuentas") or ficha.get("moneda")
    eur = lambda x: mercado.a_eur(x, mc, fecha)  # noqa: E731
    fcf = [v for v in m["fcf_serie"] if v is not None][-3:]
    fcf_norm = eur(sum(fcf) / len(fcf)) if fcf else None
    deuda_neta = eur((_ultimo(a["deuda"]) or 0) - (_ultimo(a["caja"]) or 0))
    acciones = _ultimo(a["acciones"])
    ebit = eur(_ultimo(a["ebit"]))
    neto = eur(_ultimo(a["neto"]))
    patrimonio = eur(_ultimo(a["patrimonio"]))
    cap = m["cap_eur"]
    ev = cap + deuda_neta if cap is not None and deuda_neta is not None else None
    return {
        "fcf": fcf_norm, "ebit": ebit, "deuda_neta": deuda_neta, "acciones": acciones, "cap": cap, "ev": ev,
        "ev_ebit": ev / ebit if ev and ebit and ebit > 0 else None,
        "p_fcf": cap / fcf_norm if cap and fcf_norm and fcf_norm > 0 else None,
        "neto": neto, "patrimonio": patrimonio,
        "per": cap / neto if cap and neto and neto > 0 else None,
    }


def medianas_sector(bases: dict, fichas: dict) -> dict:
    por_sector = {}
    for tk, b in bases.items():
        s = fichas[tk].get("sector") or "?"
        d = por_sector.setdefault(s, {"ev_ebit": [], "p_fcf": [], "per": []})
        if b["per"] and 3 < b["per"] < 60:
            d["per"].append(b["per"])
        if b["ev_ebit"] and 2 < b["ev_ebit"] < 80:
            d["ev_ebit"].append(b["ev_ebit"])
        if b["p_fcf"] and 2 < b["p_fcf"] < 100:
            d["p_fcf"].append(b["p_fcf"])
    return {s: {k: (st.median(v) if len(v) >= 5 else None) for k, v in d.items()} for s, d in por_sector.items()}


def dcf(b, crecimiento):
    if not b["fcf"] or b["fcf"] <= 0 or not b["acciones"]:
        return None
    r, gt = config.TASA_DESCUENTO, config.CRECIMIENTO_TERMINAL
    g0 = min(max(crecimiento or 0.0, 0.0), config.CRECIMIENTO_MAX)
    flujo, vp = b["fcf"], 0.0
    for anio in range(1, 11):
        g = g0 + (gt - g0) * (anio - 1) / 9
        flujo *= 1 + g
        vp += flujo / (1 + r) ** anio
    terminal = flujo * (1 + gt) / (r - gt) / (1 + r) ** 10
    return (vp + terminal - (b["deuda_neta"] or 0)) / b["acciones"]


def multiplos(b, med):
    if not med or not b["acciones"]:
        return None
    precios = []
    if med.get("ev_ebit") and b["ebit"] and b["ebit"] > 0:
        precios.append((med["ev_ebit"] * b["ebit"] - (b["deuda_neta"] or 0)) / b["acciones"])
    if med.get("p_fcf") and b["fcf"] and b["fcf"] > 0:
        precios.append(med["p_fcf"] * b["fcf"] / b["acciones"])
    precios = [p for p in precios if p > 0]
    return sum(precios) / len(precios) if precios else None


def valor_libros(b, roe):
    """Para bancos y aseguradoras: valor en libros ajustado por su rentabilidad, P/VC = (ROE - g) / (r - g)."""
    if not b["patrimonio"] or b["patrimonio"] <= 0 or not b["acciones"] or roe is None:
        return None
    r, g = config.TASA_DESCUENTO + 0.01, 0.03
    roe = min(max(roe, 0.0), 0.25)
    return b["patrimonio"] * max(roe - g, 0) / (r - g) / b["acciones"]


def per_sector(b, med):
    if not med or not med.get("per") or not b["neto"] or b["neto"] <= 0 or not b["acciones"]:
        return None
    return med["per"] * b["neto"] / b["acciones"]


def analistas(ficha, mercado, fecha):
    if (ficha.get("n_analistas") or 0) < config.MIN_ANALISTAS or not ficha.get("objetivo_medio"):
        return None
    return mercado.a_eur(ficha["objetivo_medio"], ficha.get("moneda"), fecha)


def valorar(ficha, m, b, med, mercado, fecha) -> dict:
    precio_eur = m["precio_eur"]
    crec = min(x for x in (m["crecimiento_ventas"], m["crecimiento_fcf"]) if x is not None) \
        if any(x is not None for x in (m["crecimiento_ventas"], m["crecimiento_fcf"])) else None
    if ficha.get("sector") in config.SECTORES_FINANCIEROS:
        # la caja libre y el EBIT no sirven para valorar bancos ni aseguradoras
        metodos = {"valor_libros": valor_libros(b, m.get("roe_medio")), "per": per_sector(b, med),
                   "analistas": analistas(ficha, mercado, fecha)}
    else:
        metodos = {"dcf": dcf(b, crec), "multiplos": multiplos(b, med), "analistas": analistas(ficha, mercado, fecha)}
    for k in ("dcf", "multiplos", "valor_libros", "per"):
        if metodos.get(k) and precio_eur and not (0.15 < metodos[k] / precio_eur < 6):
            metodos[k] = None
    vals = [v for v in metodos.values() if v and v > 0]
    salida = {"metodos": metodos, "valor_razonable": None, "potencial": None, "bajo": None, "alto": None,
              "discrepancia": False, "precio_eur": precio_eur}
    if len(vals) < 2 or not precio_eur:
        return salida
    vr = st.median(vals)
    salida.update(valor_razonable=vr, potencial=vr / precio_eur - 1, bajo=min(vals), alto=max(vals),
                  discrepancia=max(vals) / min(vals) > 1.8)
    # el mismo valor en la moneda de cotización, para mostrarlo
    if m["precio"]:
        f = m["precio"] / precio_eur
        salida["valor_razonable_local"] = vr * f
        salida["bajo_local"], salida["alto_local"] = min(vals) * f, max(vals) * f
    return salida
