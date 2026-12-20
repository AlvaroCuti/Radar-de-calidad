"use strict";
const $ = s => document.querySelector(s);
const vista = $("#vista");
const estado = { tab: "cartera", filtroRadar: "pasan", busqueda: "", resumen: null };

// ---------- formato ----------
const nf = (d = 0) => new Intl.NumberFormat("es-ES", { minimumFractionDigits: d, maximumFractionDigits: d });
const eur = (v, d = 0) => v == null ? "—" : nf(d).format(v) + " €";
const pct = (v, d = 1, signo = true) => v == null ? "—" : (signo && v > 0 ? "+" : "") + nf(d).format(v * 100) + " %";
const num = (v, d = 2) => v == null ? "—" : nf(d).format(v);
const clase = v => v == null ? "" : v >= 0 ? "sube" : "baja";
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const fecha = (s, conAnio = false) => s ? new Date(s + "T12:00:00").toLocaleDateString("es-ES", { day: "numeric", month: "short", ...(conAnio ? { year: "numeric" } : {}) }).replace(".", "") : "—";
const dias = (a, b) => Math.round((new Date(b) - new Date(a)) / 864e5);
const iniciales = t => esc(t.split(".")[0].replace(/[^A-Z0-9]/gi, "").slice(0, 4));
const SECTORES = { "Technology": "Tecnología", "Healthcare": "Salud", "Industrials": "Industria", "Consumer Defensive": "Consumo básico",
  "Consumer Cyclical": "Consumo cíclico", "Communication Services": "Comunicación", "Financial Services": "Finanzas",
  "Basic Materials": "Materiales", "Energy": "Energía", "Utilities": "Servicios públicos", "Real Estate": "Inmobiliario" };
const sector = s => SECTORES[s] || s || "—";

const ESTATICO = window.RADAR_ESTATICO || null;
const RUTAS = { "/api/resumen": "data/resumen.json", "/api/serie": "data/serie.json", "/api/ranking": "data/ranking.json",
  "/api/historial": "data/historial.json", "/api/tarea": null };
async function api(ruta, opciones) {
  if (ESTATICO) {
    if (ruta === "/api/tarea") return { activa: false };
    ruta = ruta.startsWith("/api/accion/") ? "data/acciones/" + ruta.slice(12) + ".json" : RUTAS[ruta];
    const r = await fetch(ruta + "?v=" + ESTATICO.generado, { cache: "no-cache" });
    if (!r.ok) throw new Error("Sin datos todavía");
    return r.json();
  }
  const r = await fetch(ruta, opciones);
  if (!r.ok && r.status !== 409) throw new Error(await r.text());
  return r.json();
}

// ---------- piezas ----------
function anillo(valor, grande = false) {
  const v = valor ?? 0, r = 16, c = 2 * Math.PI * r;
  const color = v >= 70 ? "var(--acento)" : v >= 45 ? "var(--aviso)" : "var(--baja)";
  return `<div class="anillo${grande ? " grande" : ""}" title="Puntuación ${valor ?? "—"} de 100">
    <svg viewBox="0 0 40 40"><circle cx="20" cy="20" r="${r}" fill="none" stroke="var(--tarjeta-2)" stroke-width="4"/>
    <circle cx="20" cy="20" r="${r}" fill="none" stroke="${color}" stroke-width="4" stroke-linecap="round"
      stroke-dasharray="${c * v / 100} ${c}"/></svg><b>${valor ?? "—"}</b></div>`;
}

const candado = `<svg class="candado" viewBox="0 0 24 24" aria-label="Plazo mínimo"><rect x="5" y="11" width="14" height="9" rx="2" fill="currentColor"/><path d="M8 11V8a4 4 0 0 1 8 0v3" fill="none" stroke="currentColor" stroke-width="2"/></svg>`;

