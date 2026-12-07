"use strict";
// ===== Configuración =====
const $ = s => document.querySelector(s);
// Plotly puede no cargar (CDN bloqueado): la animación y la curva x(t) en canvas NO dependen de él
const PL = {react: (...a) => typeof Plotly !== "undefined" && Plotly.react(...a),
  restyle: (...a) => typeof Plotly !== "undefined" && Plotly.restyle(...a),
  relayout: (...a) => typeof Plotly !== "undefined" && Plotly.relayout(...a),
  resize: (...a) => typeof Plotly !== "undefined" && Plotly.Plots.resize(...a)};
const API = {sim: document.body.dataset.sim, exp: document.body.dataset.exp, cmp: document.body.dataset.cmp};
const PARAMS = [  // límites de los sliders; los inputs numéricos aceptan cualquier valor válido
  {id: "m",  name: "MASA",                unit: "kg",    min: 0.1, max: 10,  step: 0.1,  def: 1},
  {id: "k",  name: "RIGIDEZ DEL RESORTE", unit: "N/m",   min: 1,   max: 200, step: 1,    def: 20},
  {id: "b",  name: "AMORTIGUAMIENTO",     unit: "N·s/m", min: 0,   max: 40,  step: 0.1,  def: 2},
  {id: "x0", name: "POSICIÓN INICIAL",    unit: "m",     min: -0.3, max: 0.3, step: 0.01, def: 0.1},
  {id: "v0", name: "VELOCIDAD INICIAL",   unit: "m/s",   min: -2,  max: 2,   step: 0.05, def: 0}];
const REGLAS = {m: v => v > 0 || "m debe ser mayor que 0", k: v => v > 0 || "k debe ser mayor que 0",
                b: v => v >= 0 || "b no puede ser negativo"};
const TEXTO = {
  sub: "Oscila cruzando el equilibrio varias veces mientras la amplitud decae con la envolvente e^(−βt).",
  critico: "Regresa al equilibrio en el menor tiempo posible sin oscilar: ajuste ideal de una suspensión.",
  sobre: "Retorno lento y suave, sin cruzar el equilibrio: la suspensión se siente dura y tarda en recuperarse.",
  sin: "No hay disipación: amplitud y energía se mantienen constantes (movimiento armónico simple)."};
const NA = "No aplica";
const fmt = v => v === 0 ? "0" : (Math.abs(v) >= 1e4 || Math.abs(v) < 1e-3) ? v.toExponential(2) : String(+v.toPrecision(5));

// ===== Estado =====
let D = null, play = false, tSim = 0, last = 0, speed = 1, raf = 0, gain = 1, dur = 8, acc = "#00c8ff";
let tab = "resp", historial = [];
let NT = [], NX = [], AT = [], AX = [], AE = null, CV = {lo: -1, hi: 1}, STEP = 1, SD = 1;   // muestras numéricas y curva activa (decimadas solo para dibujar)
const ctx = $("#anim").getContext("2d");

// ===== Parámetros: inputs + sliders sincronizados =====
PARAMS.forEach(p => {
  const r = document.createElement("div"); r.className = "param";
  r.innerHTML = `<div class="ph"><label for="n_${p.id}">${p.name}</label><button class="reset" data-r="${p.id}" title="Restablecer">↺</button></div>
   <div class="pi"><input id="n_${p.id}" type="number" step="${p.step}" value="${p.def}"><span class="unit">${p.unit}</span></div>
   <input id="s_${p.id}" type="range" min="${p.min}" max="${p.max}" step="${p.step}" value="${p.def}"><div class="hint" id="h_${p.id}"></div>`;
  $("#params").append(r);
  $(`#s_${p.id}`).oninput = e => { $(`#n_${p.id}`).value = e.target.value; programar(); };
  $(`#n_${p.id}`).oninput = e => { $(`#s_${p.id}`).value = e.target.value; programar(); };
  r.querySelector(".reset").onclick = () => { $(`#n_${p.id}`).value = $(`#s_${p.id}`).value = p.def; programar(); };
});
const leer = () => Object.fromEntries(PARAMS.map(p => [p.id, parseFloat($(`#n_${p.id}`).value)]));
function validar(P) {
  let ok = true;
  PARAMS.forEach(p => {
    const v = P[p.id], msg = !Number.isFinite(v) ? "Ingresa un número" : (REGLAS[p.id] ? REGLAS[p.id](v) : true);
    $(`#h_${p.id}`).textContent = msg === true ? "" : msg; $(`#n_${p.id}`).classList.toggle("bad", msg !== true);
    if (msg !== true) ok = false;
  });
  return ok;
}
const alerta = t => { const a = $("#alerta"); a.textContent = t || ""; a.style.display = t ? "block" : "none"; };
// Cambiar parámetros solo valida; la simulación se recalcula únicamente con INICIAR SIMULACIÓN
const programar = () => { if (validar(leer())) alerta(""); };

