"""Precios a una fecha y conversión a euros."""
import bisect


class Mercado:
    def __init__(self, precios: dict, fx: dict):
        self.precios = precios or {}
        self.fx = fx or {}
        self._fechas = {k: sorted(v) for k, v in self.precios.items()}
        self._fx_fechas = {k: sorted(v) for k, v in self.fx.items()}

    @staticmethod
    def _en(serie, fechas, fecha):
        i = bisect.bisect_right(fechas, fecha)
        return serie[fechas[i - 1]] if i else None

    def precio(self, ticker, fecha):
        s = self.precios.get(ticker)
        return self._en(s, self._fechas[ticker], fecha) if s else None

    def ultima_fecha(self):
        return max((f[-1] for f in self._fechas.values() if f), default=None)

    def serie(self, ticker, desde, hasta):
        s = self.precios.get(ticker) or {}
        return [(f, s[f]) for f in self._fechas.get(ticker, []) if desde <= f <= hasta]

    def a_eur(self, importe, moneda, fecha):
        """Convierte un importe en su moneda a euros. GBp (peniques) se pasa a libras."""
        if importe is None:
            return None
        if moneda in (None, "EUR"):
            return importe
        if moneda in ("GBp", "GBX"):
            importe, moneda = importe / 100, "GBP"
        if moneda == "ILA":
            importe, moneda = importe / 100, "ILS"
        s = self.fx.get(moneda)
        if not s:
            return None
        tipo = self._en(s, self._fx_fechas[moneda], fecha)
        return importe / tipo if tipo else None

    def rentabilidad(self, ticker, desde, hasta):
        a, b = self.precio(ticker, desde), self.precio(ticker, hasta)
        return b / a - 1 if a and b else None
