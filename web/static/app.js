"use strict";

const $ = (id) => document.getElementById(id);
const money = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 });
const millions = (value) => `$${(value / 1e6).toLocaleString("es-CO", { maximumFractionDigits: 1 })} M`;
const COST_NAMES = { fuel: "Combustible", tolls: "Peajes", loading: "Cargue", driver_pay: "Conductores", lunches: "Almuerzos" };
const FILTERS = { driver: "f-driver", plate: "f-plate", client: "f-client" };
const MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

const VIEWS = {
  fortnight: { name: "quincena", previous: "quincena anterior", article: "la", that: "esa" },
  month: { name: "mes", previous: "mes anterior", article: "el", that: "ese" },
};

let connectedAccounts = [];
let by = "fortnight";
let periods = [];
let selected = "";

// textContent, never innerHTML: names in the data cannot inject code into the page.
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

function svg(tag, attrs, text = "") {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  node.textContent = text;
  return node;
}

function periodName({ start, end }) {
  const [, month, day] = start.split("-");
  if (by === "month") return MONTHS[month - 1];
  return `${Number(day)}–${Number(end.slice(8))} ${MONTHS[month - 1]}`;
}

async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return response.json();
}

function addTip(node, text) {
  node.addEventListener("pointermove", (event) => {
    $("tip").textContent = text;
    $("tip").hidden = false;
    $("tip").style.left = `${Math.min(event.clientX + 14, innerWidth - $("tip").offsetWidth - 8)}px`;
    $("tip").style.top = `${event.clientY + 14}px`;
  });
  node.addEventListener("pointerleave", () => { $("tip").hidden = true; });
}

function change(percent, higherIsBetter) {
  if (percent === null) return el("span", { className: "muted", textContent: `Sin ${VIEWS[by].previous}` });
  if (percent === 0) return el("span", { className: "muted", textContent: `Igual que ${VIEWS[by].article} ${VIEWS[by].previous}` });
  const good = higherIsBetter === null ? "muted" : (percent > 0) === higherIsBetter ? "up" : "down";
  return el("span", { className: good, textContent: `${percent > 0 ? "▲" : "▼"} ${Math.abs(percent)} % vs. ${VIEWS[by].previous}` });
}

const pendingText = (count) => `${count} ${count === 1 ? "pendiente" : "pendientes"}`;

function renderTiles({ totals: now, margin, changes, expenses, after_expenses }) {
  const label = (key, name) => {
    if (key === "net") return `${name} · margen ${margin} %`;
    if (key === "trips" && now.pending) return `${name} · ${pendingText(now.pending)}`;
    return name;
  };
  const tiles = [
    ["Utilidad neta", "net", money.format(now.net), true],
    ["Ingresos", "gross", money.format(now.gross), true],
    ["Costos", "costs", money.format(now.costs), false],
    ["Viajes", "trips", now.trips, true],
  ];
  $("tiles").replaceChildren(...tiles.map(([name, key, value, higherIsBetter]) =>
    el("div", { className: "tile" },
      el("span", { className: "muted", textContent: label(key, name) }),
      el("strong", { textContent: value }),
      // More trips usually means more fuel, so a cost change is shown without judging it.
      change(changes[key], key === "costs" ? null : higherIsBetter))),
    el("div", { className: "tile" },
      el("span", { className: "muted", textContent: "Después de gastos de vehículos" }),
      el("strong", { textContent: money.format(after_expenses) }),
      el("span", { className: "muted", textContent: `Gastos pagados: ${money.format(expenses)}` })));
}

// Narrow columns put the month on a second line so labels never overlap.
function labelLines(period, band) {
  const name = periodName(period);
  return band < 80 ? name.split(" ") : [name];
}

