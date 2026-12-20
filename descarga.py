"""Descarga de fundamentales y precios desde Yahoo Finance (yfinance), con caché."""
import math
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta

import almacen
import config

# Nombres posibles de cada partida en las cuentas de yfinance
PARTIDAS = {
    "ventas": ["Total Revenue", "Operating Revenue"],
    "bruto": ["Gross Profit"],
    "ebit": ["EBIT", "Operating Income"],
    "ebitda": ["EBITDA", "Normalized EBITDA"],
    "neto": ["Net Income", "Net Income Common Stockholders"],
    "antes_impuestos": ["Pretax Income"],
    "impuestos": ["Tax Provision"],
    "intereses": ["Interest Expense", "Interest Expense Non Operating"],
    "flujo_operativo": ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"],
    "capex": ["Capital Expenditure"],
    "fcf": ["Free Cash Flow"],
    "activo": ["Total Assets"],
    "activo_corriente": ["Current Assets"],
    "pasivo_corriente": ["Current Liabilities"],
    "deuda": ["Total Debt"],
    "deuda_lp": ["Long Term Debt"],
    "caja": ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"],
    "patrimonio": ["Stockholders Equity", "Common Stock Equity"],
    "capital_invertido": ["Invested Capital"],
    "acciones": ["Ordinary Shares Number", "Share Issued"],
}


def _num(v):
    try:
        f = float(v)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return None


def _serie(tabla, nombres, fechas):
    if tabla is None or getattr(tabla, "empty", True):
        return [None] * len(fechas)
    for n in nombres:
        if n in tabla.index:
            fila = tabla.loc[n]
            return [_num(fila.get(f)) for f in fechas]
    return [None] * len(fechas)


def fundamentales(ticker: str) -> dict:
    """Descarga la ficha de una acción. Lanza una excepción si no hay datos útiles."""
    import yfinance as yf
    t = yf.Ticker(ticker)
    info = t.info or {}
    if not info.get("longName") and not info.get("shortName"):
        raise ValueError("sin datos")
    cuentas = t.income_stmt
    balance = t.balance_sheet
    caja = t.cashflow
    if cuentas is None or cuentas.empty:
        raise ValueError("sin cuentas anuales")
    fechas = sorted(cuentas.columns)[-5:]                # de más antigua a más reciente
    anual = {"anios": [f.year for f in fechas]}
    for clave, nombres in PARTIDAS.items():
        tabla = cuentas
        if clave in ("activo", "activo_corriente", "pasivo_corriente", "deuda", "deuda_lp", "caja",
                     "patrimonio", "capital_invertido", "acciones"):
            tabla = balance
        elif clave in ("flujo_operativo", "capex", "fcf"):
            tabla = caja
        fs = fechas
        if tabla is not None and not tabla.empty and tabla is not cuentas:
            # las fechas del balance y de caja suelen coincidir; si no, se toma la más cercana
            cols = sorted(tabla.columns)
            fs = [min(cols, key=lambda c: abs((c - f).days)) for f in fechas]
        anual[clave] = _serie(tabla, nombres, fs)
    # quitar años sin ventas (columnas vacías que a veces devuelve yfinance)
    validos = [i for i, v in enumerate(anual["ventas"]) if v]
    for k in anual:
        anual[k] = [anual[k][i] for i in validos]

    revisiones = None
    try:
        tendencia = t.eps_trend
        if tendencia is not None and not tendencia.empty and "0y" in tendencia.index:
            fila = tendencia.loc["0y"]
            revisiones = {"actual": _num(fila.get("current")), "hace30": _num(fila.get("30daysAgo")),
                          "hace90": _num(fila.get("90daysAgo"))}
    except Exception:  # noqa: BLE001
        pass

    return {
        "ticker": ticker,
        "nombre": info.get("longName") or info.get("shortName"),
        "pais": info.get("country"),
        "sector": info.get("sector"),
        "industria": info.get("industry"),
        "moneda": info.get("currency") or info.get("financialCurrency"),
        "moneda_cuentas": info.get("financialCurrency") or info.get("currency"),
        "bolsa": info.get("exchange"),
        "precio": _num(info.get("currentPrice") or info.get("regularMarketPrice")),
        "cap": _num(info.get("marketCap")),
        "ev": _num(info.get("enterpriseValue")),
        "beta": _num(info.get("beta")),
        "objetivo_medio": _num(info.get("targetMeanPrice")),
        "objetivo_bajo": _num(info.get("targetLowPrice")),
        "objetivo_alto": _num(info.get("targetHighPrice")),
        "n_analistas": info.get("numberOfAnalystOpinions") or 0,
        "recomendacion": _num(info.get("recommendationMean")),
        "descripcion": (info.get("longBusinessSummary") or "")[:600],
        "web": info.get("website"),
        "revisiones": revisiones,
        "anual": anual,
        "descargado": datetime.now().isoformat(timespec="seconds"),
    }