// ===== Llamada a la API (toda la física vive en Python) =====
async function simular(autoplay) {
  const P = leer();
  if (!validar(P)) { alerta("Corrige los parámetros marcados en rojo; no se ejecutó la simulación."); return; }
  try {
    const r = await fetch(API.sim, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(P)});
    const j = await r.json(); if (!r.ok) throw new Error(j.error || "Error del servidor");
    D = j; alerta("");
  } catch (e) { alerta(e.message); return; }
  pausar(); tSim = 0; render(); if (autoplay) iniciar();
}

// ===== Render de resultados y gráficas =====
const LAY = (xt, yt, extra = {}) => ({paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(5,9,20,.55)",
  font: {color: "#b8c6ee", family: "Rajdhani, sans-serif"}, margin: {l: 62, r: 16, t: 8, b: 44},
  xaxis: {title: xt, gridcolor: "#1b2a4d", zerolinecolor: "#3a4a7a"},
  yaxis: {title: yt, gridcolor: "#1b2a4d", zerolinecolor: "#3a4a7a", exponentformat: "e"},
  legend: {orientation: "h", y: 1.14}, ...extra});
const CFG = {displaylogo: false, responsive: true, scrollZoom: true};
const linea = (x, y, name, color, extra = {}) => ({x, y, name, mode: "lines", line: {color, width: 2.2}, ...extra});
const punto = (name, color, size = 11) => ({x: [0], y: [0], name, mode: "markers", marker: {color, size, line: {color: "#fff", width: 1.5}},
  selected: {marker: {opacity: 1}}, unselected: {marker: {opacity: 1}}});   // la selección no atenúa el marcador

