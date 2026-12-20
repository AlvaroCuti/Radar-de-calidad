"""Evaluación del universo y revisión quincenal de la cartera."""
from datetime import date, timedelta

import almacen
import config
import fondos as mod_fondos
import metricas
import valoracion
from universo import region


# --- Calendario -------------------------------------------------------------------

def fechas_revision(desde: date, hasta: date) -> list:
    salida, d = [], date(desde.year, desde.month, 1)
    while d <= hasta:
        for dia in config.DIAS_REVISION:
            f = d.replace(day=dia)
            if desde <= f <= hasta:
                salida.append(f)
        d = (d.replace(day=28) + timedelta(days=4)).replace(day=1)
    return salida


def proxima_revision(hoy: date) -> date:
    return fechas_revision(hoy + timedelta(days=1), hoy + timedelta(days=40))[0]


def revision_pendiente(hoy: date):
    """La última fecha de revisión ya vencida que todavía no se ha hecho, o None."""
    hechas = almacen.leer("revisiones.json", []) or []
    ultima = date.fromisoformat(hechas[-1]["fecha"]) if hechas else None
    vencidas = fechas_revision(hoy - timedelta(days=20), hoy)
    if not vencidas:
        return None
    objetivo = vencidas[-1]
    return objetivo if ultima is None or ultima < objetivo else None


# --- Puntuación ----------------------------------------------------------------------

def _percentiles(valores: dict, mayor_mejor=True) -> dict:
    datos = sorted((v, k) for k, v in valores.items() if v is not None)
    n = len(datos)
    if n < 2:
        return {k: 50.0 for _, k in datos}
    salida = {}
    for i, (_, k) in enumerate(datos):
        p = 100.0 * i / (n - 1)
        salida[k] = p if mayor_mejor else 100.0 - p
    return salida