def _caducado(ficha: dict) -> bool:
    try:
        f = datetime.fromisoformat(ficha["descargado"])
    except (KeyError, TypeError, ValueError):
        return True
    return datetime.now() - f > timedelta(days=config.DIAS_CADUCIDAD_FUNDAMENTALES)


def actualizar_fundamentales(tickers, progreso=None, forzar=False) -> dict:
    """Devuelve {ticker: ficha}, descargando solo las caducadas."""
    config.EMPRESAS.mkdir(parents=True, exist_ok=True)
    fichas, pendientes = {}, []
    for tk in tickers:
        f = almacen.leer_ruta(config.EMPRESAS / f"{tk}.json")
        if f and not forzar and not _caducado(f):
            fichas[tk] = f
        else:
            pendientes.append((tk, f))
    hechos, fallos = 0, []

    def tarea(tk):
        for intento in range(3):
            try:
                time.sleep(0.3)
                return fundamentales(tk)
            except Exception:  # noqa: BLE001  Yahoo limita las peticiones: se espera y se reintenta
                if intento == 2:
                    raise
                time.sleep(8 * (intento + 1))

    with ThreadPoolExecutor(max_workers=config.HILOS_DESCARGA) as ex:
        futuros = {ex.submit(tarea, tk): (tk, vieja) for tk, vieja in pendientes}
        for fut in as_completed(futuros):
            tk, vieja = futuros[fut]
            hechos += 1
            try:
                ficha = fut.result()
                almacen.escribir_ruta(config.EMPRESAS / f"{tk}.json", ficha)
                fichas[tk] = ficha
            except Exception:  # noqa: BLE001
                fallos.append(tk)
                if vieja:
                    fichas[tk] = vieja
            if progreso:
                progreso(f"Fundamentales {hechos}/{len(pendientes)}")
    if fallos:
        print(f"  Sin datos de {len(fallos)} acciones (se reintentarán en la próxima ejecución)")
    return fichas


def precios(tickers, dias=420) -> dict:
    """Cierres diarios ajustados: {ticker: {"AAAA-MM-DD": precio}}."""
    import yfinance as yf
    salida = {}
    tickers = list(dict.fromkeys(tickers))
    for i in range(0, len(tickers), 150):
        lote = tickers[i:i + 150]
        df = yf.download(lote, period=f"{dias}d", auto_adjust=True, progress=False, threads=True,
                         group_by="column")
        if df is None or df.empty:
            continue
        cierres = df["Close"] if "Close" in df.columns.get_level_values(0) else df
        if hasattr(cierres, "columns"):
            for tk in cierres.columns:
                serie = cierres[tk].dropna()
                if len(serie):
                    salida[str(tk)] = {d.strftime("%Y-%m-%d"): round(float(v), 4) for d, v in serie.items()}
    return salida


MONEDAS_FX = ["USD", "GBP", "CHF", "SEK", "DKK", "NOK", "JPY", "CAD", "HKD", "PLN"]


def tipos_cambio(dias=420) -> dict:
    """{moneda: {fecha: unidades por 1 EUR}}. EUR vale 1."""
    pares = {f"EUR{m}=X": m for m in MONEDAS_FX}
    brutos = precios(list(pares), dias)
    return {pares[k]: v for k, v in brutos.items() if k in pares}