function render() {
  const d = D.derivados, n = D.t.length, step = Math.ceil(n / 150);
  const sm = a => a.filter((_, i) => i % step === 0);
  document.body.dataset.regimen = D.regimen;
  if (typeof Plotly === "undefined") alerta("Plotly no se cargó (¿sin internet?): la animación y la curva x(t) funcionan; solo faltan las gráficas interactivas de abajo.");
  acc = getComputedStyle(document.body).getPropertyValue("--acc").trim() || "#00c8ff";
  gain = 90 / Math.max(...D.x.map(Math.abs), 1e-12);      // transformación visual: máx. 90 px, solo para dibujar
  dur = Math.min(Math.max(D.tf, 6), 20);                    // segundos reales de reproducción a 1x
  const E = D.env || [];
  const shapes = [{type: "line", xref: "paper", x0: 0, x1: 1, yref: "y", y0: 0, y1: 0, line: {color: "#6f7fb0", width: 1}}];
  if (d.ts_num != null) shapes.push({type: "line", xref: "x", x0: d.ts_num, x1: d.ts_num, yref: "paper", y0: 0, y1: 1, line: {color: "#a78bfa", width: 2, dash: "dot"}});
  ST.gx.base = shapes; ST.gv.base = []; ST.gx.sel = ST.gv.sel = null;   // formas base y selección nueva por corrida
  const dash = {color: "#7c3aed", dash: "dash", width: 1.5};
  // Curva activa: se dibuja de izquierda a derecha hasta el índice i actual (ver setFrame)
  STEP = step; NT = sm(D.t); NX = sm(D.x_num);
  SD = Math.ceil(n / 1200); AT = D.t.filter((_, i) => i % SD === 0); AX = D.x.filter((_, i) => i % SD === 0);
  AE = D.env ? D.env.filter((_, i) => i % SD === 0) : null;
  const ev = D.env ? Math.max(...D.env) : 0, hi0 = Math.max(0, ev, ...D.x), lo0 = Math.min(0, -ev, ...D.x), pad = (hi0 - lo0) * 0.08 || 1e-9;
  CV = {lo: lo0 - pad, hi: hi0 + pad};              // rango vertical de la curva en canvas (autoescala)
  PL.react("gx", [
    linea(D.t, D.x, "Referencia analítica (completa)", "rgba(0,200,255,.25)", {line: {color: "rgba(0,200,255,.25)", width: 1.5}}),   // 0
    {x: [NT[0]], y: [NX[0]], name: "Numérica RK45", mode: "markers", marker: {color: "#00e5a8", size: 5}, unselected: {marker: {opacity: 1}}},                              // 1 (progresiva)
    linea(D.t, E, "+E(t)", "#7c3aed", {line: dash}), linea(D.t, E.map(v => -v), "−E(t)", "#7c3aed", {line: dash}),                       // 2, 3
    linea([D.t[0]], [D.x[0]], "Respuesta activa x(t)", "#00c8ff", {line: {color: "#00c8ff", width: 3}}),                                // 4 (progresiva)
    punto("Instante actual", "#fff", 12)],                                                                                               // 5
    LAY("t (s)", "x (m)", {shapes, dragmode: "pan"}), cfgGrafica("gx"));
  PL.react("gv", [linea(D.t, D.v, "v(t)", "#6366f1"), punto("Instante actual", "#fff")], LAY("t (s)", "v (m/s)", {dragmode: "pan"}), cfgGrafica("gv"));
  PL.react("gp", [linea(D.x, D.v, "Trayectoria", "#00c8ff"), {x: [D.x[0]], y: [D.v[0]], name: "Inicio", mode: "markers", marker: {color: "#00e5a8", size: 10}},
    {x: [0], y: [0], name: "Equilibrio", mode: "markers", marker: {color: "#ff4d6d", size: 10, symbol: "diamond"}}, punto("Actual", "#a78bfa", 13)],
    LAY("x (m)", "v (m/s)"), CFG);
  PL.react("ge", [linea(D.t, D.Ec, "Ec", "#00c8ff"), linea(D.t, D.Ep, "Ep", "#a78bfa"),
    linea(D.t, D.Em, "Em = Ec + Ep", "#00e5a8", {line: {color: "#00e5a8", width: 3}}), punto("Actual", "#fff")], LAY("t (s)", "Energía (J)"), CFG);

  enlazarSeleccion("gx"); enlazarSeleccion("gv");
  const c = [["ω₀", fmt(d.w0), "rad/s"], ["β", fmt(d.beta), "s⁻¹"], ["ζ", fmt(d.zeta), ""], ["b crítico", fmt(d.bc), "N·s/m"],
    ["ω_d", d.wd == null ? NA : fmt(d.wd), "rad/s"], ["τ = 1/β", d.tau == null ? "∞ (sin decaimiento)" : fmt(d.tau), "s"],
    ["t_s (banda 2 %)", d.ts_num == null ? "Sin asentamiento" : fmt(d.ts_num), "s"], ["4/β (aprox.)", d.ts_aprox == null ? NA : fmt(d.ts_aprox), "s"],
    ["C (amplitud equiv.)", d.amp == null ? NA : fmt(d.amp), "m"], ["φ (fase inicial)", d.fase == null ? NA : fmt(d.fase), "rad"],
    ["Error máx.", d.error_max.toExponential(2), "m"]];
  $("#cards").innerHTML = c.map(([l, v, u]) => `<div class="card ${v === NA ? "na" : ""}"><small>${l}</small><b>${v}</b> <em>${v === NA || isNaN(+v) && v.length > 6 ? "" : u}</em></div>`).join("");
  $("#regimen").innerHTML = `<span class="tag">${D.etiqueta}</span><p class="small">${TEXTO[D.regimen]}</p>`;
  $("#zmark").style.left = (D.regimen === "critico" ? 50 : d.zeta < 1 ? d.zeta * 40 : 60 + Math.min((d.zeta - 1) / 2, 1) * 40) + "%";
  $("#zval").textContent = `ζ = ${fmt(d.zeta)}  ·  β = ζ·ω₀ ${d.beta_igual_zeta_w0 ? "✓" : "✗"}`;
  const k = Math.max(1, Math.floor(n / 14));
  $("#datos").innerHTML = D.t.filter((_, i) => i % k === 0).map((t, j) => { const i = j * k;
    return `<tr>${[t, D.x[i], D.x_num[i], D.v[i], D.Ec[i], D.Ep[i], D.Em[i], D.error[i]].map(v => `<td>${v.toExponential(3)}</td>`).join("")}</tr>`; }).join("");
  setFrame(0);
}

