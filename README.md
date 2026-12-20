# Radar de calidad

App local (Python + web con diseño de app móvil) que cada 15 días selecciona acciones de EE. UU. y Europa con filtros de calidad muy estrictos, estima su valor razonable y comprueba si las tienen gestoras famosas de renta variable activa. Mantiene una cartera simulada de 15 posiciones como máximo y la compara con el MSCI World.

> Herramienta personal de análisis. No es asesoramiento financiero.

## En el móvil, sin ordenador (GitHub)

El repositorio trae un flujo de GitHub Actions (`.github/workflows/revisar.yml`) que cada día laborable a las 23:30 descarga los datos, revisa la cartera si es día 1 o 15 y regenera la web en `docs/`. GitHub Pages la publica en **https://alvarocuti.github.io/Radar-de-calidad/**.

- Activar Pages (una vez): en el repositorio, *Settings → Pages → Build and deployment → Deploy from a branch → main / docs → Save*.
- Revisar en el momento: pestaña *Actions → Revisar cartera → Run workflow* (marca «forzar» para revisar aunque no sea día 1 o 15). El botón de actualizar de la app lleva ahí.
- La web es pública: cualquiera con el enlace ve la cartera simulada y los análisis.

## En el ordenador


1. Tener Python 3.11 o posterior instalado en Windows.
2. Doble clic en **Abrir Radar (demo).bat** para probarla con empresas ficticias (no descarga nada).
3. Doble clic en **Abrir Radar.bat** para usar datos reales. La primera vez pulsa «Descargar datos y hacer la primera selección»: descarga unas 700 acciones y tarda entre 20 y 40 minutos. Luego solo se renuevan los datos caducados (7 días).
4. Desde el móvil, en la misma wifi, abre la dirección `http://IP-del-ordenador:5057` que sale en la consola. En Chrome, «Añadir a pantalla de inicio» la deja como una app.

## Revisión automática (días 1 y 15)

En el Programador de tareas de Windows crea una tarea diaria (por ejemplo a las 23:00) que ejecute **Revisar.bat**. Cada día actualiza precios; solo revisa la cartera cuando toca. El resultado queda en `datos/revisar.log`. `Revisar.bat --forzar` revisa en el momento.

## Cómo elige

**Universo:** S&P 500 y Nasdaq-100 (de Wikipedia), unas 240 grandes empresas europeas (Alemania, Francia, Países Bajos, España, Italia, Suiza, Reino Unido, nórdicos, Bélgica, Irlanda y Portugal) y, si existe al lado, el universo de `Gestor de inversiones`. Todas cotizan en mercados que ofrecen Trade Republic y MyInvestor. Añade o quita acciones en `datos/universo_extra.json`.

**Filtros (hay que pasarlos todos):** capitalización de más de 2.000 M€; ROIC medio ≥ 15 % y ningún año < 8 %; caja libre positiva todos los años; conversión de beneficio en caja ≥ 80 %; deuda neta/EBITDA < 2; cobertura de intereses > 8; ventas creciendo ≥ 5 % anual; dilución ≤ 2 % anual; Piotroski F-score ≥ 7. Bancos y aseguradoras usan ROE (≥ 12 % medio, ≥ 8 % mínimo). Las inmobiliarias se excluyen.

**Puntuación (0-100, percentil frente al universo):** calidad 35 %, valoración 30 %, momentum 12-1 meses 15 %, analistas (revisiones de BPA y recomendación) 10 %, fondos 10 %.

**Valor razonable:** mediana de tres métodos en euros: flujo de caja descontado (9 % de descuento, crecimiento máximo 12 % que se desvanece hasta 2,5 %), múltiplos EV/EBIT y precio/caja libre frente a la mediana de su sector, y objetivo medio de analistas (si la cubren al menos 5). Se muestra el rango y se avisa si los métodos discrepan.

**Fondos:** formularios 13F de la SEC de Fundsmith, Lindsell Train, Baillie Gifford, Polen, Akre, Comgest, Harding Loevner, Sands, Giverny, FMI, Berkshire y Markel: quién la tiene, cuánto pesa y si compra o vende. Solo cubren acciones cotizadas en EE. UU. (también ADR) y llegan con ~45 días de retraso. Pon tu correo en `SEC_USER_AGENT` de `config.py` (la SEC lo pide). Para fondos europeos (CNMV o informes de la gestora) usa `datos/fondos_manual.json`.

**Reglas de cartera:**
- Revisión los días 1 y 15. La primera llena la cartera; después entran como mucho 3 por revisión.
- Para entrar: pasar todos los filtros en dos revisiones seguidas y un potencial ≥ 10 %.
- Máximo 15 posiciones con el mismo peso y 3 por sector. Si no hay candidatas, se queda en liquidez.
- Nada se vende antes de 14 días. Después se vende en una revisión si deja de pasar un filtro, cae por debajo del puesto 30 o cotiza más de un 10 % por encima de su valor razonable.
- Una acción vendida no vuelve a entrar en 90 días.

Todo se ajusta en `config.py`.

## Archivos

| Archivo | Qué hace |
|---|---|
| `universo.py` | Lista de acciones |
| `descarga.py` | Fundamentales, precios y divisas de Yahoo Finance, con caché en `datos/empresas` |
| `metricas.py` | ROIC, caja libre, deuda, Piotroski… y los filtros |
| `valoracion.py` | Valor razonable por tres métodos |
| `fondos.py` | Carteras 13F y fondos manuales |
| `motor.py` | Puntuación, ranking y reglas de compra y venta |
| `pipeline.py` | Proceso completo |
| `app.py`, `web/` | Servidor y la interfaz |
| `demo.py` | Datos ficticios para probar |
| `tests/` | Pruebas de las reglas (`python -m pytest tests`) |
