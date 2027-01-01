"use strict";

// Every section asks the server for its figures: nothing is calculated here.

const SECTIONS = {
  resumen: loadAlerts, viajes: loadTrips, vehiculos: loadVehicles, peajes: loadTolls, conductores: loadDrivers,
  clientes: null, creditos: loadCredits, facturas: loadInvoices, personal: loadPersonal,
};
const DOCUMENT_STATES = { expired: "Vencido", soon: "Vence pronto", ok: "Al día", unknown: "Sin fecha válida" };

const num = (value) => ({ num: true, text: value });
const pesos = (value) => num(value === null ? "—" : money.format(value));
const warn = (text) => el("span", { className: "warn", textContent: text });
const currentSection = () => (location.hash.slice(1) in SECTIONS ? location.hash.slice(1) : "resumen");

// A cell is text, a page element or num(text). A title that starts with ">" is a number column.
function table(id, titles, rows, { empty, foot } = {}) {
  if (!rows.length) {
    $(id).replaceChildren(el("p", { className: "muted", textContent: empty ?? "No hay datos" }));
    return;
  }
  const cell = (value, tag = "td") => (value?.num
    ? el(tag, { className: "num", textContent: value.text })
    : el(tag, {}, value ?? "—"));
  const row = (cells) => el("tr", {}, ...cells.map((value) => cell(value)));
  $(id).replaceChildren(el("table", {},
    el("thead", {}, el("tr", {}, ...titles.map((title) => cell(title[0] === ">" ? num(title.slice(1)) : title, "th")))),
    el("tbody", {}, ...rows.map(row)),
    ...(foot ? [el("tfoot", {}, row(foot))] : [])));
}

// Ask for data of the selected period. Returns null if the user has already moved on.
async function periodJson(path, filters = {}) {
  const [start, view, section] = [selected, by, currentSection()];
  const data = await getJson(`/api/periods/${start}/${path}?${new URLSearchParams({ by: view, ...filters })}`);
  return start === selected && view === by && section === currentSection() ? data : null;
}

