"""Universo de acciones: S&P 500 y Nasdaq-100 (EE. UU.) y grandes empresas europeas.

Son los mercados que ofrecen tanto Trade Republic como MyInvestor. Para añadir o
quitar acciones, edita datos/universo_extra.json: {"anadir": [...], "quitar": [...]}.
"""
import io
from pathlib import Path

import almacen
import config

# Grandes empresas europeas, con el sufijo de Yahoo Finance de su bolsa principal.
EUROPA = """
SAP.DE SIE.DE ALV.DE DTE.DE MUV2.DE IFX.DE ADS.DE BAS.DE BAYN.DE BMW.DE MBG.DE VOW3.DE DBK.DE
DB1.DE DHL.DE EOAN.DE RWE.DE HEN3.DE BEI.DE MRK.DE SY1.DE RHM.DE MTX.DE HNR1.DE SHL.DE ZAL.DE
PUM.DE CBK.DE SRT3.DE CON.DE FRE.DE QIA.DE HEI.DE NEM.DE SAX.DE
MC.PA OR.PA RMS.PA TTE.PA SAN.PA AI.PA SU.PA AIR.PA BNP.PA CS.PA KER.PA EL.PA DG.PA SAF.PA RI.PA
DSY.PA CAP.PA ACA.PA GLE.PA BN.PA ENGI.PA ORA.PA HO.PA STMPA.PA SGO.PA VIE.PA ML.PA PUB.PA
TEP.PA EN.PA LR.PA ERF.PA BVI.PA AM.PA SW.PA
ASML.AS ADYEN.AS PRX.AS INGA.AS AD.AS HEIA.AS WKL.AS PHIA.AS ASM.AS BESI.AS IMCD.AS RAND.AS
AKZA.AS NN.AS KPN.AS ABN.AS
ITX.MC IBE.MC SAN.MC BBVA.MC AMS.MC FER.MC AENA.MC CABK.MC REP.MC TEF.MC CLNX.MC GRF.MC IAG.MC
ACS.MC ELE.MC RED.MC ROVI.MC VIS.MC LOG.MC PUIG.MC
ISP.MI UCG.MI ENEL.MI ENI.MI RACE.MI STLAM.MI G.MI MONC.MI PRY.MI LDO.MI TEN.MI CPR.MI REC.MI
DIA.MI BMED.MI AMP.MI PST.MI TRN.MI SRG.MI FBK.MI
NESN.SW ROG.SW NOVN.SW UBSG.SW ZURN.SW CFR.SW ABBN.SW LONN.SW SIKA.SW GIVN.SW ALC.SW PGHN.SW
SREN.SW SCMN.SW GEBN.SW STMN.SW SOON.SW LOGN.SW KNIN.SW SGSN.SW TEMN.SW VACN.SW
AZN.L SHEL.L HSBA.L ULVR.L BP.L GSK.L RIO.L REL.L DGE.L LSEG.L BATS.L RKT.L CPG.L EXPN.L AHT.L
III.L NG.L BA.L RR.L LLOY.L BARC.L PRU.L HLN.L IHG.L SGE.L AUTO.L HLMA.L SPX.L CRDA.L RMV.L
BNZL.L ITRK.L DPLM.L NXT.L ABF.L TSCO.L SMIN.L WEIR.L IMB.L ANTO.L GLEN.L AAL.L JD.L
NOVO-B.CO DSV.CO NSIS-B.CO CARL-B.CO COLO-B.CO ORSTED.CO GMAB.CO PNDORA.CO MAERSK-B.CO DEMANT.CO
VWS.CO ROCK-B.CO
ATCO-A.ST INVE-B.ST VOLV-B.ST ASSA-B.ST EPI-A.ST SAND.ST HEXA-B.ST ERIC-B.ST ESSITY-B.ST SEB-A.ST
ALFA.ST EVO.ST INDU-C.ST LIFCO-B.ST ADDT-B.ST NIBE-B.ST HM-B.ST SKF-B.ST BEIJ-B.ST
NOKIA.HE KNEBV.HE NESTE.HE SAMPO.HE UPM.HE
EQNR.OL DNB.OL MOWI.OL NHY.OL TEL.OL KOG.OL ORK.OL
ABI.BR UCB.BR KBC.BR ARGX.BR LOTB.BR DIE.BR
KRZ.IR RYA.IR KRX.IR
JMT.LS GALP.LS EDP.LS
""".split()

