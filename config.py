"""Reglas de Radar de calidad. Todo lo que decide la selección está aquí."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
DATOS = RAIZ / "datos"
EMPRESAS = DATOS / "empresas"          # caché de fundamentales, un JSON por acción
DEMO = DATOS / "demo"                  # datos ficticios del modo demo

# --- Calendario -------------------------------------------------------------
DIAS_REVISION = (1, 15)                # revisión quincenal: días 1 y 15 de cada mes
MIN_DIAS_EN_CARTERA = 14               # una acción no se vende antes de este plazo
ENFRIAMIENTO_DIAS = 90                 # una acción vendida no vuelve a entrar en este plazo

# --- Cartera ----------------------------------------------------------------
MAX_POSICIONES = 15
MAX_NUEVAS_POR_REVISION = 3            # la primera revisión puede llenar la cartera entera
MAX_POR_SECTOR = 3                     # 3 de 15 = 20 %
MARGEN_VENTA_RANKING = 2               # se vende si cae por debajo del puesto 2 x MAX_POSICIONES
POTENCIAL_MINIMO_COMPRA = 0.10         # el valor razonable debe superar el precio en un 10 %
POTENCIAL_VENTA = -0.10                # se vende si cotiza un 10 % por encima del valor razonable
CAPITAL_INICIAL = 10_000.0             # cartera simulada, en euros
INDICE_REFERENCIA = "IWDA.AS"          # iShares Core MSCI World, en euros
NOMBRE_INDICE = "MSCI World"

# --- Filtros de calidad (empresas no financieras) -----------------------------
FILTROS = {
    "cap_min_eur": 2e9,                # capitalización mínima
    "anios_min": 3,                    # años de cuentas anuales necesarios
    "roic_medio": 0.15,
    "roic_minimo": 0.08,
    "fcf_positivo_todos": True,
    "conversion_fcf": 0.80,            # flujo de caja libre / beneficio neto
    "deuda_ebitda_max": 2.0,
    "cobertura_intereses": 8.0,
    "crecimiento_ventas": 0.05,        # crecimiento anual compuesto
    "dilucion_max": 0.02,              # aumento anual de acciones en circulación
    "piotroski_min": 7,
}
# Bancos y aseguradoras: otras métricas
FILTROS_FINANCIERAS = {
    "roe_medio": 0.12,
    "roe_minimo": 0.08,
    "crecimiento_ventas": 0.03,
    "dilucion_max": 0.02,
}
SECTORES_FINANCIEROS = {"Financial Services"}
SECTORES_EXCLUIDOS = {"Real Estate"}   # los REIT se miden por FFO, que aquí no hay

# --- Puntuación (0 a 100) ------------------------------------------------------
PESOS = {"calidad": 0.35, "valoracion": 0.30, "momentum": 0.15, "analistas": 0.10, "fondos": 0.10}

# --- Valoración ----------------------------------------------------------------
TASA_DESCUENTO = 0.09
CRECIMIENTO_TERMINAL = 0.025
CRECIMIENTO_MAX = 0.12
MIN_ANALISTAS = 5

# --- Descarga -----------------------------------------------------------------
DIAS_CADUCIDAD_FUNDAMENTALES = 7
HILOS_DESCARGA = 3
# La SEC pide identificarse con un nombre y un correo. Pon el tuyo.
import os
SEC_USER_AGENT = os.environ.get("SEC_USER_AGENT", "RadarCalidad AlvaroCuti@users.noreply.github.com")

# Gestoras de renta variable con gestión activa que presentan el formulario 13F
# en EE. UU. (solo cubre sus acciones cotizadas en EE. UU., con ~45 días de retraso).
GESTORAS_13F = [
    "FUNDSMITH LLP",
    "LINDSELL TRAIN LTD",
    "BAILLIE GIFFORD & CO",
    "POLEN CAPITAL MANAGEMENT",
    "AKRE CAPITAL MANAGEMENT",
    "COMGEST GLOBAL INVESTORS",
    "HARDING LOEVNER",
    "SANDS CAPITAL MANAGEMENT",
    "GIVERNY CAPITAL",
    "FIDUCIARY MANAGEMENT INC",
    "BERKSHIRE HATHAWAY INC",
    "MARKEL GROUP",
]

PUERTO = 5057
