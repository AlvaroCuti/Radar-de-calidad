# Radar de calidad — contexto para Claude Code

Proyecto personal de Álvaro (responde siempre en español). Lo usa sobre todo **desde el móvil**: no hay ordenador en el flujo normal.

## Qué es
App que imita las apps de «acciones infravaloradas» (estilo Seeking Alpha Alpha Picks / Simply Wall St) con un enfoque realista:
- Cada 15 días (días **1 y 15**) selecciona acciones de EE. UU. (S&P 500 + Nasdaq-100) y ~246 grandes europeas, mercados disponibles en Trade Republic y MyInvestor.
- Filtros de calidad muy estrictos (todos obligatorios), valor razonable por 3 métodos, puntuación 0-100 y cartera simulada de 10.000 € comparada con el MSCI World (IWDA.AS).
- Es una herramienta de análisis, **no asesoramiento financiero**: mantener los avisos en la interfaz.
- Proyecto hermano, separado: «Gestor de inversiones» (en el sobremesa de Álvaro, no en este repo).

## Cómo funciona en producción
- `.github/workflows/revisar.yml`: cada día laborable a las 22:30 UTC (y en `push` de código o a mano con «Run workflow», opción `forzar`) ejecuta `revisar.py` (descarga + revisión si toca) y `exportar.py` (web estática en `docs/`), y hace commit de `datos/` y `docs/` como `radar-bot`.
- GitHub Pages sirve `docs/` en https://alvarocuti.github.io/Radar-de-calidad/ (la R mayúscula importa). Activado el 20-dic-2026 (main /docs); cada push a main lanza «pages build and deployment».
- `datos/ultimo_registro.txt` guarda la salida de la última ejecución: léelo para depurar (los logs de Actions piden autenticación).
- `datos/empresas/*.json` es la caché de fundamentales (caduca a los 7 días). No la borres sin motivo: volver a descargarla tarda.

## Código
| Archivo | Papel |
|---|---|
| `config.py` | Todas las reglas y umbrales |
| `universo.py` | Lista de tickers (Wikipedia + lista europea fija + `datos/universo_extra.json`) |
| `descarga.py` | yfinance con caché y reintentos (3 hilos) |
| `mercado.py` | Precio a una fecha y conversión a EUR (GBp → GBP/100) |
| `metricas.py` | ROIC, FCF, deuda, Piotroski… y los filtros (`filtros()`) |
| `valoracion.py` | DCF + múltiplos de sector + analistas; bancos/aseguradoras: valor en libros ajustado por ROE + PER de sector + analistas |
| `fondos.py` | 13F de la SEC + `datos/fondos_manual.json` |
| `motor.py` | Puntuación, ranking y reglas de compra/venta (`revisar()`) |
| `pipeline.py`, `revisar.py` | Proceso completo |
| `vistas.py` | Datos para la interfaz (los usan `app.py` y `exportar.py`) |
| `app.py` | Servidor Flask local (`python app.py --demo`) |
| `exportar.py` | Web estática para Pages; escribe `docs/modo.js` con `RADAR_ESTATICO` |
| `web/` | Interfaz (HTML/CSS/JS sin dependencias, estilo app móvil, claro/oscuro). `docs/` se regenera desde aquí: edita `web/`, no `docs/` |
| `demo.py` | Empresas ficticias para probar sin red |
| `tests/` | `python -m pytest tests` |

## Reglas actuales (config.py)
- Máx. 15 posiciones, mismo peso, máx. 3 por sector. Primera revisión llena la cartera; después máx. 3 compras por revisión.
- Entrar: pasar todos los filtros en dos revisiones seguidas y potencial ≥ 10 %. Enfriamiento de 90 días tras vender.
- Vender solo en revisión y tras ≥ 14 días: si falla un filtro, cae por debajo del puesto 30 o cotiza > 10 % sobre su valor razonable.
- Filtros no financieras: cap > 2.000 M€, ROIC medio ≥ 15 % y mínimo ≥ 8 %, FCF > 0 todos los años, conversión FCF ≥ 80 %, deuda neta/EBITDA < 2, cobertura > 8, ventas ≥ 5 %/año, dilución ≤ 2 %/año, Piotroski ≥ 7. Financieras: ROE medio ≥ 12 %, mínimo ≥ 8 %. Inmobiliarias excluidas.
- Pesos: calidad 35, valoración 30, momentum 15, analistas 10, fondos 10 (si no hay datos de fondos, su peso se reparte).

## Estado (20-dic-2026)
- Primera selección hecha con datos del 18-dic: 747 acciones analizadas, 72 pasan los filtros, 11 en cartera, 27 % en liquidez. Próxima revisión: 1-ene-2027.
- **Fondos 13F no funcionan desde GitHub Actions**: la SEC devuelve 403 a esas conexiones. No intentes esquivarlo (ni cambiando el User-Agent ni con proxies). Alternativas a valorar con Álvaro: rellenar `datos/fondos_manual.json` o ejecutar la parte de fondos desde su ordenador y subir el resultado.
- `motor.revisar()` no repite una revisión con la misma fecha de datos (un «forzar» el mismo día no hace nada).
- Widget de Android «Radar de calidad» (artifact de Claude) lee `docs/data/resumen.json` y `serie.json` desde raw.githubusercontent.com: no cambies esas rutas ni sus claves sin actualizar el widget.
- Pendiente de decidir: si se suaviza el valor razonable cuando los métodos discrepan mucho (p. ej. DECK, ADBE con potenciales > 100 %).

## Cómo trabajar aquí
- Prueba los cambios con `python demo.py` y `python -m pytest tests`, y si tocas la interfaz, `python exportar.py --demo` y abre `docs/` con un servidor local.
- No hagas commit de `docs/` generado en modo demo: el workflow regenera `docs/` con datos reales. Si lo generas para probar, restáuralo (`git checkout docs`).
- Un `push` que toque `*.py`, `web/**`, `requirements.txt` o el workflow lanza una ejecución completa.
