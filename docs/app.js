"use strict";
const DAY = 864e5, $ = s => document.querySelector(s);
const T0 = Date.UTC(2023, 9, 1), iso = t => new Date(t).toISOString().slice(0, 10), utc = s => Date.parse(s + "T00:00:00Z");
const nice = s => new Date(utc(s)).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const TYPES = { time_delay: "Delayed", withheld: "Withheld", resolution_cap: "Resolution capped", customer_control: "Limits on who may buy (no area given, timeline only)" };
const CONF = { published: "Published coordinates", measured: "Measured from release times", named_area: "Place name only", legal_text: "Legal text, edge undefined" };
const BASIS = { voluntary_request: "Voluntary, at US government request", company_policy: "Company policy", statute: "Statute", council_decision: "EU Council decision" };
const EU_OMAN = { type: "Feature", properties: { id: "EU_OMAN", name: "Area in the EU decision" }, geometry: { type: "Polygon", coordinates: [[[59.586736, 24.340283], [60.35636, 21.787419], [61.456222, 21.785682], [63.963901, 23.009245], [63.998519, 24.592884], [59.586736, 24.340283]]] } };
const BASES = [["Naval Support Activity Bahrain", 26.21, 50.61], ["Ali Al Salem, Kuwait", 29.35, 47.52], ["Camp Arifjan, Kuwait", 28.93, 48.1], ["Camp Buehring, Kuwait", 29.7, 47.42], ["Al Udeid, Qatar", 25.12, 51.31], ["Al Dhafra, UAE", 24.25, 54.55], ["Prince Sultan, Saudi Arabia", 24.06, 47.58]];
const LABELS = [["Persian Gulf", 27.3, 50.9, 1], ["Gulf of Oman", 24.75, 59.1, 1], ["Red Sea", 20.5, 38.4, 1], ["Gulf of Aden", 12.6, 48.2, 1], ["Iran", 32.5, 54.5], ["Iraq", 33, 43], ["Saudi Arabia", 23.8, 44.8], ["Oman", 20.8, 56.6], ["UAE", 23.6, 54], ["Kuwait", 29.35, 47.6], ["Yemen", 15.6, 47.5], ["Egypt", 27, 30], ["Pakistan", 28.5, 65.5]];

const state = { t: 0, types: new Set(Object.keys(TYPES)), sensor: "s2", open: null, range: "2026", planet: true };
let events, shapes = {}, end, map, reported, bucketLayer, canvas, planet, planetLayer, timer;
const box = (fill, stroke, w = 1, dash = "") => `<svg class="sw" viewBox="0 0 26 15" aria-hidden="true"><rect x="1" y="1" width="24" height="13" fill="${fill}" stroke="${stroke}" stroke-width="${w}" stroke-dasharray="${dash}"/></svg>`;
const swatch = k => box(k === "customer_control" ? "none" : `url(#h-${k})`, `var(--${k})`);
// Hatch for the canvas layer: solid lines `gap` px apart at 45 degrees, sharp on high-density screens.
const hatches = {};
function hatch(color, gap, cross) {
  return hatches[color + gap + cross] ||= (() => {
    const k = 4, c = document.createElement("canvas"), n = c.width = c.height = Math.round(gap * Math.SQRT2) * k, g = c.getContext("2d");
    g.strokeStyle = color; g.lineWidth = 1.3 * k;
    for (const o of [-n, 0, n]) { g.beginPath(); g.moveTo(o - k, n + k); g.lineTo(o + n + k, -k); g.stroke();
      if (cross) { g.beginPath(); g.moveTo(o - k, -k); g.lineTo(o + n + k, n + k); g.stroke(); } }
    const p = g.createPattern(c, "repeat"); p.setTransform(new DOMMatrix().scale(1 / k)); return p;
  })();
}
const measured = {}, css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const load = u => fetch(u).then(r => { if (!r.ok) throw Error(u + " " + r.status); return r.json(); });