// ===== Frame compartido: bloque, marcadores, indicadores (mismo índice i de t[i], x[i], v[i]) =====
function setFrame(i) {
  if (!D) return;
  const t = D.t[i], x = D.x[i], v = D.v[i], em = D.Em[i];
  $("#rt").textContent = t.toFixed(2) + " s"; $("#rx").textContent = fmt(x) + " m";
  $("#rv").textContent = fmt(v) + " m/s"; $("#re").textContent = fmt(em) + " J";
  $("#ebar").style.width = (D.Em[0] > 0 ? 100 * em / D.Em[0] : 0) + "%";
  $("#rfk").textContent = fmt(D.Fk[i]) + " N"; $("#rfb").textContent = fmt(D.Fb[i]) + " N";   // calculadas en Python
  dibujar(x); curva(i);
  const mk = (id, ix, X, Y) => PL.restyle(id, {x: [[X]], y: [[Y]]}, [ix]);
  // Gráfica principal: la curva llega exactamente hasta (t[i], x[i]), igual que el bloque
  const ka = Math.floor(i / SD) + 1, kn = Math.floor(i / STEP) + 1;
  const ax = AT.slice(0, ka), ay = AX.slice(0, ka);
  if ((ka - 1) * SD !== i) { ax.push(t); ay.push(x); }
  PL.restyle("gx", {x: [ax, NT.slice(0, kn), [t]], y: [ay, NX.slice(0, kn), [x]]}, [4, 1, 5]);
  if (tab === "resp") mk("gv", 1, t, v); else if (tab === "fase") mk("gp", 3, x, v); else if (tab === "ener") mk("ge", 3, t, em);
}
// ===== Curva x(t) en canvas: se construye con el movimiento y termina siempre en (t[i], x[i]) =====
const ctx2 = $("#curva").getContext("2d");
function curva(i) {
  const c = ctx2, W = 560, H = 340, L = 62, R = 14, T = 14, B = 36, pw = W - L - R, ph = H - T - B;
  const lo = CV.lo, hi = CV.hi, span = (hi - lo) || 1e-9, tf = D.tf, t = D.t[i], x = D.x[i];
  const X = s => L + s / tf * pw, Y = v => T + (hi - v) / span * ph;
  const ka = Math.floor(i / SD) + 1, kn = Math.floor(i / STEP) + 1;
  const trazo = (A, B2, n, color, w, dash) => {          // polilínea de n puntos decimados
    c.beginPath(); c.setLineDash(dash || []); c.strokeStyle = color; c.lineWidth = w;
    for (let k = 0; k < n; k++) k ? c.lineTo(X(A[k]), Y(B2[k])) : c.moveTo(X(A[0]), Y(B2[0]));
    return c;
  };
  c.clearRect(0, 0, W, H); c.font = "11px JetBrains Mono, monospace"; c.lineWidth = 1; c.textAlign = "right";
  for (let k = 0; k <= 4; k++) {                          // cuadrícula y escala vertical
    const v = lo + span * k / 4, y = Y(v);
    c.strokeStyle = "#1b2a4d"; c.beginPath(); c.moveTo(L, y); c.lineTo(W - R, y); c.stroke();
    c.fillStyle = "#6f7fb0"; c.fillText(String(+v.toPrecision(2)), L - 6, y + 4);
  }
  c.textAlign = "center";
  for (let k = 0; k <= 5; k++) c.fillText(String(+(tf * k / 5).toPrecision(2)), X(tf * k / 5), H - 18);
  c.fillText("t (s)", L + pw / 2, H - 4);
  c.save(); c.translate(11, T + ph / 2); c.rotate(-Math.PI / 2); c.fillText("x (m)", 0, 0); c.restore();
  if (lo < 0 && hi > 0) {                                  // equilibrio x = 0
    c.setLineDash([6, 5]); c.strokeStyle = "#ff4d6d"; c.beginPath(); c.moveTo(L, Y(0)); c.lineTo(W - R, Y(0)); c.stroke();
    c.setLineDash([]); c.fillStyle = "#ff4d6d"; c.textAlign = "right"; c.fillText("x = 0", W - R - 2, Y(0) - 4);
  }
  const ts = D.derivados.ts_num;
  if (ts != null) { c.setLineDash([2, 4]); c.strokeStyle = "#a78bfa"; c.lineWidth = 2; c.beginPath(); c.moveTo(X(ts), T); c.lineTo(X(ts), T + ph); c.stroke();
    c.setLineDash([]); c.fillStyle = "#a78bfa"; c.textAlign = "left"; c.fillText("tₛ", X(ts) + 4, T + 12); }
  if (AE) { trazo(AT, AE, AT.length, "#7c3aed", 1.5, [6, 4]).stroke(); trazo(AT, AE.map(v => -v), AT.length, "#7c3aed", 1.5, [6, 4]).stroke(); }
  trazo(AT, AX, AT.length, "rgba(0,200,255,.25)", 1.5).stroke();   // referencia analítica completa (tenue)
  c.setLineDash([]); c.fillStyle = "#00e5a8";                        // puntos numéricos RK45 hasta el instante actual
  for (let k = 0; k < kn; k++) { c.beginPath(); c.arc(X(NT[k]), Y(NX[k]), 2.5, 0, 7); c.fill(); }
  trazo(AT, AX, ka, acc, 3).lineTo(X(t), Y(x)); c.stroke();          // respuesta activa: termina en el instante actual
  c.setLineDash([3, 4]); c.strokeStyle = "rgba(255,255,255,.45)"; c.lineWidth = 1; c.beginPath();   // guías del marcador a los ejes
  c.moveTo(X(t), T + ph); c.lineTo(X(t), Y(x)); c.lineTo(L, Y(x)); c.stroke(); c.setLineDash([]);
  c.shadowColor = acc; c.shadowBlur = 14; c.fillStyle = "#fff"; c.beginPath(); c.arc(X(t), Y(x), 6, 0, 7); c.fill(); c.shadowBlur = 0;
  c.fillStyle = acc; c.textAlign = "right"; c.fillText(`t = ${t.toFixed(2)} s   x = ${fmt(x)} m`, W - R - 4, T + 12);
}
function dibujar(x) {
  const c = ctx, W = 340, H = 340, cx = W / 2, yEq = 200, top = 24, yb = yEq - gain * x;
  c.clearRect(0, 0, W, H);
  c.font = "11px JetBrains Mono, monospace"; c.fillStyle = "#6f7fb0"; c.strokeStyle = "#2a3a6a"; c.lineWidth = 1;
  for (let k = -3; k <= 3; k++) { const y = yEq - k * 30; c.beginPath(); c.moveTo(50, y); c.lineTo(k ? 58 : 66, y); c.stroke(); c.fillText((k * 30 / gain).toFixed(3), 4, y + 4); }
  c.fillStyle = "#3a4a7a"; c.fillRect(cx - 140, top - 12, 280, 12);                       // soporte fijo
  c.setLineDash([6, 5]); c.strokeStyle = "#ff4d6d"; c.beginPath(); c.moveTo(70, yEq); c.lineTo(W - 20, yEq); c.stroke(); c.setLineDash([]);
  c.fillStyle = "#ff4d6d"; c.fillText("equilibrio x = 0", W - 100, yEq - 5);
  const sx = cx - 60, y0 = top + 8, y1 = yb - 25, N = 12;                                 // resorte (se deforma con x)
  c.strokeStyle = "#dbe5ff"; c.lineWidth = 3; c.beginPath(); c.moveTo(sx, top); c.lineTo(sx, y0);
  for (let k = 0; k < N; k++) c.lineTo(sx + (k % 2 ? -18 : 18), y0 + (k + .5) * (y1 - y0) / N);
  c.lineTo(sx, y1); c.stroke();
  const dx = cx + 60;                                                                      // amortiguador paralelo
  c.strokeStyle = "#9fb3ff"; c.lineWidth = 4; c.beginPath(); c.moveTo(dx, yb - 25); c.lineTo(dx, top + 34); c.stroke();
  c.fillStyle = "rgba(124,58,237,.3)"; c.strokeStyle = "#a78bfa"; c.lineWidth = 2; c.fillRect(dx - 13, top, 26, 56); c.strokeRect(dx - 13, top, 26, 56);
  const h = Math.max(0, Math.min(1, (yEq - yb) / 90 / 2 + .5));                            // sombra según altura
  c.fillStyle = `rgba(0,0,0,${.2 + .3 * h})`; c.beginPath(); c.ellipse(cx, H - 14, 50 + 20 * h, 7, 0, 0, 7); c.fill();
  c.shadowColor = acc; c.shadowBlur = 20; c.fillStyle = acc; c.fillRect(cx - 55, yb - 25, 110, 50); c.shadowBlur = 0;
  c.fillStyle = "#050914"; c.font = "700 16px Rajdhani, sans-serif"; c.textAlign = "center"; c.fillText("m", cx, yb + 5); c.textAlign = "left";
  c.font = "11px JetBrains Mono, monospace"; c.fillStyle = "#6f7fb0"; c.fillText(`escala visual: ${gain.toFixed(0)} px/m`, 14, H - 8);
}

