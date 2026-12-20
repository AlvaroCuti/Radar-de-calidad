"""Modo demo: empresas ficticias para probar la app sin descargar nada.

python demo.py  -> genera datos en datos/demo y simula las revisiones de los últimos 5 meses.
Nada de esto es una empresa real.
"""
import random
from datetime import date, timedelta

import almacen
import config
import motor
import pipeline
from mercado import Mercado

SECTORES = ["Technology", "Healthcare", "Industrials", "Consumer Defensive", "Consumer Cyclical",
            "Communication Services", "Financial Services", "Basic Materials", "Energy", "Utilities"]
RAICES = ["Alba", "Boreal", "Cénit", "Delta", "Éter", "Faro", "Granito", "Helio", "Íbice", "Jade", "Kilo",
          "Lince", "Mistral", "Nácar", "Ónix", "Prisma", "Quásar", "Roble", "Sauce", "Titán", "Umbral",
          "Vértice", "Wolfram", "Xenón", "Yunque", "Zafiro", "Ámbar", "Brisa", "Cobalto", "Duna"]
COLAS = ["Sistemas", "Salud", "Industrial", "Consumo", "Redes", "Materiales", "Energía", "Software"]


def _dias_habiles(desde, hasta):
    d, salida = desde, []
    while d <= hasta:
        if d.weekday() < 5:
            salida.append(d.isoformat())
        d += timedelta(days=1)
    return salida


def generar(hoy: date, n=90, semilla=7):
    rnd = random.Random(semilla)
    dias = _dias_habiles(hoy - timedelta(days=430), hoy)
    fichas, precios = {}, {}
    usados = set()
    for i in range(n):
        while True:
            nombre = f"{rnd.choice(RAICES)} {rnd.choice(COLAS)}"
            if nombre not in usados:
                usados.add(nombre)
                break
        europa = i % 3 == 0
        moneda = rnd.choice(["EUR", "EUR", "GBp", "CHF"]) if europa else "USD"
        letras = [w for w in nombre.upper().replace("É", "E").replace("Í", "I").replace("Ó", "O").replace("Á", "A").split()]
        tk = (letras[0][:3] + letras[1][:2]) + (".DEMO" if europa else "")
        calidad = rnd.random() ** 0.6                # 0 mala, 1 excelente
        sector = rnd.choice(SECTORES)
        ventas0 = rnd.uniform(2e9, 40e9)
        crec = rnd.uniform(-0.02, 0.06) + calidad * rnd.uniform(0.0, 0.12)
        margen = rnd.uniform(0.05, 0.15) + calidad * rnd.uniform(0.05, 0.25)
        acciones0 = rnd.uniform(2e8, 2e9)
        anual = {k: [] for k in ("anios", "ventas", "bruto", "ebit", "ebitda", "neto", "antes_impuestos", "impuestos",
                                 "intereses", "flujo_operativo", "capex", "fcf", "activo", "activo_corriente",
                                 "pasivo_corriente", "deuda", "deuda_lp", "caja", "patrimonio", "capital_invertido",
                                 "acciones")}
        for j, anio in enumerate(range(hoy.year - 4, hoy.year)):
            v = ventas0 * (1 + crec) ** j * rnd.uniform(0.97, 1.03)
            m = max(0.01, margen + rnd.gauss(0, 0.03 * (1.2 - calidad)))
            ebit = v * m
            capital = v * rnd.uniform(0.5, 1.2) * (1.3 - calidad * 0.8)
            deuda = capital * rnd.uniform(0.0, 0.7) * (1.2 - calidad)
            neto = ebit * 0.78 - deuda * 0.04
            fcf = neto * rnd.uniform(0.5, 1.3) * (0.6 + calidad * 0.6) - (0 if calidad > 0.3 else v * 0.04)
            valores = {
                "anios": anio, "ventas": v, "bruto": v * min(0.85, m + rnd.uniform(0.15, 0.4)), "ebit": ebit,
                "ebitda": ebit * 1.25, "neto": neto, "antes_impuestos": neto / 0.78, "impuestos": neto / 0.78 * 0.22,
                "intereses": deuda * 0.04, "flujo_operativo": fcf + v * 0.04, "capex": -v * 0.04, "fcf": fcf,
                "activo": capital * 1.6, "activo_corriente": capital * 0.6 * (1 + j * 0.02 * calidad),
                "pasivo_corriente": capital * 0.4, "deuda": deuda, "deuda_lp": deuda * 0.8 * (1 - j * 0.03 * calidad),
                "caja": capital * rnd.uniform(0.05, 0.3), "patrimonio": capital - deuda * 0.5, "capital_invertido": capital,
                "acciones": acciones0 * (1 + rnd.uniform(-0.02, 0.035 * (1 - calidad))) ** j,
            }
            for k, x in valores.items():
                anual[k].append(x)
        # precio: la cotización ronda un múltiplo de la caja libre, con ruido y tendencia
        fcf_accion = max(anual["fcf"][-1], anual["neto"][-1] * 0.5) / anual["acciones"][-1]
        p = max(5.0, fcf_accion * rnd.uniform(9, 30))
        deriva = rnd.gauss(0.0002 + calidad * 0.0004, 0.0004)
        serie = {}
        for d in dias:
            p *= 1 + deriva + rnd.gauss(0, 0.016)
            serie[d] = round(p * (100 if moneda == "GBp" else 1) * (0.92 if moneda == "USD" else 1), 4)
        precios[tk] = serie
        ultimo = serie[dias[-1]]
        cap_moneda = ultimo / (100 if moneda == "GBp" else 1) * anual["acciones"][-1]
        fichas[tk] = {
            "ticker": tk, "nombre": f"{nombre} (demo)", "pais": rnd.choice(["Alemania", "Francia", "España", "Reino Unido", "Suiza"]) if europa else "Estados Unidos",
            "sector": sector, "industria": sector, "moneda": moneda, "moneda_cuentas": "GBP" if moneda == "GBp" else moneda,
            "precio": ultimo, "cap": cap_moneda, "n_analistas": rnd.randint(0, 25),
            "objetivo_medio": ultimo * rnd.uniform(0.85, 1.35), "recomendacion": rnd.uniform(1.5, 3.2),
            "revisiones": {"actual": 1.0 + rnd.gauss(0.02 * calidad, 0.03), "hace30": 1.0, "hace90": 1.0},
            "descripcion": "Empresa ficticia generada para el modo demo.", "anual": anual,
        }
    # índice y divisas
    p, indice = 100.0, {}
    for d in dias:
        p *= 1 + 0.0003 + rnd.gauss(0, 0.008)
        indice[d] = round(p, 3)
    precios[config.INDICE_REFERENCIA] = indice
    fx = {}
    for mon, base in (("USD", 1.08), ("GBP", 0.85), ("CHF", 0.95)):
        x, s = base, {}
        for d in dias:
            x *= 1 + rnd.gauss(0, 0.003)
            s[d] = round(x, 5)
        fx[mon] = s
    # carteras de gestoras ficticias
    gestoras = ["Gestora Demo Calidad", "Gestora Demo Global", "Gestora Demo Valor", "Gestora Demo Crecimiento"]
    por_accion = {}
    for tk in fichas:
        for g in gestoras:
            if rnd.random() < 0.12:
                por_accion.setdefault(tk, []).append({"gestora": g, "peso": rnd.uniform(0.01, 0.06),
                                                      "cambio": rnd.choice(["igual", "igual", "sube", "nueva", "baja"]),
                                                      "fecha": (hoy - timedelta(days=80)).isoformat(), "fuente": "demo"})
    return fichas, precios, fx, por_accion


