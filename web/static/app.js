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

let by = "fortnight";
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

function change(now, before, higherIsBetter) {
  if (!before) return el("span", { className: "muted", textContent: `Sin ${VIEWS[by].previous}` });
  const percent = Math.round(((now - before) / Math.abs(before)) * 100);
  if (percent === 0) return el("span", { className: "muted", textContent: `Igual que ${VIEWS[by].article} ${VIEWS[by].previous}` });
  const good = higherIsBetter === null ? "muted" : (percent > 0) === higherIsBetter ? "up" : "down";
  return el("span", { className: good, textContent: `${percent > 0 ? "▲" : "▼"} ${Math.abs(percent)} % vs. ${VIEWS[by].previous}` });
}

const pendingText = (count) => `${count} ${count === 1 ? "pendiente" : "pendientes"}`;

function renderTiles(now, before) {
  const margin = now.gross ? Math.round((now.net / now.gross) * 100) : 0;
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

function specialBadge(trip) {
  const pay = `Pago ${money.format(trip.driver_pay)} · tarifa habitual ${money.format(trip.rate)}`;
  const badge = el("span", { className: "badge", textContent: "Especial" },
    el("span", { className: "sr-only", textContent: `. ${pay}` }));
  addTip(badge, pay.replace(" · ", "\n"));
  return badge;
}

function renderRows() {
  const rows = trips.filter((trip) =>
    Object.entries(FILTERS).every(([key, id]) => !$(id).value || trip[key] === $(id).value));
  // A pending trip has unknown amounts (null), so it is shown but not added up.
  const complete = rows.filter((trip) => !trip.pending);
  const pending = rows.length - complete.length;
  const special = rows.filter((trip) => trip.special).length;
  const amount = (value) => el("td", { className: "num", textContent: value === null ? "—" : money.format(value) });
  const sum = (key) => complete.reduce((total, trip) => total + trip[key], 0);
  $("count").textContent = `${rows.length} de ${trips.length} viajes`
    + (special ? ` · ${special} con pago especial` : "")
    + (pending ? ` · ${pendingText(pending)}, sin sumar en los totales` : "");
  $("rows").replaceChildren(...rows.map((trip) => el("tr", {},
    el("td", {}, trip.id, ...(trip.special ? [specialBadge(trip)] : [])),
    ...["date", "plate", "driver", "client", "route"].map((key) => el("td", { textContent: trip[key] })),
    amount(trip.gross), amount(trip.costs),
    trip.pending ? el("td", { className: "num muted", textContent: "Pendiente" }) : amount(trip.net))));
  $("foot").replaceChildren(el("tr", {}, el("td", { colSpan: 6, textContent: "Total antes de almuerzos" }),
    amount(sum("gross")), amount(sum("costs")), amount(sum("net"))));
}

async function select(start) {
  const view = by;
  selected = start;
  $("period").value = start;
  $("tip").hidden = true;
  try {
    const [summary, list] = await Promise.all([
      getJson(`/api/periods/${start}/summary?by=${view}`),
      getJson(`/api/periods/${start}/trips?by=${view}`),
    ]);
    if (selected !== start || by !== view) return; // A newer selection already replaced this one.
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

async function init() {
  const { demo } = await getJson("/api/source");
  $("source").textContent = demo ? "Datos ficticios de demostración" : "Datos reales · uso interno";
  $("by").value = by; // Browsers may restore the previous choice after a reload.
  await loadPeriods();
  $("update").addEventListener("click", update);
  $("by").addEventListener("change", changeView);
  $("period").addEventListener("change", (event) => select(event.target.value));
  for (const id of Object.values(FILTERS)) $(id).addEventListener("change", renderRows);
  $("clear").addEventListener("click", () => { clearFilters(); renderRows(); });
  addEventListener("resize", () => { if (periods.length) renderTrend(); });
  if (!periods.length) {
    $("status").textContent = "Todavía no hay viajes. Pulsa «Actualizar datos» para leer la hoja.";
    $("status").hidden = false;
    return;
  }
  await select(periods.at(-1).start);
}

init().catch(showError);