// ===== Reproducción =====
function bucle(now) {
  tSim = Math.min(D.tf, tSim + (now - last) / 1000 * speed * D.tf / dur); last = now;
  setFrame(Math.round(tSim / D.tf * (D.t.length - 1)));
  if (tSim < D.tf && play) raf = requestAnimationFrame(bucle); else { play = false; etiquetaPausa(); }
}
function etiquetaPausa() {   // PAUSAR alterna con CONTINUAR cuando hay una corrida detenida a mitad
  $("#pause").textContent = !play && D && tSim > 0 && tSim < D.tf ? "▶ CONTINUAR" : "⏸ PAUSAR";
}
function iniciar() { if (!D) return; if (tSim >= D.tf) tSim = 0; if (!play) { play = true; last = performance.now(); raf = requestAnimationFrame(bucle); } etiquetaPausa(); }
function pausar() { play = false; cancelAnimationFrame(raf); etiquetaPausa(); }   // no recalcula
function parar() { pausar(); tSim = 0; setFrame(0); etiquetaPausa(); }            // vuelve a t=0, conserva datos
$("#run").onclick = () => simular(true);
$("#pause").onclick = () => { if (play) pausar(); else if (D && tSim > 0 && tSim < D.tf) iniciar(); };   // pausa o continúa desde el instante actual
$("#restart").onclick = () => { parar(); iniciar(); };   // REINICIAR (animación): repite la corrida actual desde t = 0
// REINICIAR (columna izquierda): reinicio general, restaura los valores predeterminados y deja todo como recién abierto
function reiniciarGeneral() {
  pausar();
  PARAMS.forEach(p => { $(`#n_${p.id}`).value = $(`#s_${p.id}`).value = p.def; });   // campos numéricos + sliders
  validar(leer()); alerta("");                                                       // limpia avisos de validación
  simular(false);                                                                    // recalcula con los valores por defecto, t = 0, sin reproducir
}
$("#restart2").onclick = reiniciarGeneral;
document.querySelectorAll(".sp").forEach(b => b.onclick = () => { speed = +b.dataset.s; document.querySelectorAll(".sp").forEach(x => x.classList.toggle("on", x === b)); });