def _media(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def _fmt_pct(x):
    return f"{x * 100:.0f} %".replace(".", ",")


def explicar(a) -> str:
    m, v = a["m"], a["valoracion"]
    frases = []
    if a["tipo"] == "financiera" and m.get("roe_medio") is not None:
        frases.append(f"Rentabiliza su patrimonio al {_fmt_pct(m['roe_medio'])} de media")
    elif m.get("roic_medio") is not None:
        t = f"Rentabiliza su capital al {_fmt_pct(m['roic_medio'])} (ROIC medio)"
        if m.get("conversion_fcf"):
            t += f" y convierte en caja el {_fmt_pct(m['conversion_fcf'])} de su beneficio"
        frases.append(t)
    if m.get("deuda_neta_ebitda") is not None and m["deuda_neta_ebitda"] <= 0:
        frases.append("no tiene deuda neta")
    texto = ", ".join(frases) + "." if frases else ""
    if v.get("potencial") is not None:
        rel = "por debajo" if v["potencial"] > 0 else "por encima"
        val = abs(v["valor_razonable"] / v["precio_eur"] - 1) if v["valor_razonable"] else 0
        texto += f" Cotiza un {_fmt_pct(val)} {rel} de su valor razonable estimado."
    fs = a.get("fondos") or []
    if fs:
        compran = sum(1 for x in fs if x.get("cambio") in ("nueva", "sube"))
        texto += f" La tienen {len(fs)} gestora{'s' if len(fs) > 1 else ''} seguida{'s' if len(fs) > 1 else ''}"
        texto += f", {compran} comprando." if compran else "."
    return texto.strip()


def evaluar(fichas: dict, mercado, fondos_por_accion: dict, fecha: str) -> dict:
    """Analiza todo el universo a una fecha. Devuelve {ticker: análisis}."""
    analisis, bases = {}, {}
    for tk, f in fichas.items():
        try:
            if not f.get("anual") or not f["anual"].get("anios"):
                continue
            m = metricas.calcular(f, mercado, fecha)
            if not m["precio_eur"]:
                continue
            crit = metricas.filtros(f, m)
            analisis[tk] = {"ticker": tk, "nombre": f.get("nombre") or tk, "sector": f.get("sector") or "Otros",
                            "industria": f.get("industria"), "pais": f.get("pais"), "region": region(tk),
                            "moneda": f.get("moneda"), "tipo": metricas.tipo_empresa(f), "m": m, "filtros": crit,
                            "pasa": all(c["ok"] for c in crit), "fallos": [c["nombre"] for c in crit if not c["ok"]]}
            bases[tk] = valoracion.base(f, m, mercado, fecha)
        except Exception as e:  # noqa: BLE001  una ficha rara no debe parar la revisión
            print(f"  Aviso: {tk}: {e}")
    meds = valoracion.medianas_sector(bases, fichas)
    for tk, a in analisis.items():
        a["valoracion"] = valoracion.valorar(fichas[tk], a["m"], bases[tk], meds.get(a["sector"]), mercado, fecha)
        a["fondos"] = fondos_por_accion.get(tk, [])

    vivos = {tk: a for tk, a in analisis.items() if a["tipo"] != "excluida"}
    rent = {tk: (a["m"]["roe_medio"] if a["tipo"] == "financiera" else a["m"]["roic_medio"]) for tk, a in vivos.items()}
    componentes = [
        _percentiles(rent),
        _percentiles({tk: a["m"]["conversion_fcf"] for tk, a in vivos.items() if a["tipo"] == "general"}),
        _percentiles({tk: a["m"]["margen_bruto"] for tk, a in vivos.items()}),
        _percentiles({tk: a["m"]["estabilidad_margen"] for tk, a in vivos.items()}, mayor_mejor=False),
        _percentiles({tk: a["m"]["deuda_neta_ebitda"] for tk, a in vivos.items() if a["tipo"] == "general"}, mayor_mejor=False),
        _percentiles({tk: a["m"]["piotroski"] for tk, a in vivos.items()}),
    ]
    p_val = _percentiles({tk: a["valoracion"]["potencial"] for tk, a in vivos.items()})
    p_mom = _percentiles({tk: a["m"]["momentum"] for tk, a in vivos.items()})
    p_rev = _percentiles({tk: a["m"]["revision_eps"] for tk, a in vivos.items()})
    p_rec = _percentiles({tk: a["m"]["recomendacion"] for tk, a in vivos.items()}, mayor_mejor=False)
    brutos_f = {tk: mod_fondos.puntuacion_bruta(a["fondos"]) for tk, a in vivos.items()}
    hay_fondos = any(v > 0 for v in brutos_f.values())
    maximo_f = max(brutos_f.values(), default=0) or 1

    for tk, a in analisis.items():
        if a["tipo"] == "excluida":
            a["puntos"] = None
            continue
        cal = [c.get(tk) for c in componentes]
        p = {
            "calidad": _media(cal) if sum(x is not None for x in cal) >= 3 else None,
            "valoracion": p_val.get(tk),
            "momentum": p_mom.get(tk),
            "analistas": _media([p_rev.get(tk), p_rec.get(tk)]),
            "fondos": (min(100.0, 100.0 * brutos_f[tk] / maximo_f) if hay_fondos else None),
        }
        pesos = {k: w for k, w in config.PESOS.items() if p[k] is not None}
        total = sum(p[k] * w for k, w in pesos.items()) / sum(pesos.values()) if pesos else None
        p["total"] = round(total, 1) if total is not None else None
        a["puntos"] = {k: (round(v) if v is not None else None) for k, v in p.items()}
        a["motivo"] = explicar(a)

    ordenados = sorted((a for a in analisis.values() if a["pasa"] and a.get("puntos") and a["puntos"]["total"] is not None),
                       key=lambda a: -a["puntos"]["total"])
    for i, a in enumerate(ordenados, 1):
        a["puesto"] = i
    return analisis


# --- Cartera --------------------------------------------------------------------------

def cartera_vacia(fecha: str) -> dict:
    return {"inicio": fecha, "capital_inicial": config.CAPITAL_INICIAL, "liquidez": config.CAPITAL_INICIAL,
            "posiciones": []}


def valorar_cartera(cartera, mercado, fichas, fecha):
    total = cartera["liquidez"]
    for p in cartera["posiciones"]:
        precio = mercado.precio(p["ticker"], fecha)
        pe = mercado.a_eur(precio, fichas.get(p["ticker"], {}).get("moneda") or p.get("moneda"), fecha) if precio else None
        p["precio_actual"] = precio
        p["precio_actual_eur"] = pe or p.get("precio_actual_eur") or p["precio_entrada_eur"]
        p["valor_eur"] = p["unidades"] * p["precio_actual_eur"]
        p["rentabilidad"] = p["precio_actual_eur"] / p["precio_entrada_eur"] - 1
        total += p["valor_eur"]
    return total


def valor_indice(cartera, mercado, fecha):
    a = mercado.precio(config.INDICE_REFERENCIA, cartera["inicio"])
    b = mercado.precio(config.INDICE_REFERENCIA, fecha)
    return cartera["capital_inicial"] * b / a if a and b else None


def revisar(analisis: dict, mercado, fichas: dict, fecha: str) -> dict:
    """Aplica las reglas de venta y compra a la fecha dada y guarda el resultado."""
    hoy = date.fromisoformat(fecha)
    cartera = almacen.leer("cartera.json") or cartera_vacia(fecha)
    revisiones = almacen.leer("revisiones.json", []) or []
    historial = almacen.leer("picks.json", []) or []
    if revisiones and revisiones[-1]["fecha"] == fecha:
        print("  Ya hay una revisión con los datos de", fecha, "- no se repite")
        return revisiones[-1]
    primera = not revisiones
    pasaban = set(revisiones[-1]["pasan"]) if revisiones else None
    N = config.MAX_POSICIONES

    valor_total = valorar_cartera(cartera, mercado, fichas, fecha)
    ventas, compras, mantenidas = [], [], []

    # 1. Ventas: solo tras el plazo mínimo
    for p in list(cartera["posiciones"]):
        dias = (hoy - date.fromisoformat(p["fecha_entrada"])).days
        a = analisis.get(p["ticker"])
        motivo = None
        if dias >= config.MIN_DIAS_EN_CARTERA and a:
            pot = a["valoracion"].get("potencial")
            if not a["pasa"]:
                motivo = "Deja de cumplir: " + ", ".join(a["fallos"][:3]).lower()
            elif a.get("puesto") and a["puesto"] > config.MARGEN_VENTA_RANKING * N:
                motivo = f"Cae al puesto {a['puesto']} del ranking"
            elif pot is not None and pot < config.POTENCIAL_VENTA:
                motivo = "Cotiza claramente por encima de su valor razonable"
        if motivo:
            importe = p["valor_eur"]
            cartera["liquidez"] += importe
            cartera["posiciones"].remove(p)
            ventas.append({"ticker": p["ticker"], "nombre": p["nombre"], "motivo": motivo, "importe_eur": round(importe, 2),
                           "rentabilidad": p["rentabilidad"], "dias": dias})
            for h in historial:
                if h["ticker"] == p["ticker"] and not h.get("fecha_salida"):
                    h.update(fecha_salida=fecha, precio_salida_eur=p["precio_actual_eur"],
                             rentabilidad=p["rentabilidad"], motivo_salida=motivo)
        else:
            mantenidas.append(p["ticker"])

    # 2. Compras: las mejores que pasan los filtros también en la revisión anterior
    vendidas_recientes = {h["ticker"] for h in historial if h.get("fecha_salida")
                          and (hoy - date.fromisoformat(h["fecha_salida"])).days < config.ENFRIAMIENTO_DIAS}
    en_cartera = {p["ticker"] for p in cartera["posiciones"]}
    por_sector = {}
    for p in cartera["posiciones"]:
        por_sector[p["sector"]] = por_sector.get(p["sector"], 0) + 1
    huecos = N - len(cartera["posiciones"])
    limite = N if primera else config.MAX_NUEVAS_POR_REVISION
    candidatas = []
    for a in sorted((a for a in analisis.values() if a.get("puesto")), key=lambda a: a["puesto"]):
        pot = a["valoracion"].get("potencial")
        if a["ticker"] in en_cartera or a["ticker"] in vendidas_recientes:
            continue
        if pasaban is not None and a["ticker"] not in pasaban:
            continue
        if pot is None or pot < config.POTENCIAL_MINIMO_COMPRA:
            continue
        if por_sector.get(a["sector"], 0) >= config.MAX_POR_SECTOR:
            continue
        candidatas.append(a)
        por_sector[a["sector"]] = por_sector.get(a["sector"], 0) + 1
        if len(candidatas) >= min(huecos, limite):
            break
    objetivo = valor_total / N
    for i, a in enumerate(candidatas):
        importe = min(objetivo, cartera["liquidez"] / (len(candidatas) - i))
        if importe < 1:
            break
        v = a["valoracion"]
        pos = {"ticker": a["ticker"], "nombre": a["nombre"], "sector": a["sector"], "region": a["region"],
               "moneda": a["moneda"], "fecha_entrada": fecha, "precio_entrada": a["m"]["precio"],
               "precio_entrada_eur": v["precio_eur"], "unidades": importe / v["precio_eur"],
               "importe_eur": round(importe, 2), "valor_razonable_entrada": v.get("valor_razonable_local"),
               "potencial_entrada": v["potencial"], "puntos_entrada": a["puntos"]["total"], "motivo": a["motivo"]}
        cartera["liquidez"] -= importe
        cartera["posiciones"].append(pos)
        compras.append({"ticker": a["ticker"], "nombre": a["nombre"], "importe_eur": round(importe, 2),
                        "potencial": v["potencial"], "puntos": a["puntos"]["total"], "motivo": a["motivo"]})
        historial.append({k: pos[k] for k in ("ticker", "nombre", "sector", "region", "moneda", "fecha_entrada",
                                              "precio_entrada", "precio_entrada_eur", "potencial_entrada",
                                              "valor_razonable_entrada", "puntos_entrada", "motivo")})

    valor_total = valorar_cartera(cartera, mercado, fichas, fecha)
    pasan = [tk for tk, a in analisis.items() if a["pasa"]]
    revision = {"fecha": fecha, "compras": compras, "ventas": ventas, "mantenidas": mantenidas,
                "pasan": pasan, "n_universo": len(analisis), "n_pasan": len(pasan),
                "valor": round(valor_total, 2), "indice": valor_indice(cartera, mercado, fecha),
                "liquidez": round(cartera["liquidez"], 2)}
    revisiones.append(revision)
    almacen.escribir("cartera.json", cartera)
    almacen.escribir("revisiones.json", revisiones)
    almacen.escribir("picks.json", historial)
    return revision


def guardar_analisis(analisis: dict, fecha: str):
    """Guarda la vista ligera del ranking para la interfaz."""
    filas = []
    for a in analisis.values():
        v = a["valoracion"]
        filas.append({
            "ticker": a["ticker"], "nombre": a["nombre"], "sector": a["sector"], "industria": a["industria"],
            "pais": a["pais"], "region": a["region"], "moneda": a["moneda"], "tipo": a["tipo"],
            "pasa": a["pasa"], "fallos": a["fallos"], "puesto": a.get("puesto"), "puntos": a.get("puntos"),
            "precio": a["m"]["precio"], "potencial": v.get("potencial"), "valor_razonable": v.get("valor_razonable_local"),
            "bajo": v.get("bajo_local"), "alto": v.get("alto_local"), "discrepancia": v.get("discrepancia"),
            "n_fondos": len(a.get("fondos") or []), "motivo": a.get("motivo"),
        })
    almacen.escribir("analisis.json", {"fecha": fecha, "acciones": filas})
    detalle = {tk: {"filtros": a["filtros"], "metricas": {k: v for k, v in a["m"].items()},
                    "metodos": a["valoracion"]["metodos"], "precio_eur": a["valoracion"]["precio_eur"],
                    "fondos": a.get("fondos")} for tk, a in analisis.items()}
    almacen.escribir("detalle.json", detalle)


def registrar_valor(mercado, fichas, fecha):
    cartera = almacen.leer("cartera.json")
    if not cartera:
        return
    valor = valorar_cartera(cartera, mercado, fichas, fecha)
    almacen.escribir("cartera.json", cartera)
    serie = almacen.leer("valor_diario.json", []) or []
    serie = [x for x in serie if x["fecha"] != fecha]
    serie.append({"fecha": fecha, "valor": round(valor, 2), "indice": valor_indice(cartera, mercado, fecha)})
    serie.sort(key=lambda x: x["fecha"])
    almacen.escribir("valor_diario.json", serie)