function renderTrend() {
  const width = Math.max($("trend").clientWidth, 300);
  const [top, bottom] = [24, 206];
  const values = periods.map((period) => period.net);
  const high = Math.max(0, ...values);
  const low = Math.min(0, ...values);
  const y = (value) => bottom - ((value - low) / (high - low || 1)) * (bottom - top);
  const chart = svg("svg", { viewBox: `0 0 ${width} 240`, role: "group", "aria-label": `Utilidad neta por ${VIEWS[by].name}` });
  chart.append(svg("line", { x1: 0, x2: width, y1: y(0), y2: y(0), stroke: "var(--axis)" }));
  const band = width / periods.length;

  periods.forEach((period, index) => {
    const on = period.start === selected;
    const x = band * index + band / 2;
    const tip = y(period.net);
    const r = Math.min(4, Math.abs(tip - y(0))) * (period.net < 0 ? -1 : 1);
    const group = svg("g", { class: on ? "col on" : "col", role: "button", tabindex: 0,
      "aria-pressed": on, "aria-label": `${periodName(period)}: ${money.format(period.net)}` });
    group.append(
      svg("rect", { x: band * index, y: 0, width: band, height: 240, fill: "transparent" }),
      svg("path", { d: `M${x - 12},${y(0)} V${tip + r} Q${x - 12},${tip} ${x - 8},${tip} H${x + 8} Q${x + 12},${tip} ${x + 12},${tip + r} V${y(0)} Z` }),
      ...labelLines(period, band).map((line, i) => svg("text", { x, y: 222 + i * 15, "text-anchor": "middle" }, line)));
    if (on) group.append(svg("text", { x, y: period.net < 0 ? y(0) - 8 : tip - 8, "text-anchor": "middle", class: "value" }, millions(period.net)));
    addTip(group, `${periodName(period)}\nUtilidad ${money.format(period.net)}\nIngresos ${money.format(period.gross)}\n${period.trips} viajes`);
    group.addEventListener("click", () => select(period.start));
    group.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      select(period.start);
    });
    chart.append(group);
  });
  $("trend").replaceChildren(chart);
}

function renderBars(id, rows, filter) {
  const max = Math.max(1, ...rows.map((row) => row.value));
  $(id).replaceChildren(...rows.map((row) => {
    const fill = el("i");
    fill.style.width = `${(Math.max(0, row.value) / max) * 100}%`;
    const bar = el(filter ? "button" : "div", { className: "bar" },
      el("span", { textContent: row.name }), el("span", {}, fill), el("b", { textContent: money.format(row.value) }));
    if (filter) {
      bar.type = "button";
      addTip(bar, `${row.trips} viajes\nClic para ver el detalle`);
      bar.addEventListener("click", () => showTrips(filter, row.name));
    }
    return bar;
  }));
}

async function select(start) {
  const view = by;
  selected = start;
  $("period").value = start;
  $("tip").hidden = true;
  try {
    const summary = await getJson(`/api/periods/${start}/summary?by=${view}`);
    if (selected !== start || by !== view) return; // A newer selection already replaced this one.
    renderTiles(summary);
    renderTrend();
    const costs = Object.entries(summary.costs).map(([key, value]) => ({ name: COST_NAMES[key], value }));
    renderBars("costs", costs.sort((a, b) => b.value - a.value));
    renderBars("drivers", summary.drivers, "driver");
    renderBars("vehicles", summary.vehicles, "plate");
    renderBars("clients", summary.clients, "client");
    renderClients(summary.clients);
    $("error").hidden = true;
    await showSection();
  } catch (error) {
    showError(error);
  }
}

function showError(error) {
  console.error(error);
  $("error").textContent = "No se pudieron cargar los datos. Comprueba que el servidor sigue activo y recarga la página.";
  $("error").hidden = false;
}

async function loadPeriods(view = by) {
  const loaded = await getJson(`/api/periods?by=${view}`);
  if ($("by").value !== view) return false; // The user already chose another view.
  by = view;
  periods = loaded;
  const { name, that } = VIEWS[by];
  $("period-label").textContent = name[0].toUpperCase() + name.slice(1);
  $("trend-title").textContent = `Utilidad neta por ${name}`;
  $("trend-hint").textContent = `Haz clic en una columna para ver ${that} ${name}`;
  $("period").replaceChildren(...[...periods].reverse().map((period) =>
    new Option(`${periodName(period)} ${period.start.slice(0, 4)}`, period.start)));
  return true;
}

