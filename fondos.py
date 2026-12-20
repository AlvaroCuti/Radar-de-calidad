"""Qué gestoras de renta variable activa tienen cada acción.

Fuente 1 (automática): formularios 13F de la SEC. Cubren las acciones que cotizan en
EE. UU. (también ADR de empresas europeas), cada trimestre y con unos 45 días de retraso.
Fuente 2 (manual): datos/fondos_manual.json, para fondos europeos cuya cartera publiquen
la CNMV o la propia gestora. Formato:
  {"Azvalor Internacional": {"fecha": "2026-09-30", "acciones": ["Nombre o TICKER", ...]}}
"""
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

import almacen
import config

SUFIJOS = r"\b(INC|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|PLC|NV|N V|SA|S A|AG|SE|AB|ASA|A S|AS|SPA|S P A|HLDGS|HOLDINGS|HOLDING|GROUP|GRP|CL [A-C]|CLASS [A-C]|COM|NEW|ADR|SPONSORED|SPON|ORD|SHS|THE|DEL|LLC|LP|DE|N A|PLC ADR)\b"


def normalizar(nombre: str) -> str:
    n = re.sub(r"[^A-Z0-9 ]", " ", (nombre or "").upper().replace("&", " AND "))
    n = re.sub(SUFIJOS, " ", n)
    return re.sub(r"\s+", " ", n).strip()


def _get(url, sesion):
    for intento in range(3):
        r = sesion.get(url, headers={"User-Agent": config.SEC_USER_AGENT}, timeout=30)
        if r.status_code == 200:
            return r
        time.sleep(1 + intento)
    r.raise_for_status()
    return r


def _ciks(sesion) -> dict:
    """Busca el CIK de cada gestora en la lista oficial de la SEC (una vez, luego queda guardado)."""
    guardado = almacen.leer("fondos_cik.json", {}) or {}
    faltan = [g for g in config.GESTORAS_13F if g not in guardado]
    if not faltan:
        return guardado
    claves = {g: normalizar(g) for g in faltan}
    r = sesion.get("https://www.sec.gov/Archives/edgar/cik-lookup-data.txt",
                   headers={"User-Agent": config.SEC_USER_AGENT}, timeout=120, stream=True)
    r.raise_for_status()
    candidatos = {g: [] for g in faltan}
    for bruto in r.iter_lines():
        linea = bruto.decode("latin-1") if isinstance(bruto, bytes) else bruto
        if not linea or ":" not in linea:
            continue
        partes = linea.rstrip(":").rsplit(":", 1)
        if len(partes) != 2:
            continue
        nombre, cik = partes
        nn = normalizar(nombre)
        for g, k in claves.items():
            if nn == k or nn.startswith(k + " "):
                candidatos[g].append((nombre, cik.strip()))
    for g, lista in candidatos.items():
        # varias entidades pueden compartir nombre: se prueba la que tenga 13F recientes
        for nombre, cik in lista[:6]:
            try:
                sub = _get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", sesion).json()
                if "13F-HR" in sub.get("filings", {}).get("recent", {}).get("form", []):
                    guardado[g] = {"cik": int(cik), "nombre": sub.get("name", nombre)}
                    break
            except Exception:  # noqa: BLE001
                continue
            time.sleep(0.15)
        guardado.setdefault(g, None)
    almacen.escribir("fondos_cik.json", guardado)
    return guardado


def _carteras_13f(cik, sesion, n=2):
    """Las n últimas carteras 13F: [(fecha_periodo, {nombre_normalizado: valor})]."""
    sub = _get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", sesion).json()
    rec = sub["filings"]["recent"]
    salida = []
    for form, acc, periodo in zip(rec["form"], rec["accessionNumber"], rec.get("reportDate", rec["filingDate"])):
        if form != "13F-HR":
            continue
        carpeta = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}"
        indice = _get(f"{carpeta}/index.json", sesion).json()
        xmls = [i["name"] for i in indice["directory"]["item"]
                if i["name"].lower().endswith(".xml") and "primary_doc" not in i["name"].lower()]
        if not xmls:
            continue
        raiz = ET.fromstring(_get(f"{carpeta}/{xmls[0]}", sesion).content)
        posiciones = {}
        for nodo in raiz.iter():
            if nodo.tag.endswith("infoTable"):
                datos = {h.tag.split("}")[-1]: (h.text or "") for h in nodo}
                if datos.get("putCall"):
                    continue
                nombre = normalizar(datos.get("nameOfIssuer", ""))
                try:
                    valor = float(datos.get("value", "0"))
                except ValueError:
                    valor = 0.0
                posiciones[nombre] = posiciones.get(nombre, 0.0) + valor
        salida.append((periodo, posiciones))
        if len(salida) >= n:
            break
        time.sleep(0.15)
    return salida