// An "unknown" status stops being shown once a later record on the same lane begins.
const replaced = e => e.end_status !== "unknown" ? null : events.filter(o => o.lane === e.lane && o.start > e.last_evidence).map(o => o.start).sort()[0] || null;
const phase = (e, d) => d < e.start || (e.end && d >= e.end) ? null : !(e.end_status === "unknown" && d > e.last_evidence) ? "active" : replaced(e) && d >= replaced(e) ? null : "unknown";
const bucket = d => d.slice(0, 8) + (+d.slice(8) <= 15 ? "01" : "16");
const zone = f => { const [x, y] = f.geometry.coordinates[0][0]; return f.properties.first >= "2026-07" && x > 56 ? "Gulf of Oman" : y > 29.4 && x < 37 ? "Eastern Mediterranean" : "Red Sea and Gulf of Aden"; };

function tally(f, b) {
  const v = f.properties.m[b];
  return v && { passes: v.reduce((a, x) => a + x[1], 0), held: v.reduce((a, x) => a + x[2], 0), rows: v };
}
function measuredStyle(f) {
  const r = tally(f, bucket(iso(state.t))), on = state.types.has("time_delay");
  if (!r) return { stroke: false, fill: false };
  if (!r.held || !on) return { stroke: true, color: "#c9c9c5", weight: .5, opacity: .8, fill: true, fillColor: "#fff", fillOpacity: 0 };
  return { stroke: true, color: css("--time_delay"), weight: .5, opacity: .55, fill: true, fillColor: hatch(css("--time_delay"), r.held / r.passes > .75 ? 4 : 8), fillOpacity: 1 };
}
function measuredTip(f) {
  const r = tally(f, bucket(iso(state.t))), p = f.properties;
  if (!r) return "";
  const what = state.sensor === "s2" ? "Sentinel-2 tile " : "Sentinel-1 cell ";
  return `<b>${what}${esc(p.id)}</b><br>${r.held} of ${r.passes} images held this half-month` +
    r.rows.map(x => `<br>${esc(x[0].replace(/^R/, "orbit "))}: ${x[2]} of ${x[1]} held, median ${x[3]} h from capture`).join("") +
    (p.first ? `<br>Held images seen from ${nice(p.first)} to ${nice(p.last)}` : "<br>No hold found in the period checked");
}
async function showMeasured() {
  if (bucketLayer) { bucketLayer.remove(); bucketLayer = null; }
  const s = state.sensor;
  if (s === "off") return caption();
  try { measured[s] ||= await load(`data/${s}.geojson`); } catch (e) { $("#measured").textContent = "This layer could not be loaded."; return; }
  if (state.sensor !== s) return;
  bucketLayer = L.geoJSON(measured[s], { renderer: canvas ||= L.canvas({ pane: "measured" }), pane: "measured", style: measuredStyle })
    .bindTooltip(l => measuredTip(l.feature), { sticky: true }).addTo(map);
  caption();
}
// Planet: images captured on this date, compared with the same cell in January and February.
const nextBucket = b => b.endsWith("01") ? b.slice(0, 8) + "16" : iso(Date.UTC(+b.slice(0, 4), +b.slice(5, 7), 1));
function planetShare(f) {
  const p = f.properties, d = iso(state.t), b = bucket(d), base = ["01-01", "01-16", "02-01", "02-16"].reduce((a, k) => a + (p.m["2026-" + k] || 0), 0) / 59;
  const days = (Math.min(utc(nextBucket(b)), utc(planet.meta.queried)) - utc(b)) / DAY;
  return { n: p.m[b] || 0, expected: base * days, gone: p.cls === "dark" && d > p.last && d >= "2026-03-01" };
}
function planetStyle(f) {
  const r = planetShare(f), p = f.properties, off = { stroke: false, fill: false };
  if (iso(state.t) < planet.meta.since || !state.types.has("withheld") || (p.cls !== "dark" && p.cls !== "thin")) return off;
  const share = r.expected ? r.n / r.expected : 1;
  if (!r.gone && !(iso(state.t) >= "2026-03-16" && share < .5)) return off;
  return { stroke: false, fill: true, fillColor: hatch(css("--withheld"), p.cls === "dark" ? 5 : 11, 1), fillOpacity: 1 };
}
function planetTip(f) {
  const r = planetShare(f), p = f.properties;
  return `<b>Planet, point ${esc(p.id)}</b><br>${r.n} images captured this half-month; about ${Math.round(r.expected)} expected from January and February` +
    (p.cls === "dark" ? `<br>Regular coverage stops after ${nice(p.last)}` : "") + `<br>In the catalogue on ${nice(planet.meta.queried)}`;
}
async function showPlanet() {
  planetLayer?.remove(); planetLayer = null;
  if (state.planet) {
    try { planet ||= await load("data/planet.geojson"); } catch { $("#planet-note").textContent = "Planet's catalogue has not been measured yet."; return; }
    planetLayer = L.geoJSON(planet, { renderer: L.canvas({ pane: "planet" }), pane: "planet", interactive: false, style: planetStyle }).addTo(map);
    $("#planet-note").textContent = `Orange cross-hatch: images captured on this date were still missing (wider hatch: partly missing) from Planet's catalogue on ${nice(planet.meta.queried)}. Images withheld at first and released later, as over Iran, do not show as missing.`;
  } else $("#planet-note").textContent = "";
  draw();
}
function caption() {
  const d = measured[state.sensor], b = bucket(iso(state.t));
  if (!d) { $("#measured").textContent = state.sensor === "off" ? "" : "Loading…"; return; }
  $("#meta").textContent = `Queried ${nice(d.meta.queried)}: ${d.meta.products.toLocaleString("en")} images, ${d.meta.dropped} dropped.`;
  $("#hold").textContent = d.meta.hold_hours;
  const n = {}; let seen = 0;
  for (const f of d.features) { const r = tally(f, b); if (r) { seen++; if (r.held) n[zone(f)] = (n[zone(f)] || 0) + 1; } }
  const unit = state.sensor === "s2" ? "tiles" : "half-degree cells";
  $("#measured").textContent = seen ? `${Object.values(n).reduce((a, x) => a + x, 0)} of ${seen} ${unit} held` + (Object.keys(n).length ? ": " + Object.entries(n).map(x => `${x[0]} ${x[1]}`).join(", ") : "") + ". Thin gray outlines were checked and on time." : "Not measured for this date (the check starts in January 2025).";
}