// ===== Pestañas =====
const GRAF = {resp: "gv", fase: "gp", ener: "ge"};
document.querySelectorAll(".tab").forEach(b => b.onclick = () => {
  tab = b.dataset.t;
  document.querySelectorAll(".tab").forEach(x => x.classList.toggle("on", x === b));
  document.querySelectorAll(".tp").forEach(x => x.classList.toggle("on", x.id === "tp-" + tab));
  if (GRAF[tab]) { PL.resize(GRAF[tab]); if (D) setFrame(Math.round(tSim / D.tf * (D.t.length - 1))); }
});

// ===== Herramientas de las gráficas x(t) y RESPUESTA (misma lógica en ambas) =====
// Barra: Cámara | Pan | Box Select | Lasso Select | Zoom + | Zoom - | Home
const ST = {gx: {sel: null, base: [], ligada: false}, gv: {sel: null, base: [], ligada: false}};  // sel = {xmin, xmax, ymin, ymax, poly}
const FZ = 1.5;     // factor de zoom alrededor de una selección (sin selección: ×0.5 / ×2, como Plotly)

const formaSel = s => !s ? [] : [{type: s.poly ? "path" : "rect", xref: "x", yref: "y",
  ...(s.poly ? {path: "M" + s.poly.map(p => p.join(",")).join("L") + "Z"} : {x0: s.xmin, x1: s.xmax, y0: s.ymin, y1: s.ymax}),
  line: {color: "#00e5a8", width: 2, dash: "dash"}, fillcolor: "rgba(0,229,168,.12)"}];