// Stay on the same month when changing between fortnights and months.
async function changeView() {
  const month = selected.slice(0, 7);
  try {
    if (!await loadPeriods($("by").value) || !periods.length) return;
    const same = periods.filter((period) => period.start.startsWith(month));
    await select((same.at(-1) ?? periods.at(-1)).start);
  } catch (error) {
    $("by").value = by;
    showError(error);
  }
}

// Runs only when the user clicks: nothing is read in the background.
async function update() {
  $("update").disabled = true;
  $("update").textContent = "Actualizando…";
  $("status").hidden = true;
  try {
    const response = await fetch("/api/update", { method: "POST" });
    const result = await response.json();
    if (!response.ok) {
      const fix = response.status === 422 ? " Corrige esto en la hoja:" : "";
      $("error").textContent = [`No se actualizó: siguen los datos anteriores.${fix}`, ...result.detail].join("\n");
      $("error").hidden = false;
      return;
    }
    await loadSource();
    if (await loadPeriods($("by").value)) await select(periods.at(-1).start);
    const time = new Date().toLocaleTimeString("es-CO", { hour: "2-digit", minute: "2-digit" });
    $("status").textContent = `Actualizado a las ${time}: ${result.trips} viajes · nuevos: ${result.added} · pendientes: ${result.pending}`;
    $("status").hidden = false;
  } catch (error) {
    showError(error);
  } finally {
    $("update").disabled = false;
    $("update").textContent = "Actualizar datos";
  }
}

function describeMailCheck(account, check) {
  if (!check) return `Gmail ${account}: última actualización sin registrar. Aparecerá con la próxima búsqueda.`;
  const at = new Date(check.at).toLocaleString("es-CO", { dateStyle: "long", timeStyle: "short", timeZone: "America/Bogota" });
  return `Gmail ${account}: última actualización el ${at} · último día de correos leído: ${check.day}`;
}

async function loadSource() {
  const { demo, logo, gps, personal, gmail, mail_checks: checks, invoice_sheet: sheet } = await getJson("/api/source");
  $("source").textContent = demo ? "Datos ficticios de demostración" : "Datos reales · uso interno";
  if (logo && !$("logo").src) $("logo").src = "/api/logo";
  $("logo").hidden = !logo;
  $("gps").hidden = !gps;
  $("gmail").hidden = gmail.every((state) => state === "off");
  gmail.forEach((state, i) => {
    const button = $(`gmail-connect-${i + 1}`);
    button.hidden = state === "off";
    button.textContent = state === "on" ? `Gmail ${i + 1}: conectado` : `Conectar Gmail ${i + 1}`;
  });
  connectedAccounts = gmail.flatMap((state, i) => (state === "on" ? [i + 1] : []));
  $("mail-checks").hidden = !connectedAccounts.length;
  $("mail-checks").textContent = connectedAccounts.map((account) => describeMailCheck(account, checks[account])).join("\n");
  $("gmail-which").hidden = connectedAccounts.length < 2;
  $("gmail-scan").disabled = !connectedAccounts.length;
  $("invoice-sheet").hidden = !sheet;
  document.querySelector('#nav a[href="#personal"]').hidden = !personal;
}

async function init() {
  await loadSource();
  $("by").value = by; // Browsers may restore the previous choice after a reload.
  await loadPeriods();
  $("update").addEventListener("click", update);
  $("by").addEventListener("change", changeView);
  $("period").addEventListener("change", (event) => select(event.target.value));
  startSections();
  addEventListener("resize", () => { if (periods.length && !$("s-resumen").hidden) renderTrend(); });
  if (!periods.length) {
    $("status").textContent = "Todavía no hay viajes. Pulsa «Actualizar datos» para leer la hoja.";
    $("status").hidden = false;
    return;
  }
  await select(periods.at(-1).start);
}

// sections.js is loaded after this file, so wait until both are ready.
addEventListener("DOMContentLoaded", () => init().catch(showError));