function eventStyle(e, ph) {
  const d = iso(state.t);
  const c = css("--" + e.control_type);
  if (ph === "unknown") return { color: css("--muted"), weight: 1.2, dashArray: "5 4", fill: true, fillOpacity: 0 };
  if (e.geometry_confidence === "published") return { color: c, weight: 2.5, fill: true, fillOpacity: 0 };
  if (planetLayer && e.provider === "Planet" && d >= "2026-03-09") return { color: c, weight: 1, dashArray: "5 4", fill: true, fillOpacity: 0 };
  if (e.geometry_confidence === "legal_text") return { color: c, weight: 2, dashArray: "1 4", fill: true, fillColor: `url(#h-${e.control_type})`, fillOpacity: 1 };
  return { color: c, weight: 1, dashArray: "5 4", fill: true, fillColor: `url(#h-${e.control_type})`, fillOpacity: .8 };
}
function draw() {
  const d = iso(state.t);
  $("#date").textContent = nice(d);
  slider();
  reported.clearLayers();
  const live = events.map(e => [e, phase(e, d)]).filter(([e, p]) => p && state.types.has(e.control_type)).sort((a, b) => (a[1] === "unknown") - (b[1] === "unknown"));
  for (const [e, p] of live) for (const a of e.areas) {
    if (!shapes[a]) continue;
    const l = L.geoJSON(shapes[a], { pane: "reported", style: eventStyle(e, p) });
    l.bindTooltip(`<b>${esc(shapes[a].properties.name)}</b><br>${esc(e.provider)}: ${esc(p === "unknown" ? e.status_note || "status unknown on this date" : e.title)}<br>${CONF[e.geometry_confidence]}`, { sticky: true });
    l.on("click", () => { state.open = e.id; list(live); $(`[data-id="${e.id}"]`)?.scrollIntoView({ block: "nearest" }); });
    reported.addLayer(l);
  }
  list(live);
  if (bucketLayer) bucketLayer.setStyle(measuredStyle);
  if (planetLayer) planetLayer.setStyle(planetStyle);
  caption(); lanes(); link();
}
// The address bar always holds a link to the current view.
function link() {
  clearTimeout(link.t);
  link.t = setTimeout(() => history.replaceState(null, "", `#date=${iso(state.t)}&layer=${state.sensor}` + (state.open ? `&open=${state.open}` : "")), 300);
}
const srcs = e => "<ul class='src'>" + e.sources.map(s => `<li><a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.label)}</a>${s.read ? "" : " (could not be opened when compiled)"}</li>`).join("") + "</ul>";
const until = e => e.end ? nice(e.end) : e.end_status === "unknown" ? `end unknown, last evidence ${nice(e.last_evidence)}` : `ongoing as of ${nice(e.last_evidence)}`;
function list(live) {
  $("#active").innerHTML = live.map(([e, p]) => {
    const o = state.open === e.id;
    return `<button class="item" data-id="${e.id}" aria-expanded="${o}">${p === "unknown" ? box("none", "var(--muted)", 1, "4 3") : swatch(e.control_type)}<span>${esc(e.lane)}<small>${p === "unknown" ? esc(e.status_note || "Status unknown. Last known: " + e.title) : esc(e.title)}${e.disputed && p === "active" && state.t >= utc("2026-07-01") ? " (disputed)" : ""}</small></span></button>` +
      (o ? `<div class="detail"><p>${nice(e.start)} to ${until(e)}</p><p>${esc(e.note)}</p><p>${CONF[e.geometry_confidence]}. ${BASIS[e.legal_basis]}. Applies to ${esc(e.applies_to)}.</p>${e.stated_reason ? `<p>Stated reason: ${esc(e.stated_reason)}</p>` : ""}${srcs(e)}</div>` : "");
  }).join("") || "<p class='note'>Nothing recorded for the selected types on this date.</p>";
}