async function showSection() {
  const section = currentSection();
  for (const name of Object.keys(SECTIONS)) $(`s-${name}`).hidden = name !== section;
  for (const link of document.querySelectorAll("#nav a")) {
    if (link.hash === `#${section}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  $("tip").hidden = true;
  if (!periods.length) return;
  if (section === "resumen") renderTrend(); // Its width is unknown while hidden.
  await SECTIONS[section]?.();
}

function chosenFilters() {
  return Object.fromEntries(Object.entries(FILTERS).map(([key, id]) => [key, $(id).value]).filter(([, value]) => value));
}

function clearFilters() {
  for (const id of Object.values(FILTERS)) $(id).value = "";
}

function showTrips(filter, name) {
  clearFilters();
  // The option may not exist yet: the list is filled when the section loads.
  $(FILTERS[filter]).append(new Option(name, name));
  $(FILTERS[filter]).value = name;
  location.hash = "viajes";
}

function specialBadge(trip) {
  const pay = `Pago ${money.format(trip.driver_pay)} · tarifa habitual ${money.format(trip.rate)}`;
  const badge = el("span", { className: "badge", textContent: "Especial" },
    el("span", { className: "sr-only", textContent: `. ${pay}` }));
  addTip(badge, pay.replace(" · ", "\n"));
  return badge;
}

async function loadTrips() {
  const filters = chosenFilters();
  const data = await periodJson("trips", filters);
  if (!data || JSON.stringify(filters) !== JSON.stringify(chosenFilters())) return;
  for (const [key, id] of Object.entries(FILTERS)) {
    // Keep a choice that has no trips in this period, so the filter is never hidden.
    const names = [...new Set([...data.options[key], ...(filters[key] ? [filters[key]] : [])])];
    names.sort((a, b) => a.localeCompare(b, "es"));
    $(id).replaceChildren(new Option("Todos", ""), ...names.map((name) => new Option(name, name)));
    $(id).value = filters[key] ?? "";
  }
  const { totals: sum, trips } = data;
  $("count").textContent = `${trips.length} de ${data.all} viajes`
    + (data.special ? ` · ${data.special} con pago especial` : "")
    + (sum.pending ? ` · ${pendingText(sum.pending)}, sin sumar en los totales` : "");
  table("trip-table",
    ["Viaje", "Fecha", "Vehículo", "Conductor", "Cliente", "Ruta", ">Ingreso", ">Costos", ">Utilidad"],
    trips.map((trip) => [
      el("span", {}, trip.id, ...(trip.special ? [specialBadge(trip)] : [])),
      trip.pay_date ? `${trip.date} (pago ${trip.pay_date})` : trip.date,
      trip.plate, trip.driver, trip.client, trip.route,
      pesos(trip.gross), pesos(trip.costs), trip.pending ? num("Pendiente") : pesos(trip.net)]),
    { empty: "Ningún viaje cumple los filtros",
      foot: ["Total antes de almuerzos", "", "", "", "", "", pesos(sum.gross), pesos(sum.costs), pesos(sum.net)] });
}

function documentTable(id, documents) {
  const order = ["expired", "soon", "unknown", "ok"];
  const rows = [...documents].sort((a, b) => order.indexOf(a.status) - order.indexOf(b.status));
  table(id, ["De", "Documento", "Vence", "Estado"], rows.map((d) => [
    d.owner, d.name, d.expires,
    d.status === "ok" ? DOCUMENT_STATES.ok : warn(DOCUMENT_STATES[d.status])]));
}

async function loadVehicles() {
  const data = await periodJson("vehicles");
  if (!data) return;
  table("vehicle-table",
    ["Vehículo", ">Viajes", ">Ingreso", ">Utilidad de viajes", ">Gastos", ">Queda", ">Km"],
    data.vehicles.map((v) => [v.plate, num(v.trips), pesos(v.gross), pesos(v.net), pesos(v.expenses),
      pesos(v.after_expenses), num(v.km === null ? "Sin dato" : v.km.toLocaleString("es-CO"))]));
  table("billed-table", ["Vehículo", ">Facturas", ">Combustible", ">Peajes", ">Otros", ">Total"],
    data.billed.map((b) => [b.plate, num(b.invoices), pesos(b.fuel), pesos(b.tolls), pesos(b.other), pesos(b.total)]),
    { empty: "Sin facturas con placa en este período" });
  table("consumption", ["Vehículo", "Entre", ">Km", ">Galones", ">Km por galón", "Calidad"],
    data.vehicles.filter((v) => v.consumption).map(({ plate, consumption: c }) => [
      plate, `${c.start} y ${c.end}`, num(c.missing_days ? "—" : c.km.toLocaleString("es-CO")), num(c.gallons.toLocaleString("es-CO")),
      num(c.km_per_gallon === null ? "—" : c.km_per_gallon.toLocaleString("es-CO")),
      c.missing_days ? `Faltan ${c.missing_days} días de GPS` : c.exact ? "Entre tanques llenos" : "Aproximado"]),
    { empty: "Hacen falta al menos dos tanqueos de un vehículo con 15 días o menos entre ellos" });
  if (data.doubtful_fills.length) {
    $("consumption").append(warn(`Revisa ${data.doubtful_fills.length} tanqueos: galones × precio no da el valor pagado. `
      + data.doubtful_fills.map((f) => `${f.plate} ${f.filled_on}`).join(", ")));
  }
  renderBars("kinds", data.kinds);
  if (!data.kinds.length) $("kinds").replaceChildren(el("p", { className: "muted", textContent: "Sin gastos pagados en este período" }));
  documentTable("vehicle-documents", data.documents);
  table("expense-table", ["Fecha", "Vehículo", "Tipo", "Descripción", "Proveedor", "Factura", "Estado", ">Valor"],
    data.expenses.map((e) => [e.paid_on, e.plate, e.kind, e.detail, e.supplier, e.invoice || "—",
      e.pending ? warn("Pendiente, sin restar") : "Pagado", pesos(e.amount)]),
    { empty: "Sin gastos en este período" });
  $("mileage-status").textContent = data.mileage_until ? `Hay datos hasta el ${data.mileage_until}` : "Todavía no hay kilómetros";
}

const TOLL_STATES = {
  compared: "Comparado", no_trip: "Sin peajes anotados", no_invoices: "Sin facturas",
  fewer: "Faltan facturas", more: "Más pasos que los anotados",
};

async function loadTolls() {
  const data = await periodJson("tolls");
  if (!data) return;
  const difference = (value) => num(value === null ? "—" : `${value > 0 ? "+" : ""}${money.format(value)}`);
  table("toll-vehicles",
    ["Vehículo", ">Anotado", ">Facturado", ">Pasos", ">Días comparados", ">Diferencia", ">Días por revisar"],
    data.vehicles.map((v) => [v.plate, pesos(v.noted), pesos(v.billed), num(v.passes), num(v.days),
      difference(v.difference), num(v.review_days)]),
    { empty: "Sin peajes en este período" });
  table("toll-days", ["Fecha", "Vehículo", ">Anotado", ">Pasos anotados", ">Facturado", ">Pasos facturados", ">Diferencia", "Estado"],
    data.days.map((d) => [d.day, d.plate, pesos(d.noted), num(d.noted_passes ?? "—"),
      pesos(d.billed), num(d.passes), difference(d.difference), TOLL_STATES[d.state]]),
    { empty: "Sin peajes en este período" });
  $("toll-unread").hidden = !data.unread.length;
  $("toll-unread").textContent = `Facturas de peaje que no se entendieron: ${data.unread.join(", ")}`;
}

async function loadDrivers() {
  const data = await periodJson("drivers");
  if (!data) return;
  $("late").textContent = "Viajes que se pagan en este período"
    + (data.late ? ` · ${data.late} de un período anterior` : "");
  renderBars("driver-bars", data.drivers, "driver");
  documentTable("driver-documents", data.documents);
}

function renderClients(clients) {
  table("client-table", ["Cliente", ">Viajes", ">Utilidad"], clients.map((c) => {
    const button = el("button", { type: "button", textContent: c.name });
    button.addEventListener("click", () => showTrips("client", c.name));
    return [button, num(c.trips), pesos(c.value)];
  }));
}

async function loadCredits() {
  const credits = await getJson("/api/credits");
  table("credit-table",
    ["Crédito", "Concepto", "Vehículo", ">Financiado", ">Intereses", ">Pagado", ">Saldo", "Cuotas", "Próximo pago"],
    credits.map((c) => [`${c.number} · ${c.lender}`, c.concept, c.plate || "—", pesos(c.financed), pesos(c.interest),
      pesos(c.paid), pesos(c.balance), `${c.covered} de ${c.installments}`,
      c.next_due === null ? "Pagado" : c.overdue ? warn(`${c.next_due} · atrasado`) : c.next_due]),
    { empty: "Registra los créditos en la pestaña «Créditos» y pulsa «Actualizar datos»" });
}

async function loadInvoices() {
  const invoices = await getJson("/api/invoices");
  table("invoice-table", ["Fecha", "Factura", "Proveedor", "Concepto", "Vehículo", ">Galones", ">Total"],
    invoices.map((i) => [i.issued_on, i.number, i.supplier, i.concept || "—", i.plate || "Sin placa",
      num(i.gallons ? (i.gallons / 1000).toLocaleString("es-CO") : "—"), pesos(i.total)]),
    { empty: "Todavía no hay facturas" });
}

async function loadPersonal() {
  const movements = await periodJson("personal");
  if (!movements) return;
  table("personal-table", ["Fecha", "Grupo", "Persona", "Concepto", ">Valor"],
    movements.map((m) => [m.day, m.group, m.person, m.concept || "—", pesos(m.amount)]),
    { empty: "Sin movimientos en este período" });
}

async function loadAlerts() {
  const [vehicles, drivers, credits] = await Promise.all([periodJson("vehicles"), periodJson("drivers"), getJson("/api/credits")]);
  if (!vehicles || !drivers) return;
  const late = [...vehicles.documents, ...drivers.documents].filter((d) => d.status !== "ok");
  const alerts = [
    ...late.map((d) => `${d.name} de ${d.owner}: ${DOCUMENT_STATES[d.status].toLowerCase()}${d.expires ? ` (${d.expires})` : ""}`),
    ...credits.filter((c) => c.overdue).map((c) => `Crédito ${c.number}: cuota atrasada desde el ${c.next_due}`),
  ];
  $("alert-list").replaceChildren(...alerts.map((text) => el("li", { textContent: text })));
  $("alerts").hidden = !alerts.length;
}

async function uploadInvoices() {
  const lines = [];
  $("files").disabled = true;
  for (const file of $("files").files) {
    $("invoice-status").textContent = `Leyendo ${file.name}…`;
    try {
      const response = await fetch("/api/invoices", {
        method: "POST", body: file, headers: { "Content-Type": "application/octet-stream" } });
      const result = await response.json();
      if (!response.ok) lines.push(`${file.name}: ${result.detail}`);
      else lines.push(`${file.name}: ${result.added ? "añadida" : "ya estaba"}`);
    } catch (error) {
      console.error(error);
      lines.push(`${file.name}: no se pudo enviar`);
    }
  }
  $("files").value = "";
  $("files").disabled = false;
  $("invoice-status").textContent = lines.join("\n");
  await loadInvoices();
}

// Press a button of the invoices: wait, and then show what happened.
async function invoiceAction(button, url, waiting, describe) {
  button.disabled = true;
  $("invoice-status").textContent = waiting;
  try {
    const response = await fetch(url, { method: "POST" });
    const result = await response.json();
    $("invoice-status").textContent = response.ok
      ? describe(result)
      : Array.isArray(result.detail) ? result.detail.map((d) => d.msg ?? d).join(" ") : "No se pudo completar";
  } catch (error) {
    console.error(error);
    $("invoice-status").textContent = "No se pudo completar";
  } finally {
    button.disabled = false;
  }
  await loadSource();
  await loadInvoices();
}

// The days of a month up to today, as 2026-11-01.
function monthDays(month) {
  const [year, number] = month.split("-").map(Number);
  const now = new Date();
  const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  return Array.from({ length: new Date(year, number, 0).getDate() }, (_, i) => `${month}-${String(i + 1).padStart(2, "0")}`)
    .filter((day) => day <= today);
}

// What to ask for: one search for each account and day.
function mailSearches() {
  const when = $("gmail-when").value;
  const chosen = Number($("gmail-account").value);
  const accounts = chosen && connectedAccounts.length > 1 ? [chosen] : connectedAccounts;
  const days = when === "day" ? [$("gmail-day").value].filter(Boolean)
    : when === "month" ? ($("gmail-month").value ? monthDays($("gmail-month").value) : [])
    : [null];
  return accounts.flatMap((account) => days.map((day) => ({
    account, text: day ?? (when === "today" ? "hoy" : "ayer"),
    query: new URLSearchParams(day ? { when: "day", day, account } : { when, account }),
  })));
}

// Each day is saved before the next one, so closing the page does not lose the work.
async function scanGmail() {
  const searches = mailSearches();
  if (!searches.length) {
    $("invoice-status").textContent = "No se buscó nada: elige una fecha que no sea futura.";
    return;
  }
  const [button, skipped, totals, problem] = [$("gmail-scan"), [], {}, []];
  button.disabled = true;
  const summary = () => Object.entries(totals).map(([account, t]) => `Gmail ${account}: ${t.found} facturas leídas, ${t.added} nuevas`);
  for (const [i, { account, text, query }] of searches.entries()) {
    $("invoice-status").textContent = [`Buscando en Gmail ${account}: ${text} (${i + 1} de ${searches.length})…`,
      "Google permite unos 75 correos por minuto. Lo ya leído queda guardado.", ...summary()].join("\n");
    try {
      const response = await fetch(`/api/gmail/invoices?${query}`, { method: "POST" });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail.map((d) => d.msg ?? d).join(" "));
      totals[account] ??= { found: 0, added: 0 };
      totals[account].found += result.found;
      totals[account].added += result.added;
      skipped.push(...result.skipped);
    } catch (error) {
      console.error(error);
      problem.push(`La búsqueda se detuvo en Gmail ${account}, ${text}: ${error.message}`);
      break;
    }
  }
  const hint = $("gmail-when").value === "month" ? [`Para ver sus peajes y totales, elige ${$("gmail-month").value} arriba.`] : [];
  $("invoice-status").textContent = [...problem, ...summary(), ...hint,
    ...(skipped.length ? ["Archivos que no se añadieron:", ...skipped] : [])].join("\n");
  button.disabled = false;
  await loadSource(); // shows when each account was last searched
  await loadInvoices();
}

function chooseMailDays() {
  // Start with the period on screen, so the search never begins empty.
  $("gmail-day").value ||= selected;
  $("gmail-month").value ||= selected.slice(0, 7);
  $("gmail-day").hidden = $("gmail-when").value !== "day";
  $("gmail-month").hidden = $("gmail-when").value !== "month";
}

// Runs only when the user clicks: nothing is read in the background.
async function updateMileage() {
  $("mileage").disabled = true;
  $("mileage-status").textContent = "Consultando el GPS… La primera vez puede tardar unos minutos.";
  try {
    const response = await fetch("/api/mileage", { method: "POST" });
    const result = await response.json();
    const text = response.ok ? [`Días nuevos: ${result.added}`, ...result.problems].join(" · ") : result.detail.join(" ");
    await showSection();
    $("mileage-status").textContent = text;
  } catch (error) {
    console.error(error);
    $("mileage-status").textContent = "No se pudo consultar el GPS";
  } finally {
    $("mileage").disabled = false;
  }
}

function startSections() {
  addEventListener("hashchange", () => showSection().catch(showError));
  for (const id of Object.values(FILTERS)) $(id).addEventListener("change", () => loadTrips().catch(showError));
  $("clear").addEventListener("click", () => { clearFilters(); loadTrips().catch(showError); });
  $("files").addEventListener("change", () => uploadInvoices().catch(showError));
  $("mileage").addEventListener("click", updateMileage);
  $("gmail-when").addEventListener("change", chooseMailDays);
  $("gmail-scan").addEventListener("click", () => scanGmail().catch(showError));
  for (const account of [1, 2]) {
    const button = $(`gmail-connect-${account}`);
    button.addEventListener("click", () => invoiceAction(button, `/api/gmail/connect?account=${account}`,
      "Da el permiso en la ventana de Google que se abrió. Tienes 3 minutos.", () => "Gmail conectado").catch(showError));
  }
  $("invoice-sheet").addEventListener("click", () => invoiceAction($("invoice-sheet"), "/api/invoices/sheet",
    "Guardando en Google Sheets…", (r) => `Añadidas a la hoja: ${r.invoices} facturas y ${r.tolls} peajes`).catch(showError));
}