function lineas(series, alto = 150) {
  // series: [{puntos:[[x,y]], color, ancho, relleno}]
  const todos = series.flatMap(s => s.puntos);
  if (Math.max(...series.map(s => s.puntos.length)) < 2) return `<div class="vacio" style="height:${alto}px;display:grid;place-items:center">La gráfica se irá llenando cada día</div>`;
  const xs = todos.map(p => p[0]), ys = todos.map(p => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const ancho = 340, pad = 6, h = alto - 2 * pad, rango = (y1 - y0) || 1;
  const X = x => pad + (x - x0) / ((x1 - x0) || 1) * (ancho - 2 * pad);
  const Y = y => pad + (1 - (y - y0) / rango) * h;
  let svg = `<svg viewBox="0 0 ${ancho} ${alto}" preserveAspectRatio="none">`;
  for (const s of series) {
    if (s.puntos.length < 2) continue;
    const d = s.puntos.map((p, i) => `${i ? "L" : "M"}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join("");
    if (s.relleno) svg += `<path d="${d}L${X(s.puntos.at(-1)[0])},${alto}L${X(s.puntos[0][0])},${alto}Z" fill="${s.color}" opacity=".12"/>`;
    svg += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="${s.ancho || 2}" stroke-linejoin="round" stroke-linecap="round" ${s.discontinua ? 'stroke-dasharray="4 4"' : ""} vector-effect="non-scaling-stroke"/>`;
  }
  return svg + `</svg>`;
}

function barraRango(precio, bajo, vr, alto) {
  if (!vr || !bajo || !alto || !precio) return "";
  const min = Math.min(bajo, precio) * 0.95, max = Math.max(alto, precio) * 1.05;
  const pos = v => ((v - min) / (max - min) * 100).toFixed(1) + "%";
  return `<div class="rango"><div class="rango-barra">
      <span class="vr" style="left:${pos(vr)}" title="Valor razonable"></span>
      <span class="pr" style="left:${pos(precio)}" title="Precio"></span></div>
    <div class="rango-textos"><span>Bajo ${num(bajo)}</span><span><b class="sube">Valor ${num(vr)}</b></span><span>Alto ${num(alto)}</span></div></div>`;
}

// ---------- Cartera ----------
async function verCartera() {
  const [r, serie] = await Promise.all([api("/api/resumen"), api("/api/serie")]);
  estado.resumen = r;
  $("#demo").hidden = !r.demo;
  if (r.valor == null) {
    vista.innerHTML = `<div class="tarjeta vacio"><p><b>Todavía no hay cartera.</b></p>
      <p>La primera actualización descarga los datos de unas 750 acciones de EE. UU. y Europa. Tarda entre 20 y 40 minutos; después solo se renuevan los datos caducados.</p>
      ${ESTATICO ? `<p>Se está preparando en GitHub. Vuelve a abrir la app en un rato.</p>` : `<button class="boton" onclick="actualizar(true)">Descargar datos y hacer la primera selección</button>`}</div>` + avisoLegal();
    return;
  }
  const rent = r.valor / r.capital_inicial - 1;
  const rentIdx = r.indice ? r.indice / r.capital_inicial - 1 : null;
  const dif = rentIdx == null ? null : rent - rentIdx;
  const prox = dias(new Date().toISOString().slice(0, 10), r.proxima_revision);
  const pts = serie.map(s => [new Date(s.fecha).getTime(), s.valor / r.capital_inicial - 1]);
  const ptsIdx = serie.filter(s => s.indice).map(s => [new Date(s.fecha).getTime(), s.indice / r.capital_inicial - 1]);
  const enCartera = r.posiciones.length;
  vista.innerHTML = `
    <div class="tarjeta">
      <div class="valor-label">Cartera simulada · desde ${fecha(r.inicio, true)}</div>
      <div class="valor">${eur(r.valor)}</div>
      <div class="variacion"><span class="${clase(rent)}">${pct(rent, 2)}</span>
        ${dif == null ? "" : `<span class="chip ${dif >= 0 ? "bien" : "mal"}">${pct(dif, 1)} vs ${esc(r.nombre_indice)}</span>`}</div>
      <div class="grafico">${lineas([{ puntos: ptsIdx, color: "var(--indice)", ancho: 1.6, discontinua: true },
                                     { puntos: pts, color: "var(--acento)", ancho: 2.4, relleno: true }])}</div>
      <div class="leyenda"><span><i style="background:var(--acento)"></i>Radar</span><span><i style="background:var(--indice)"></i>${esc(r.nombre_indice)} ${pct(rentIdx, 2)}</span></div>
    </div>
    <div class="datos3">
      <div class="dato"><span>Posiciones</span><b>${enCartera} / ${r.max_posiciones}</b></div>
      <div class="dato"><span>Liquidez</span><b>${pct(r.liquidez / r.valor, 0, false)}</b></div>
      <div class="dato"><span>Próx. revisión</span><b>${prox <= 0 ? "Hoy" : prox === 1 ? "Mañana" : "En " + prox + " d"}</b></div>
    </div>
    <div class="seccion"><h2>Posiciones</h2><small>${r.n_pasan} de ${r.n_universo} pasan los filtros</small></div>
    <div class="lista">${enCartera ? r.posiciones.map(filaPosicion).join("") : `<div class="vacio">Ninguna acción cumple ahora todos los filtros con potencial suficiente. La cartera espera en liquidez.</div>`}</div>
    ${r.liquidez / r.valor > 0.3 && enCartera ? `<p class="tenue" style="margin:10px 6px;font-size:13px">La liquidez es alta porque pocas acciones cumplen a la vez todos los filtros, el potencial mínimo y la regla de pasar dos revisiones seguidas. Es intencionado: no se compra por comprar.</p>` : ""}
    ${avisoLegal()}`;
}

function filaPosicion(p) {
  const estadoTxt = p.alerta ? `<span class="chip mal">−20 % desde la compra</span>` : p.pasa === false ? `<span class="chip aviso">Ya no pasa filtros</span>` : "";
  return `<button class="fila" onclick="abrirAccion('${esc(p.ticker)}')">
    <div class="avatar">${iniciales(p.ticker)}</div>
    <div class="cuerpo"><div class="nombre">${esc(p.nombre)}</div>
      <div class="meta">${esc(p.ticker)} · ${p.dias} d${p.bloqueada ? candado : ""} · peso ${pct(p.peso, 0, false)}</div>${estadoTxt ? `<div class="chips">${estadoTxt}</div>` : ""}</div>
    <div class="fin"><b class="${clase(p.rentabilidad)}">${pct(p.rentabilidad)}</b><small>${eur(p.valor_eur)}</small></div></button>`;
}

// ---------- Picks ----------
async function verPicks() {
  const [r, rk, h] = await Promise.all([api("/api/resumen"), api("/api/ranking"), api("/api/historial")]);
  const u = r.ultima_revision;
  const enCartera = new Set(r.posiciones.map(p => p.ticker));
  const candidatas = rk.acciones.filter(a => a.pasa && !enCartera.has(a.ticker) && (a.potencial ?? -1) >= 0.10).slice(0, 5);
  let html = `<div class="seccion"><h2>${u ? "Revisión del " + fecha(u.fecha) : "Sin revisiones"}</h2><small>Próxima: ${fecha(r.proxima_revision)}</small></div>`;
  if (u) {
    html += u.compras.length ? u.compras.map(c => tarjetaPick(c, rk.acciones.find(a => a.ticker === c.ticker))).join("")
      : `<div class="tarjeta vacio">En esta revisión no ha entrado ninguna acción nueva.</div>`;
    const abiertas = h.picks.filter(x => !x.fecha_salida && !u.compras.some(c => c.ticker === x.ticker)).slice(0, 6);
    if (abiertas.length) html += `<div class="seccion"><h2>Picks anteriores en cartera</h2></div><div class="lista">${abiertas.map(x => `
      <button class="fila" onclick="abrirAccion('${esc(x.ticker)}')"><div class="avatar">${iniciales(x.ticker)}</div>
        <div class="cuerpo"><div class="nombre">${esc(x.nombre)}</div><div class="meta">Entró el ${fecha(x.fecha_entrada)} con potencial ${pct(x.potencial_entrada, 0)}</div></div>
        <div class="fin"><b class="${clase(x.rentabilidad)}">${pct(x.rentabilidad)}</b><small>desde entonces</small></div></button>`).join("")}</div>`;
    if (u.ventas.length) {
      html += `<div class="seccion"><h2>Salen de la cartera</h2></div>` + u.ventas.map(v => `
        <div class="tarjeta pick venta"><div class="pick-cabeza"><div class="avatar">${iniciales(v.ticker)}</div>
          <div class="cuerpo"><div class="nombre">${esc(v.nombre)}</div><div class="meta suave">${esc(v.ticker)} · ${v.dias} días en cartera</div></div>
          <b class="${clase(v.rentabilidad)}">${pct(v.rentabilidad)}</b></div><p class="motivo">${esc(v.motivo)}</p></div>`).join("");
    }
  }
  html += `<div class="seccion"><h2>En la recámara</h2><small>Pasan todo, aún fuera</small></div>`;
  html += candidatas.length ? `<div class="lista">${candidatas.map(filaRanking).join("")}</div>`
    : `<div class="tarjeta vacio">No hay más acciones que cumplan todo con potencial de al menos un 10 %.</div>`;
  html += `<p class="tenue" style="margin:12px 6px;font-size:13px">Para entrar, una acción debe pasar todos los filtros en dos revisiones seguidas y tener un potencial de al menos un 10 %. Como mucho entran 3 nuevas por revisión y 3 por sector.</p>`;
  vista.innerHTML = html + avisoLegal();
}

function tarjetaPick(c, a) {
  a = a || {};
  const p = a.puntos || {};
  return `<button class="tarjeta pick" style="display:block;width:100%;text-align:left" onclick="abrirAccion('${esc(c.ticker)}')">
    <div class="pick-cabeza">${anillo(c.puntos ? Math.round(c.puntos) : p.total)}
      <div class="cuerpo"><div class="nombre">${esc(c.nombre)}</div><div class="suave" style="font-size:13px">${esc(c.ticker)} · ${sector(a.sector)} · ${esc(a.region || "")}</div></div>
      <span class="chip bien">${pct(c.potencial, 0)}</span></div>
    ${barraRango(a.precio, a.bajo, a.valor_razonable, a.alto)}
    <p class="motivo">${esc(c.motivo)}</p>
    <div class="cinta">${chipsPuntos(p)}</div></button>`;
}

function chipsPuntos(p) {
  const n = { calidad: "Calidad", valoracion: "Valoración", momentum: "Momentum", fondos: "Fondos" };
  return Object.entries(n).filter(([k]) => p[k] != null).map(([k, t]) =>
    `<span class="chip ${p[k] >= 70 ? "bien" : p[k] < 35 ? "mal" : ""}">${t} ${p[k]}</span>`).join("");
}

// ---------- Radar ----------
async function verRadar() {
  const rk = await api("/api/ranking");
  estado.ranking = rk;
  pintarRadar();
}

function pintarRadar() {
  const rk = estado.ranking, q = estado.busqueda.toLowerCase();
  let filas = rk.acciones;
  const nPasan = filas.filter(a => a.pasa).length;
  if (estado.filtroRadar === "pasan") filas = filas.filter(a => a.pasa);
  if (q) filas = filas.filter(a => (a.nombre + " " + a.ticker).toLowerCase().includes(q));
  const limite = filas.slice(0, 150);
  vista.innerHTML = `
    <div class="segmentos">
      <button class="${estado.filtroRadar === "pasan" ? "activa" : ""}" onclick="estado.filtroRadar='pasan';pintarRadar()">Pasan filtros · ${nPasan}</button>
      <button class="${estado.filtroRadar === "todas" ? "activa" : ""}" onclick="estado.filtroRadar='todas';pintarRadar()">Todas · ${rk.acciones.length}</button></div>
    <input class="buscar" placeholder="Buscar empresa o ticker" value="${esc(estado.busqueda)}" oninput="estado.busqueda=this.value;clearTimeout(window._b);window._b=setTimeout(pintarRadar,250)">
    <div class="seccion"><h2>${estado.filtroRadar === "pasan" ? "Ranking de calidad" : "Universo"}</h2><small>Datos del ${fecha(rk.fecha)}</small></div>
    <div class="lista">${limite.length ? limite.map(filaRanking).join("") : `<div class="vacio">Nada que mostrar.</div>`}</div>
    ${filas.length > limite.length ? `<p class="tenue" style="text-align:center;font-size:13px">y ${filas.length - limite.length} más: busca por nombre</p>` : ""}
    ${avisoLegal()}`;
  const campo = vista.querySelector(".buscar");
  if (q && campo) { campo.focus(); campo.setSelectionRange(campo.value.length, campo.value.length); }
}

function filaRanking(a) {
  const meta = a.pasa ? `${esc(a.ticker)} · ${sector(a.sector)}${a.n_fondos ? ` · ${a.n_fondos} gestora${a.n_fondos > 1 ? "s" : ""}` : ""}`
    : `${esc(a.ticker)} · falla ${a.fallos.length}: ${esc(a.fallos[0] || "")}`;
  return `<button class="fila" onclick="abrirAccion('${esc(a.ticker)}')">
    ${a.puesto ? `<span class="puesto">${a.puesto}</span>` : ""}
    ${anillo(a.puntos?.total != null ? Math.round(a.puntos.total) : null)}
    <div class="cuerpo"><div class="nombre">${esc(a.nombre)}</div><div class="meta">${meta}</div></div>
    <div class="fin"><b class="${clase(a.potencial)}">${pct(a.potencial, 0)}</b><small>potencial</small></div></button>`;
}

// ---------- Historial ----------
async function verHistorial() {
  const h = await api("/api/historial");
  const cerrados = h.picks.filter(p => p.fecha_salida && p.rentabilidad != null);
  const aciertos = cerrados.filter(p => p.rentabilidad > 0).length;
  vista.innerHTML = `
    <div class="datos3">
      <div class="dato"><span>Picks</span><b>${h.picks.length}</b></div>
      <div class="dato"><span>Cerrados</span><b>${cerrados.length}</b></div>
      <div class="dato"><span>Con ganancia</span><b>${cerrados.length ? pct(aciertos / cerrados.length, 0, false) : "—"}</b></div></div>
    <div class="seccion"><h2>Todos los picks</h2><small>Precio en euros</small></div>
    <div class="lista">${h.picks.length ? h.picks.map(p => `
      <button class="fila" onclick="abrirAccion('${esc(p.ticker)}')"><div class="avatar">${iniciales(p.ticker)}</div>
        <div class="cuerpo"><div class="nombre">${esc(p.nombre)}</div>
          <div class="meta">${fecha(p.fecha_entrada)}${p.fecha_salida ? " → " + fecha(p.fecha_salida) : " · en cartera"} · potencial ${pct(p.potencial_entrada, 0)}</div></div>
        <div class="fin"><b class="${clase(p.rentabilidad)}">${pct(p.rentabilidad)}</b><small>${p.fecha_salida ? "cerrado" : "abierto"}</small></div></button>`).join("")
      : `<div class="vacio">Aún no hay picks.</div>`}</div>
    <div class="seccion"><h2>Revisiones</h2></div>
    <div class="lista linea-tiempo">${h.revisiones.map(r => `
      <div class="fila"><div class="avatar">${new Date(r.fecha + "T12:00").getDate()}</div>
        <div class="cuerpo"><div class="nombre">${fecha(r.fecha, true)}</div>
          <div class="meta">${r.compras.length} entran · ${r.ventas.length} salen · ${r.n_pasan} de ${r.n_universo} pasan</div>
          ${r.compras.length ? `<div class="meta sube">+ ${r.compras.map(c => esc(c.ticker)).join(", ")}</div>` : ""}
          ${r.ventas.length ? `<div class="meta baja">− ${r.ventas.map(c => esc(c.ticker)).join(", ")}</div>` : ""}</div>
        <div class="fin"><b>${eur(r.valor)}</b></div></div>`).join("") || `<div class="vacio">Sin revisiones.</div>`}</div>
    ${avisoLegal()}`;
}

// ---------- Ficha de acción ----------
const FORMATOS = {
  pct: v => pct(v, 1, false), x: v => v == null ? "—" : num(v, 1) + "x", int: v => v ?? "—",
  eur: v => v == null ? "—" : nf(1).format(v / 1e9) + " mil M€", bool: v => v ? "Sí" : "No", txt: v => esc(v),
};
const UMBRAL = { pct: (v, k) => (k === "dilucion" ? "≤ " : "≥ ") + pct(v, 0, false), x: (v, k) => (k === "deuda" ? "< " : "> ") + num(v, 0) + "x",
  int: v => "≥ " + v, eur: v => "≥ " + nf(0).format(v / 1e9) + " mil M€", bool: () => "todos los años", txt: v => esc(v) };

async function abrirAccion(tk) {
  const a = await api("/api/accion/" + encodeURIComponent(tk));
  $("#hojaTitulo").textContent = a.ticker;
  const p = a.puntos || {};
  const serie = (a.serie || []).map(([f, v]) => [new Date(f).getTime(), v]);
  const rent1a = serie.length > 1 ? serie.at(-1)[1] / serie[0][1] - 1 : null;
  const NOMBRES = { dcf: "Flujo de caja descontado", multiplos: "Múltiplos de su sector", valor_libros: "Valor en libros ajustado por ROE",
    per: "PER medio de su sector", analistas: "Objetivo de analistas" };
  const metodos = Object.fromEntries(Object.keys(a.metodos || { dcf: 0, multiplos: 0, analistas: 0 }).map(k => [k, NOMBRES[k] || k]));
  const factor = a.precio && a.precio_eur ? a.precio / a.precio_eur : 1;
  $("#hojaCuerpo").innerHTML = `
    <div class="tarjeta">
      <div class="cab-accion">${anillo(p.total != null ? Math.round(p.total) : null, true)}
        <div><h1>${esc(a.nombre)}</h1><div class="suave">${sector(a.sector)} · ${esc(a.pais || a.region)}</div>
        <div class="cinta" style="margin-top:8px">${a.pasa ? `<span class="chip bien">Pasa los ${a.filtros.length} filtros</span>` : `<span class="chip mal">Falla ${a.fallos.length} filtro${a.fallos.length > 1 ? "s" : ""}</span>`}
          ${a.puesto ? `<span class="chip">Puesto ${a.puesto}</span>` : ""}${a.posicion ? `<span class="chip bien">En cartera</span>` : ""}</div></div></div>
      <div class="precio">${num(a.precio)} <span class="suave" style="font-size:16px">${esc(a.moneda)}</span></div>
      <div class="suave">${rent1a != null ? `<span class="${clase(rent1a)}">${pct(rent1a)}</span> en un año` : ""}</div>
      <div class="grafico">${lineas([{ puntos: serie, color: "var(--acento)", ancho: 2, relleno: true }], 120)}</div>
    </div>
    ${a.motivo ? `<div class="tarjeta"><b>Por qué</b><p class="motivo" style="margin-top:6px">${esc(a.motivo)}</p></div>` : ""}

    <div class="seccion"><h2>Puntuación</h2><small>Percentil frente al universo</small></div>
    <div class="tarjeta copo">${copo(p)}<div class="barras-p">${["calidad", "valoracion", "momentum", "analistas", "fondos"].map(k => `
      <div class="item"><span>${{ calidad: "Calidad", valoracion: "Valoración", momentum: "Momentum", analistas: "Analistas", fondos: "Fondos" }[k]}</span><b>${p[k] ?? "—"}</b></div>
      <div class="pista"><i style="width:${p[k] ?? 0}%"></i></div>`).join("")}</div></div>

    <div class="seccion"><h2>Valor razonable</h2><small>${a.potencial != null ? `Potencial <b class="${clase(a.potencial)}">${pct(a.potencial, 0)}</b>` : "Datos insuficientes"}</small></div>
    <div class="tarjeta">${barraRango(a.precio, a.bajo, a.valor_razonable, a.alto)}
      <table class="tabla" style="margin-top:12px">${Object.entries(metodos).map(([k, t]) => `<tr><td>${t}</td><td>${a.metodos?.[k] ? num(a.metodos[k] * factor) + " " + esc(a.moneda) : "—"}</td></tr>`).join("")}</table>
      ${a.discrepancia ? `<p class="chip aviso" style="margin-top:10px">Los métodos discrepan mucho: tómalo con cautela</p>` : ""}
      <p class="tenue" style="font-size:12.5px;margin:10px 0 0">El valor razonable es la mediana de los métodos disponibles. Es una estimación con mucha incertidumbre, no un precio objetivo.</p></div>

    <div class="seccion"><h2>Filtros de calidad</h2><small>Hay que pasarlos todos</small></div>
    <div class="tarjeta">${a.filtros.map(c => `<div class="check"><span class="marca-ok ${c.ok ? "si" : "no"}">${c.ok ? "✓" : "✕"}</span>
      <div class="cuerpo">${esc(c.nombre)}<small>Mínimo: ${UMBRAL[c.formato]?.(c.umbral, c.clave) ?? esc(c.umbral)}</small></div>
      <div class="fin">${(FORMATOS[c.formato] || String)(c.valor)}</div></div>`).join("")}</div>

    <div class="seccion"><h2>Gestoras que la tienen</h2><small>${a.fondos?.length ? "Según su último informe" : ""}</small></div>
    <div class="tarjeta">${a.fondos?.length ? a.fondos.map(f => `<div class="check"><span class="marca-ok si">${{ nueva: "★", sube: "↑", baja: "↓" }[f.cambio] || "•"}</span>
      <div class="cuerpo">${esc(f.gestora)}<small>${f.fuente === "13F" ? "Formulario 13F" : f.fuente === "manual" ? "Cartera publicada" : "Demo"} · ${fecha(f.fecha, true)}</small></div>
      <div class="fin">${f.peso ? pct(f.peso, 1, false) : ""}<small>${{ nueva: "posición nueva", sube: "aumenta", baja: "reduce", igual: "mantiene" }[f.cambio] || ""}</small></div></div>`).join("")
      : `<p class="suave" style="margin:0">Ninguna de las gestoras seguidas la tiene en su último informe publicado. Los 13F solo cubren acciones cotizadas en EE. UU.</p>`}</div>

    <div class="seccion"><h2>Otras métricas</h2></div>
    <div class="tarjeta"><table class="tabla">
      ${filaM("Margen bruto medio", pct(a.metricas?.margen_bruto, 1, false))}
      ${filaM("Margen operativo", pct(a.metricas?.margen_operativo, 1, false))}
      ${filaM("Crecimiento caja libre", pct(a.metricas?.crecimiento_fcf, 1))}
      ${filaM("Momentum 12-1 meses", pct(a.metricas?.momentum, 1))}
      ${filaM("Revisión del BPA (90 días)", pct(a.metricas?.revision_eps, 1))}
      ${filaM("Recomendación media (1 compra, 5 venta)", num(a.metricas?.recomendacion, 1))}
      ${filaM("Analistas que la cubren", a.n_analistas ?? "—")}</table></div>
    ${a.picks?.length ? `<div class="seccion"><h2>En el historial</h2></div><div class="lista">${a.picks.map(h => `<div class="fila"><div class="cuerpo">
      <div class="nombre">Entró el ${fecha(h.fecha_entrada, true)}</div><div class="meta">${h.fecha_salida ? "Salió el " + fecha(h.fecha_salida, true) + ": " + esc(h.motivo_salida) : "Sigue en cartera"}</div></div>
      <div class="fin"><b class="${clase(h.rentabilidad)}">${pct(h.rentabilidad ?? a.posicion?.rentabilidad)}</b></div></div>`).join("")}</div>` : ""}
    ${a.descripcion ? `<div class="seccion"><h2>Sobre la empresa</h2></div><div class="tarjeta suave" style="font-size:14px">${esc(a.descripcion)}${a.descripcion.length >= 600 ? "…" : ""}</div>` : ""}
    ${avisoLegal()}`;
  const hoja = $("#hoja");
  hoja.hidden = false;
  hoja.scrollTop = 0;
  history.pushState({ hoja: tk }, "");
}

const filaM = (t, v) => `<tr><td>${t}</td><td>${v}</td></tr>`;

function copo(p) {
  const ejes = ["calidad", "valoracion", "momentum", "analistas", "fondos"], etiquetas = ["Calidad", "Valor", "Moment.", "Analistas", "Fondos"];
  const c = 100, r = 70, ang = i => -Math.PI / 2 + i * 2 * Math.PI / ejes.length;
  const punto = (i, v) => [c + Math.cos(ang(i)) * r * v, c + Math.sin(ang(i)) * r * v];
  let s = `<svg viewBox="-22 -6 244 212">`;
  for (const k of [0.33, 0.66, 1]) s += `<polygon points="${ejes.map((_, i) => punto(i, k).join(",")).join(" ")}" fill="none" stroke="var(--linea)"/>`;
  const pts = ejes.map((e, i) => punto(i, (p[e] ?? 0) / 100).join(",")).join(" ");
  s += `<polygon points="${pts}" fill="var(--acento)" fill-opacity=".25" stroke="var(--acento)" stroke-width="2" stroke-linejoin="round"/>`;
  etiquetas.forEach((t, i) => { const [x, y] = punto(i, 1.27); s += `<text x="${x}" y="${y + 4}" text-anchor="middle" font-size="12" fill="var(--suave)">${t}</text>`; });
  return s + `</svg>`;
}

const avisoLegal = () => `<p class="aviso-legal">Herramienta personal de análisis con datos de Yahoo Finance y la SEC, que pueden tener errores o retrasos. No es asesoramiento financiero ni una recomendación de compra o venta.</p>`;

// ---------- navegación y actualización ----------
const TITULOS = { cartera: "Cartera", picks: "Picks", radar: "Radar", historial: "Historial" };
const VISTAS = { cartera: verCartera, picks: verPicks, radar: verRadar, historial: verHistorial };

async function ir(tab) {
  estado.tab = tab;
  document.querySelectorAll(".pestanas button").forEach(b => b.classList.toggle("activa", b.dataset.tab === tab));
  $("#titulo").textContent = TITULOS[tab];
  try { await VISTAS[tab](); }
  catch (e) { vista.innerHTML = `<div class="tarjeta vacio">No se pudo cargar: ${esc(e.message)}</div>`; }
  window.scrollTo(0, 0);
}

function cerrarHoja() { $("#hoja").hidden = true; }

async function actualizar(revisar = false) {
  if (ESTATICO) {
    if (confirm("Los datos se actualizan solos cada día laborable. ¿Abrir GitHub para lanzar una revisión ahora? Tarda entre 20 y 40 minutos."))
      location.href = `https://github.com/${ESTATICO.repo}/actions/workflows/revisar.yml`;
    return;
  }
  if (!revisar && !confirm("¿Actualizar los datos? Si hoy toca revisión, también se revisará la cartera.")) return;
  await api("/api/actualizar", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ revisar }) });
  vigilar();
}

async function vigilar() {
  const t = await api("/api/tarea");
  $("#progreso").hidden = !t.activa;
  $("#progresoTexto").textContent = t.mensaje || "Actualizando";
  if (t.activa) setTimeout(vigilar, 1500);
  else { if (t.error) alert("Error al actualizar: " + t.error); ir(estado.tab); }
}

document.querySelectorAll(".pestanas button").forEach(b => b.addEventListener("click", () => ir(b.dataset.tab)));
$("#cerrarHoja").addEventListener("click", () => history.back());
$("#btnActualizar").addEventListener("click", () => actualizar(false));
window.addEventListener("popstate", cerrarHoja);
ir("cartera");
api("/api/tarea").then(t => { if (t.activa) vigilar(); });