const rangeStart = () => state.range === "all" ? T0 : Date.UTC(2026, 0, 1);
// The slider sits directly over the lanes and shares their time axis.
function slider() {
  const s = $("#slider"); s.min = (rangeStart() - T0) / DAY; s.max = (end - T0) / DAY; s.value = Math.round((state.t - T0) / DAY);
}
function lanes() {
  const el = $("#lanes"), W = el.clientWidth, small = W < 620, L0 = small ? 0 : 250, H = small ? 24 : 17, top = 18;
  const a = rangeStart(), names = [...new Set(events.map(e => e.lane))];
  const x = t => L0 + (Math.min(Math.max(t, a), end) - a) / (end - a) * (W - L0 - 4);
  let s = "";
  for (let y = 2023; y < 2027; y++) for (let m = 0; m < 12; m += state.range === "all" ? 6 : small ? 3 : 1) {
    const t = Date.UTC(y, m, 1); if (t < a || t > end) continue;
    s += `<line x1="${x(t)}" x2="${x(t)}" y1="${top}" y2="${top + names.length * H}" stroke="#e4e4e0"/><text x="${x(t) + 2}" y="12">${new Date(t).toLocaleDateString("en-GB", { month: "short", timeZone: "UTC" })}${m === 0 || state.range === "all" ? " " + y : ""}</text>`;
  }
  names.forEach((n, i) => {
    const y = top + i * H, bh = small ? 6 : 9, by = y + (small ? 15 : 4);
    s += `<text x="0" y="${y + 12}">${esc(n)}</text>`;
    for (const e of events.filter(e => e.lane === n && state.types.has(e.control_type))) {
      const from = utc(e.start), stop = e.end ? utc(e.end) : replaced(e) ? utc(replaced(e)) : end, known = e.end_status === "unknown" ? Math.max(utc(e.last_evidence), from + 5 * DAY) : stop;
      if (stop < a) continue;
      const w = Math.max(x(known) - x(from) - 2, known > a ? 3 : 0);
      s += `<g class="b" data-id="${e.id}" data-t="${from}"><title>${esc(e.title)}: ${nice(e.start)} to ${until(e)}</title><rect x="${x(from)}" y="${y}" width="${Math.max(x(stop) - x(from), 4)}" height="${H}" fill="transparent"/>` +
        (stop > known ? `<line x1="${x(known)}" x2="${x(stop)}" y1="${by + bh / 2}" y2="${by + bh / 2}" stroke="var(--muted)" stroke-width="1.5" stroke-dasharray="4 4"/>` : "") +
        `<rect x="${x(from)}" y="${by}" width="${w}" height="${bh}" rx="2" fill="var(--${e.control_type})"/></g>`;
    }
  });
  if (state.t >= a) s += `<line x1="${x(state.t)}" x2="${x(state.t)}" y1="${top - 2}" y2="${top + names.length * H}" stroke="var(--ink)" stroke-width="1.5" pointer-events="none"/>`;
  el.innerHTML = `<svg height="${top + names.length * H}" role="img" aria-label="Timeline of restrictions. The records table holds the same data.">${s}</svg>`;
}
function seg(id, opts, cur, fn) {
  const el = $(id);
  el.innerHTML = Object.entries(opts).map(([k, v]) => `<button role="radio" aria-checked="${k === cur}" data-k="${k}">${v}</button>`).join("");
  el.onclick = ev => { const k = ev.target.dataset.k; if (!k) return; el.querySelectorAll("button").forEach(b => b.setAttribute("aria-checked", b.dataset.k === k)); fn(k); };
}
function stop() { clearInterval(timer); timer = null; $("#play").textContent = "Play"; }

