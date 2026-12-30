"use strict";

const $ = (id) => document.getElementById(id);
const money = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 });
const millions = (value) => `$${(value / 1e6).toLocaleString("es-CO", { maximumFractionDigits: 1 })} M`;
const COST_NAMES = { fuel: "Combustible", tolls: "Peajes", loading: "Cargue", driver_pay: "Conductores" };
const FILTERS = { driver: "f-driver", plate: "f-plate", client: "f-client" };
const MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

let periods = [];
let trips = [];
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

function change(now, before, higherIsBetter) {
  if (!before) return el("span", { className: "muted", textContent: "Sin quincena anterior" });
  const percent = Math.round(((now - before) / Math.abs(before)) * 100);
  if (percent === 0) return el("span", { className: "muted", textContent: "Igual que la quincena anterior" });
  const good = higherIsBetter === null ? "muted" : (percent > 0) === higherIsBetter ? "up" : "down";
  return el("span", { className: good, textContent: `${percent > 0 ? "▲" : "▼"} ${Math.abs(percent)} % vs. quincena anterior` });
}

function renderTiles(now, before) {
  const margin = now.gross ? Math.round((now.net / now.gross) * 100) : 0;
  const tiles = [
    ["Utilidad neta", "net", money.format(now.net), true],
    ["Ingresos", "gross", money.format(now.gross), true],
    ["Costos", "costs", money.format(now.costs), false],
    ["Viajes", "trips", now.trips, true],
  ];
  $("tiles").replaceChildren(...tiles.map(([label, key, value, higherIsBetter]) =>
    el("div", { className: "tile" },
      el("span", { className: "muted", textContent: key === "net" ? `${label} · margen ${margin} %` : label }),
      el("strong", { textContent: value }),
      // More trips usually means more fuel, so a cost change is shown without judging it.
      change(now[key], before?.[key], key === "costs" ? null : higherIsBetter))));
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
  const chart = svg("svg", { viewBox: `0 0 ${width} 240`, role: "group", "aria-label": "Utilidad neta por quincena" });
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
      bar.addEventListener("click", () => {
        clearFilters();
        $(FILTERS[filter]).value = row.name;
        renderRows();
        $("detail").open = true;
        $("detail").scrollIntoView({ block: "start" });
      });
    }
    return bar;
  }));
}

function clearFilters() {
  for (const id of Object.values(FILTERS)) $(id).value = "";
}

function fillFilters() {
  for (const [key, id] of Object.entries(FILTERS)) {
    const names = [...new Set(trips.map((trip) => trip[key]))].sort((a, b) => a.localeCompare(b, "es"));
    $(id).replaceChildren(new Option("Todos", ""), ...names.map((name) => new Option(name, name)));
  }
}

function renderRows() {
  const rows = trips.filter((trip) =>
    Object.entries(FILTERS).every(([key, id]) => !$(id).value || trip[key] === $(id).value));
  const amount = (value) => el("td", { className: "num", textContent: money.format(value) });
  const sum = (key) => rows.reduce((total, trip) => total + trip[key], 0);
  $("count").textContent = `${rows.length} de ${trips.length} viajes`;
  $("rows").replaceChildren(...rows.map((trip) => el("tr", {},
    ...["id", "date", "plate", "driver", "client", "route"].map((key) => el("td", { textContent: trip[key] })),
    amount(trip.gross), amount(trip.costs), amount(trip.net))));
  $("foot").replaceChildren(el("tr", {}, el("td", { colSpan: 6, textContent: "Total" }),
    amount(sum("gross")), amount(sum("costs")), amount(sum("net"))));
}

async function select(start) {
  selected = start;
  $("period").value = start;
  $("tip").hidden = true;
  try {
    const [summary, list] = await Promise.all([
      getJson(`/api/periods/${start}/summary`),
      getJson(`/api/periods/${start}/trips`),
    ]);
    if (selected !== start) return; // A newer selection already replaced this one.
    trips = list;
    const index = periods.findIndex((period) => period.start === start);
    renderTiles(summary.totals, periods[index - 1]);
    renderTrend();
    const costs = Object.entries(summary.costs).map(([key, value]) => ({ name: COST_NAMES[key], value }));
    renderBars("costs", costs.sort((a, b) => b.value - a.value));
    renderBars("drivers", summary.drivers, "driver");
    renderBars("vehicles", summary.vehicles, "plate");
    renderBars("clients", summary.clients, "client");
    fillFilters();
    renderRows();
    $("error").hidden = true;
  } catch (error) {
    showError(error);
  }
}

function showError(error) {
  console.error(error);
  $("error").textContent = "No se pudieron cargar los datos. Comprueba que el servidor sigue activo y recarga la página.";
  $("error").hidden = false;
}

async function init() {
  periods = await getJson("/api/periods");
  $("period").append(...[...periods].reverse().map((period) =>
    new Option(`${periodName(period)} ${period.start.slice(0, 4)}`, period.start)));
  $("period").addEventListener("change", (event) => select(event.target.value));
  for (const id of Object.values(FILTERS)) $(id).addEventListener("change", renderRows);
  $("clear").addEventListener("click", () => { clearFilters(); renderRows(); });
  addEventListener("resize", renderTrend);
  await select(periods.at(-1).start);
}

init().catch(showError);
