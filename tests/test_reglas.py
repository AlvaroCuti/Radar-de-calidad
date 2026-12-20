"""Comprueba que la cartera demo respeta las reglas. python -m pytest tests"""
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import almacen  # noqa: E402
import config  # noqa: E402
import demo  # noqa: E402
import motor  # noqa: E402


def test_calendario():
    f = motor.fechas_revision(date(2026, 1, 1), date(2026, 3, 1))
    assert [d.isoformat() for d in f] == ["2026-01-01", "2026-01-15", "2026-02-01", "2026-02-15", "2026-03-01"]
    assert motor.proxima_revision(date(2026, 12, 19)) == date(2027, 1, 1)


def test_reglas_cartera():
    demo.ejecutar(hoy=date(2026, 12, 18))
    revisiones = almacen.leer("revisiones.json")
    picks = almacen.leer("picks.json")
    cartera = almacen.leer("cartera.json")
    assert len(cartera["posiciones"]) <= config.MAX_POSICIONES
    assert cartera["liquidez"] >= -0.01
    tickers = [p["ticker"] for p in cartera["posiciones"]]
    assert len(tickers) == len(set(tickers))
    assert max(Counter(p["sector"] for p in cartera["posiciones"]).values(), default=0) <= config.MAX_POR_SECTOR
    for p in picks:
        if p.get("fecha_salida"):
            dias = (date.fromisoformat(p["fecha_salida"]) - date.fromisoformat(p["fecha_entrada"])).days
            assert dias >= config.MIN_DIAS_EN_CARTERA
    for r in revisiones[1:]:
        assert len(r["compras"]) <= config.MAX_NUEVAS_POR_REVISION