async function main() {
  const [ev, countries, areas] = await Promise.all(["events.json", "countries.geojson", "areas.geojson"].map(f => load("data/" + f)));
  events = ev.events; end = utc(ev.checked); state.t = end;
  const q = new URLSearchParams(location.hash.slice(1)), qd = utc(q.get("date") || "");
  if (qd >= T0 && qd <= end) state.t = qd;
  if (["s1", "s2", "off"].includes(q.get("layer"))) state.sensor = q.get("layer");
  if (state.t < Date.UTC(2026, 0, 1)) state.range = "all";
  if (events.some(e => e.id === q.get("open"))) state.open = q.get("open");
  for (const f of [...countries.features, ...areas.features, EU_OMAN]) shapes[f.properties.id] = f;
  map = L.map("map", { attributionControl: false, minZoom: 4, maxZoom: 9, zoomSnap: .25, maxBounds: [[2, 15], [52, 85]] });
  const wide = innerWidth > 800; map.fitBounds([[13.5, 28.5], [35.5, 62]], { paddingTopLeft: [wide ? 330 : 0, 0], paddingBottomRight: [0, wide ? 210 : 0] });
  if (wide) { map.zoomControl.setPosition("topright"); }
  ["land", "measured", "planet", "reported", "bases", "marks"].forEach((p, i) => map.createPane(p).style.zIndex = 300 + i * 50);
  const base = L.geoJSON(countries, { pane: "land", interactive: false }).addTo(map);
  base.setStyle({ color: "#c0c0bb", weight: .8, fillColor: "#f4f4f2", fillOpacity: 1 });
  map.getPane("marks").style.pointerEvents = "none";
  for (const [n, y, x, sea] of LABELS) L.marker([y, x], { pane: "marks", interactive: false, icon: L.divIcon({ className: "lbl" + (sea ? " sea" : ""), html: n, iconSize: [90, 16] }) }).addTo(map);
  reported = L.layerGroup().addTo(map);
  const bases = L.layerGroup(BASES.map(([n, y, x]) => L.circleMarker([y, x], { pane: "bases", radius: 4.5, color: "var(--bg)", weight: 2, fillColor: "var(--ink)", fillOpacity: 1 }).bindTooltip(`<b>${n}</b><br>Approximate position. Not evidence of where a restriction starts or stops.`)));
  $("#planet").onchange = e => { state.planet = e.target.checked; showPlanet(); };
  map.getPane("planet").style.pointerEvents = "none";
  // Clicking anywhere reports Planet's count for that cell.
  map.on("click", e => { const f = planetLayer && planet.features.find(({ geometry: { coordinates: [[a, , c]] } }) => e.latlng.lng >= a[0] && e.latlng.lng < c[0] && e.latlng.lat >= a[1] && e.latlng.lat < c[1]); if (f) L.popup({ closeButton: false }).setLatLng(e.latlng).setContent(planetTip(f)).openOn(map); });
  $("#bases").onchange = e => e.target.checked ? bases.addTo(map) : bases.remove();

  $("#types").innerHTML = Object.entries(TYPES).map(([k, v]) => `<label class="row"><input type="checkbox" value="${k}" checked>${swatch(k)}<span>${v}</span></label>`).join("");
  $("#edges").innerHTML = [[box("none", "#000", 2.5), "Published", "coordinates in an official text"], [box("url(#h-ink-dense)", "#999", .5), "Measured", "tile by tile, from release times. Sparser hatch: only some images held"],
    [box("url(#h-ink)", "#000", 1, "4 3"), "Place name only", "a source named the country, not an edge"], [box("none", "#000", 2, "1 3"), "Legal text", "names a territory, does not define its edge"],
    [box("none", "#8f8f8b", 1, "4 3"), "Unknown", "was restricted, status on this date not known"]].map(([s, a, b]) => `<li>${s}<span><b>${a}</b>: ${b}</span></li>`).join("");
  $("#types").onchange = e => { state.types[e.target.checked ? "add" : "delete"](e.target.value); draw(); };
  seg("#sensor", { s2: "Sentinel-2", s1: "Sentinel-1", off: "Off" }, state.sensor, k => { state.sensor = k; showMeasured(); link(); });
  seg("#range", { all: "2023 to now", 2026: "2026" }, state.range, k => { state.range = k; state.t = Math.max(state.t, rangeStart()); draw(); });
  $("#slider").oninput = e => { stop(); state.t = T0 + e.target.value * DAY; draw(); };
  $("#active").onclick = e => { const b = e.target.closest(".item"); if (b) { state.open = state.open === b.dataset.id ? null : b.dataset.id; draw(); } };
  $("#lanes").onclick = e => { const g = e.target.closest(".b"); if (g) { stop(); state.open = g.dataset.id; state.t = Math.max(+g.dataset.t, rangeStart()); draw(); } };
  $("#play").onclick = () => {
    if (timer) return stop();
    const from = rangeStart(); if (state.t >= end || state.t < from) state.t = from;
    $("#play").textContent = "Pause";
    timer = setInterval(() => { state.t = Math.min(state.t + 4 * DAY, end); draw(); if (state.t >= end) stop(); }, 250);
  };
  $("#table table").innerHTML = "<thead><tr><th>Provider</th><th>Control</th><th>Dates</th><th>Edge</th><th>Basis</th><th>Notes</th><th>Sources</th></tr></thead><tbody>" + events.map(e => `<tr><td>${esc(e.lane)}</td><td>${TYPES[e.control_type]}: ${esc(e.title)}</td><td>${nice(e.start)} to ${until(e)}</td><td>${CONF[e.geometry_confidence]}</td><td>${BASIS[e.legal_basis]}</td><td>${esc(e.note)}</td><td>${srcs(e)}</td></tr>`).join("") + "</tbody>";
  $("#open-table").onclick = () => $("#table").showModal(); $("#open-notes").onclick = () => $("#notes").showModal();
  addEventListener("resize", lanes);
  draw(); showMeasured(); showPlanet();
}
main().catch(e => { $("#active").textContent = "The map data could not be loaded. If you opened the file directly, serve the folder instead: python3 -m http.server"; console.error(e); });