function fijarSel(id, xs, ys, poly) {                        // guarda x_min, x_max, y_min, y_max y deja visible la zona
  const s = ST[id];
  s.sel = {xmin: Math.min(...xs), xmax: Math.max(...xs), ymin: Math.min(...ys), ymax: Math.max(...ys), poly: poly || null};
  PL.relayout(id, {shapes: [...s.base, ...formaSel(s.sel)]});
}
function limpiarSel(id) {                                    // olvida la selección y quita su recuadro/lazo
  ST[id].sel = null;
  PL.relayout(id, {shapes: ST[id].base, selections: []});
  PL.restyle(id, {selectedpoints: Array($("#" + id).data.length).fill(null)});
}
function enlazarSeleccion(id) {
  const gd = $("#" + id), s = ST[id];
  if (s.ligada || typeof Plotly === "undefined" || !gd.on) return;
  s.ligada = true;
  gd.on("plotly_selected", ev => {
    if (!ev) return;
    if (ev.range) fijarSel(id, ev.range.x, ev.range.y);                                           // Box Select
    else if (ev.lassoPoints) { const L = ev.lassoPoints; fijarSel(id, L.x, L.y, L.x.map((x, k) => [x, L.y[k]])); }   // Lasso
  });
  gd.on("plotly_relayout", ev => {      // respaldo: selección persistente de Plotly aunque no encierre puntos de datos
    if (!ev || !Object.keys(ev).some(k => k.startsWith("selections"))) return;
    const q = (gd.layout.selections || []).slice(-1)[0];
    if (!q) return;
    if (q.type === "rect") fijarSel(id, [q.x0, q.x1], [q.y0, q.y1]);
    else if (q.path) {
      const n = q.path.match(/-?\d*\.?\d+(?:e[-+]?\d+)?/gi).map(Number), xs = [], ys = [];
      n.forEach((v, k) => (k % 2 ? ys : xs).push(v));
      fijarSel(id, xs, ys, xs.map((x, k) => [x, ys[k]]));
    }
  });
  gd.on("plotly_deselect", () => limpiarSel(id));            // doble clic dentro del modo de selección
}
function modoSel(id, tipo) {                                 // 1.er clic: activa · 2.º clic: desactiva y limpia
  if ($("#" + id)._fullLayout.dragmode === tipo) { limpiarSel(id); PL.relayout(id, {dragmode: "pan"}); }
  else PL.relayout(id, {dragmode: tipo});
}
const rec = (rg, c, k) => { const h = (rg[1] - rg[0]) / 2 * k; return [c - h, c + h]; };   // rango recentrado en c, escalado ×k
function zoom(id, acercar) {
  const f = $("#" + id)._fullLayout, rx = f.xaxis.range, ry = f.yaxis.range, s = ST[id].sel;
  const vista = (x, y) => PL.relayout(id, {"xaxis.range": x, "yaxis.range": y});
  if (!s) { const k = acercar ? 0.5 : 2; return vista(rec(rx, (rx[0] + rx[1]) / 2, k), rec(ry, (ry[0] + ry[1]) / 2, k)); }
  const cx = (s.xmin + s.xmax) / 2, cy = (s.ymin + s.ymax) / 2;
  if (!acercar) return vista(rec(rx, cx, FZ), rec(ry, cy, FZ));                 // alejar alrededor de la zona, sin perder contexto
  const yaEnZona = rx[1] - rx[0] <= (s.xmax - s.xmin) * 1.01 && ry[1] - ry[0] <= (s.ymax - s.ymin) * 1.01;
  return yaEnZona ? vista(rec(rx, cx, 1 / FZ), rec(ry, cy, 1 / FZ))             // ya está en la zona: seguir acercando
                  : vista([s.xmin, s.xmax], [s.ymin, s.ymax]);                  // primer paso: exactamente el rango marcado
}
async function capturar(id) {                                // con selección: solo esa zona · sin selección: vista completa
  if (typeof Plotly === "undefined") return;
  const gd = $("#" + id), s = ST[id], f = gd._fullLayout;
  const opc = {format: "png", filename: id === "gx" ? "oscilla_xt" : "oscilla_respuesta", width: gd.offsetWidth, height: gd.offsetHeight, scale: 3};
  if (!s.sel) { try { await Plotly.downloadImage(gd, opc); } catch (e) { alerta("No se pudo capturar la imagen: " + e.message); } return; }
  const previo = {...(f.xaxis.autorange ? {"xaxis.autorange": true} : {"xaxis.range": [...f.xaxis.range]}),
                  ...(f.yaxis.autorange ? {"yaxis.autorange": true} : {"yaxis.range": [...f.yaxis.range]})};
  try {
    await Plotly.relayout(gd, {"xaxis.range": [s.sel.xmin, s.sel.xmax], "yaxis.range": [s.sel.ymin, s.sel.ymax], shapes: s.base, selections: []});
    await Plotly.downloadImage(gd, opc);                      // vista temporal = zona seleccionada, sin recuadro
  } catch (e) { alerta("No se pudo capturar la imagen: " + e.message); }
  finally { await Plotly.relayout(gd, {...previo, shapes: [...s.base, ...formaSel(s.sel)]}); }   // vuelve a la vista previa
}
function cfgGrafica(id) {                                    // barra de herramientas idéntica para ambas gráficas
  if (typeof Plotly === "undefined") return CFG;
  const I = Plotly.Icons;
  return {...CFG, modeBarButtons: [[
    {name: "Cámara", title: "Capturar la selección (o la gráfica visible si no hay selección)", icon: I.camera, click: () => capturar(id)},
    "pan2d",
    {name: "Box Select", title: "Selección rectangular (clic otra vez para quitarla)", icon: I.selectbox, attr: "dragmode", val: "select", click: () => modoSel(id, "select")},
    {name: "Lasso Select", title: "Selección libre (clic otra vez para quitarla)", icon: I.lasso, attr: "dragmode", val: "lasso", click: () => modoSel(id, "lasso")},
    {name: "Zoom +", title: "Acercar (usa la selección como referencia)", icon: I.zoom_plus, click: () => zoom(id, true)},
    {name: "Zoom -", title: "Alejar (usa la selección como referencia)", icon: I.zoom_minus, click: () => zoom(id, false)},
    "resetScale2d"]]};
}