def actualizar(fichas: dict, progreso=None) -> dict:
    """Devuelve {ticker: [{"gestora", "peso", "cambio", "fecha"}]} y lo guarda en fondos.json."""
    import requests
    previo = almacen.leer("fondos.json")
    if previo and datetime.now() - datetime.fromisoformat(previo["actualizado"]) < timedelta(days=7):
        return previo["por_accion"]
    nombres = {}
    for tk, f in fichas.items():
        n = normalizar(f.get("nombre"))
        if n:
            nombres.setdefault(n, tk)
    por_accion, gestoras = {}, []
    sesion = requests.Session()
    try:
        ciks = _ciks(sesion)
    except Exception as e:  # noqa: BLE001
        print("  Aviso: no se pudo consultar la SEC:", type(e).__name__, str(e)[:300])
        ciks = {}
    print(f"  Gestoras localizadas en la SEC: {sum(1 for v in ciks.values() if v)}/{len(config.GESTORAS_13F)}")
    for i, g in enumerate(config.GESTORAS_13F):
        dato = ciks.get(g)
        if progreso:
            progreso(f"Carteras de fondos {i + 1}/{len(config.GESTORAS_13F)}")
        if not dato:
            continue
        try:
            carteras = _carteras_13f(dato["cik"], sesion)
        except Exception as e:  # noqa: BLE001
            print(f"  Aviso: 13F de {g}:", e)
            continue
        if not carteras:
            continue
        periodo, actual = carteras[0]
        anterior = carteras[1][1] if len(carteras) > 1 else {}
        total = sum(actual.values()) or 1
        gestoras.append({"gestora": dato["nombre"], "fecha": periodo, "posiciones": len(actual)})
        for nombre, valor in actual.items():
            tk = nombres.get(nombre)
            if not tk:
                continue
            previo_v = anterior.get(nombre)
            cambio = "nueva" if previo_v is None and anterior else (
                "sube" if previo_v and valor > previo_v * 1.1 else "baja" if previo_v and valor < previo_v * 0.9 else "igual")
            por_accion.setdefault(tk, []).append({"gestora": dato["nombre"], "peso": valor / total,
                                                  "cambio": cambio, "fecha": periodo, "fuente": "13F"})
    for fondo, d in (almacen.leer("fondos_manual.json", {}) or {}).items():
        if fondo.startswith("_") or not isinstance(d, dict):
            continue
        for x in d.get("acciones", []):
            tk = x if x in fichas else nombres.get(normalizar(x))
            if tk:
                por_accion.setdefault(tk, []).append({"gestora": fondo, "peso": None, "cambio": "igual",
                                                      "fecha": d.get("fecha"), "fuente": "manual"})
    if not gestoras:
        print("  Aviso: ninguna cartera 13F descargada; se reintentará en la próxima ejecución")
    almacen.escribir("fondos.json", {"actualizado": datetime.now().isoformat(timespec="seconds") if gestoras else "2000-01-01T00:00:00",
                                     "gestoras": gestoras, "por_accion": por_accion})
    return por_accion
    almacen.escribir("fondos.json", {"actualizado": datetime.now().isoformat(timespec="seconds"),
                                     "gestoras": gestoras, "por_accion": por_accion})
    return por_accion


def puntuacion_bruta(lista) -> float:
    """Convicción: una gestora suma 1, más si pesa mucho o está comprando."""
    if not lista:
        return 0.0
    p = 0.0
    for x in lista:
        p += 1.0
        if x.get("peso") and x["peso"] >= 0.03:
            p += 0.5
        if x.get("cambio") in ("nueva", "sube"):
            p += 0.5
        elif x.get("cambio") == "baja":
            p -= 0.25
    return p