# Por si Wikipedia no responde: grandes empresas de EE. UU.
EEUU_RESERVA = """
AAPL MSFT NVDA AMZN GOOGL META BRK-B LLY AVGO JPM TSLA V UNH XOM MA JNJ PG HD COST ABBV MRK ORCL
CVX ADBE CRM KO PEP NFLX TMO WMT BAC ACN MCD CSCO ABT LIN DHR INTU TXN AMD QCOM ISRG AMGN CAT GE
SPGI NOW BKNG UBER LOW HON UNP ROP CTAS ADP MSCI MCO FICO VRSK CPRT ODFL FAST IDXX WAT MTD ZTS
SHW ITW APH KLAC LRCX AMAT SNPS CDNS ANET PAYX CMG ORLY AZO TJX ROST NKE SBUX ICE CME BLK
""".split()


def _de_wikipedia(url: str, columna: str) -> list:
    import pandas as pd
    import requests
    html = requests.get(url, headers={"User-Agent": "Mozilla/5.0 RadarCalidad"}, timeout=20).text
    for tabla in pd.read_html(io.StringIO(html)):
        cols = [str(c) for c in tabla.columns]
        if columna in cols:
            return [str(s).strip().replace(".", "-") for s in tabla[columna] if str(s).strip()]
    return []


def eeuu() -> list:
    simbolos = set()
    try:
        simbolos.update(_de_wikipedia("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", "Symbol"))
    except Exception as e:  # noqa: BLE001
        print("  Aviso: no se pudo leer la lista del S&P 500:", e)
    try:
        simbolos.update(_de_wikipedia("https://en.wikipedia.org/wiki/Nasdaq-100", "Ticker"))
    except Exception as e:  # noqa: BLE001
        print("  Aviso: no se pudo leer la lista del Nasdaq-100:", e)
    return sorted(simbolos) if len(simbolos) > 300 else sorted(set(EEUU_RESERVA) | simbolos)


def del_gestor() -> list:
    """Reutiliza el universo del proyecto Gestor de inversiones si está al lado."""
    ruta = config.RAIZ.parent / "Gestor de inversiones" / "datos" / "universo.json"
    datos = almacen.leer_ruta(ruta)
    if not datos:
        return []
    if isinstance(datos, dict):
        datos = datos.get("tickers") or datos.get("acciones") or list(datos.keys())
    salida = []
    for x in datos if isinstance(datos, list) else []:
        if isinstance(x, str):
            salida.append(x)
        elif isinstance(x, dict):
            t = x.get("ticker") or x.get("symbol") or x.get("simbolo")
            if t:
                salida.append(str(t))
    return salida


def construir(refrescar: bool = False) -> list:
    """Devuelve la lista de tickers y la guarda en datos/universo.json."""
    guardado = almacen.leer("universo.json")
    if guardado and not refrescar:
        return guardado["tickers"]
    tickers = set(eeuu()) | set(EUROPA) | set(del_gestor())
    extra = almacen.leer("universo_extra.json", {}) or {}
    tickers |= set(extra.get("anadir", []))
    tickers -= set(extra.get("quitar", []))
    lista = sorted(t for t in tickers if t and " " not in t)
    almacen.escribir("universo.json", {"tickers": lista, "n": len(lista)})
    return lista


def region(ticker: str) -> str:
    return "EE. UU." if "." not in ticker else "Europa"