// ===== Historial y exportación =====
const descargar = (blob, nombre) => { const a = Object.assign(document.createElement("a"), {href: URL.createObjectURL(blob), download: nombre}); a.click(); URL.revokeObjectURL(a.href); };
function pintarHistorial() {
  $("#hist").innerHTML = historial.map(h => `<tr><td>${h.n}</td><td>${fmt(h.b)}</td><td>${fmt(h.beta)}</td><td>${fmt(h.zeta)}</td><td style="text-align:left">${h.reg}</td><td>${h.ts == null ? "—" : fmt(h.ts)}</td></tr>`).join("");
}
$("#hadd").onclick = () => { if (!D) return; const d = D.derivados;
  historial.push({n: historial.length + 1, b: D.params.b, beta: d.beta, zeta: d.zeta, reg: D.etiqueta, ts: d.ts_num}); pintarHistorial(); };
$("#hclear").onclick = () => { historial = []; pintarHistorial(); };
// El servidor genera .xlsx (o CSV si falta openpyxl); la extensión se deduce del tipo de respuesta
async function exportar(url, cuerpo, base) {
  try {
    const r = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(cuerpo)});
    if (!r.ok) throw new Error((await r.json()).error || "Error del servidor");
    descargar(await r.blob(), base + ((r.headers.get("Content-Type") || "").includes("sheet") ? ".xlsx" : ".csv"));
  } catch (e) { alerta("No se pudo exportar: " + e.message); }
}
$("#hcsv").onclick = () => historial.length ? exportar(API.cmp, {runs: historial}, "comparacion_amortiguamiento")
  : alerta("El historial está vacío: usa AGREGAR AL HISTORIAL primero.");
$("#csv").onclick = () => D && exportar(API.exp, D.params, "resultados_oscilador");

simular(false);   // primera corrida con los valores por defecto