def ejecutar(hoy=None, meses=5):
    hoy = hoy or date.today()
    almacen.usar_carpeta(config.DEMO)
    for f in config.DEMO.glob("*.json"):
        f.unlink()
    fichas, precios, fx, por_accion = generar(hoy)
    mercado = Mercado(precios, fx)
    almacen.escribir("precios_indice.json", precios[config.INDICE_REFERENCIA])
    almacen.escribir("fondos.json", {"actualizado": hoy.isoformat(), "gestoras": [
        {"gestora": g, "fecha": (hoy - timedelta(days=80)).isoformat(), "posiciones": 0}
        for g in sorted({x["gestora"] for v in por_accion.values() for x in v})], "por_accion": por_accion})
    almacen.escribir("demo_fichas.json", {tk: {k: v for k, v in f.items() if k != "anual"} for tk, f in fichas.items()})
    revisiones = motor.fechas_revision(hoy - timedelta(days=30 * meses), hoy)
    analisis = None
    for r in revisiones:
        fecha = max(f for f in precios[config.INDICE_REFERENCIA] if f <= r.isoformat())
        pipeline.registrar_desde(mercado, fichas, fecha)
        analisis = motor.evaluar(fichas, mercado, por_accion, fecha)
        motor.revisar(analisis, mercado, fichas, fecha)
        print(f"Revisión {fecha}: {len(almacen.leer('cartera.json')['posiciones'])} posiciones")
    fecha = mercado.ultima_fecha()
    analisis = motor.evaluar(fichas, mercado, por_accion, fecha)
    motor.guardar_analisis(analisis, fecha)
    pipeline._guardar_series(mercado, analisis)
    pipeline.registrar_desde(mercado, fichas, fecha)
    print("Demo lista en", config.DEMO)


if __name__ == "__main__":
    ejecutar()
