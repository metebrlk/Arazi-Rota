// Arazi Rota ön yüzü.
// Yapı: küçük bir "state" nesnesi + her sekme için olay işleyicileri + harita katmanları.
"use strict";

const $ = (id) => document.getElementById(id);
const BASEMAPS = {
  liberty: "https://tiles.openfreemap.org/styles/liberty",
  positron: "https://tiles.openfreemap.org/styles/positron",
};
const ROUTE_COLORS = { arazi: "#c0392b", tobler: "#2c7fb8" };
const EMPTY = { type: "FeatureCollection", features: [] };
// İnternet yoksa ya da altlık sunucusuna ulaşılamazsa kullanılan boş altlık.
// Bölge katmanları (kabartma, eğim, arazi örtüsü) yine de çalışır.
const OFFLINE_STYLE = {
  version: 8, name: "offline", sources: {},
  layers: [{ id: "bg", type: "background", paint: { "background-color": "#efeee9" } }],
};

const state = {
  region: null,
  tab: "route",
  waypoints: [],          // [[lon, lat], ...]
  markers: [],
  routes: {},             // model -> GeoJSON Feature (yaya)
  multi: null,            // araç / karışık rota sonucu {segments, summary}
  travel: { mode: "yaya", park: null, parkMarker: null },
  sub: { reach: "land", view: "view" },   // sekme içi alt bölüm
  overlap: null,
  reach: { point: null, marker: null, result: null },
  view: { point: null, marker: null, result: null },
  layers: {},             // id -> { on, opacity }
  cursor: null,
  requestId: 0,
};

// ------------------------------------------------------------------ yardımcılar
const fmtKm = (m) => (m >= 1000 ? `${(m / 1000).toFixed(2)} km` : `${Math.round(m)} m`);
function fmtTime(s) {
  const m = Math.round(s / 60);
  return m < 60 ? `${m} dk` : `${Math.floor(m / 60)} sa ${String(m % 60).padStart(2, "0")} dk`;
}
function fmtMgrs([lon, lat]) {
  const raw = mgrs.forward([lon, lat], 5);
  const m = raw.match(/^(\d{1,2}[C-X])([A-Z]{2})(\d{5})(\d{5})$/);
  return m ? `${m[1]} ${m[2]} ${m[3]} ${m[4]}` : raw;
}
const fmtDD = ([lon, lat]) => `${lat.toFixed(5)}, ${lon.toFixed(5)}`;

function toast(text, error = false) {
  const t = $("toast");
  t.textContent = text;
  t.className = error ? "error" : "";
  t.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => (t.hidden = true), error ? 5000 : 2500);
}

async function api(path, body) {
  const opts = body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : {};
  const res = await fetch(`/api/${path}`, opts);
  const isJson = res.headers.get("content-type")?.includes("json");
  const data = isJson ? await res.json() : await res.blob();
  if (!res.ok) {
    const detail = isJson ? data.detail : res.statusText;
    throw new Error(Array.isArray(detail) ? detail.map((d) => d.msg).join(", ") : detail);
  }
  return data;
}

async function busy(fn) {
  $("busy").hidden = false;
  try {
    return await fn();
  } catch (err) {
    toast(err.message, true);
  } finally {
    $("busy").hidden = true;
  }
}

function params(overrides = {}) {
  return {
    model: $("model").value,
    max_slope_deg: Number($("maxSlope").value),
    speed_factor: Number($("speed").value),
    rubble_factor: Number($("rubble").value),
    use_paths: $("usePaths").checked,
    use_damage: $("useDamage").checked,
    ...overrides,
  };
}

function download(blob, name) {
  const url = URL.createObjectURL(blob);
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ------------------------------------------------------------------ harita
const map = new maplibregl.Map({
  container: "map",
  style: BASEMAPS.liberty,
  center: [36.16, 36.2],
  zoom: 11,
  attributionControl: { compact: true },
  canvasContextAttributes: { preserveDrawingBuffer: true },  // görev kartı için harita görüntüsü
});
map.addControl(new maplibregl.NavigationControl(), "top-right");
map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-right");
map.getCanvas().style.cursor = "crosshair";

let offline = false;
function goOffline() {
  if (offline || map.isStyleLoaded()) return;
  offline = true;
  map.setStyle(OFFLINE_STYLE);
  toast("Altlık haritaya ulaşılamadı, çevrimdışı görünüme geçildi. Gölgeli kabartmayı açabilirsiniz.", true);
}
const styleTimer = setTimeout(goOffline, 8000);
map.on("error", (e) => {
  if (!map.isStyleLoaded() && /style|Failed to fetch|NetworkError/i.test(e.error?.message ?? "")) goOffline();
});
map.once("style.load", () => clearTimeout(styleTimer));

function addImage(id, url, opacity = 1, visible = true) {
  if (!state.region) return;
  map.addSource(id, { type: "image", url, coordinates: state.region.corners });
  map.addLayer({
    id, type: "raster", source: id,
    paint: { "raster-opacity": opacity, "raster-resampling": "nearest", "raster-fade-duration": 0 },
    layout: { visibility: visible ? "visible" : "none" },
  });
}

function setImage(id, image) {
  const src = map.getSource(id);
  if (!src) return;
  if (image) {
    src.updateImage({ url: image.url, coordinates: image.coordinates });
    map.setLayoutProperty(id, "visibility", "visible");
  } else {
    map.setLayoutProperty(id, "visibility", "none");
  }
}

// Stil her değiştiğinde (altlık seçimi) kendi katmanlarımızı yeniden ekliyoruz.
function addOverlays() {
  if (!state.region || map.getSource("region-outline")) return;
  for (const l of state.region.layers) {
    const cfg = state.layers[l.id];
    addImage(`layer-${l.id}`, `/api/layers/${l.id}.png`, cfg.opacity, cfg.on);
  }
  const blank = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=";
  addImage("reach-img", state.reach.result?.image.url ?? blank, 1, !!state.reach.result);
  addImage("view-img", state.view.result?.image.url ?? blank, 1, !!state.view.result);

  const c = state.region.corners;
  addFeatureOverlays();
  addWaterOverlays();
  map.addSource("region-outline", {
    type: "geojson",
    data: { type: "Feature", geometry: { type: "Polygon", coordinates: [[...c, c[0]]] } },
  });
  map.addLayer({ id: "region-outline", type: "line", source: "region-outline",
    paint: { "line-color": "#333", "line-width": 1.5, "line-dasharray": [3, 2] } });

  map.addSource("reach-contours", { type: "geojson", data: state.reach.result?.contours ?? EMPTY });
  map.addLayer({ id: "reach-contours", type: "line", source: "reach-contours",
    paint: { "line-color": "#7f0000", "line-width": 1, "line-opacity": 0.7 } });
  if (map.getStyle().glyphs) map.addLayer({ id: "reach-labels", type: "symbol", source: "reach-contours",
    layout: { "symbol-placement": "line", "text-field": ["concat", ["to-string", ["get", "minutes"]], " dk"],
      "text-size": 11, "text-font": ["Noto Sans Regular"] },
    paint: { "text-color": "#7f0000", "text-halo-color": "#fff", "text-halo-width": 1.5 } });

  map.addSource("routes", { type: "geojson", data: routesGeoJSON() });
  map.addLayer({ id: "routes-casing", type: "line", source: "routes",
    paint: { "line-color": "#fff", "line-width": 7 }, layout: { "line-cap": "round", "line-join": "round" } });
  map.addLayer({ id: "routes", type: "line", source: "routes",
    paint: { "line-color": ["get", "color"], "line-width": 4,
      "line-dasharray": ["case", ["==", ["get", "model"], "tobler"], ["literal", [2, 1.5]], ["literal", [1, 0]]] },
    layout: { "line-cap": "round", "line-join": "round" } });

  map.addSource("hover", { type: "geojson", data: EMPTY });
  map.addLayer({ id: "hover", type: "circle", source: "hover",
    paint: { "circle-radius": 6, "circle-color": "#fff", "circle-stroke-color": "#000", "circle-stroke-width": 2 } });
}
map.on("style.load", addOverlays);

const SEGMENT_COLORS = { arac: "#5b2a86", yaya: "#c0392b" };
function routesGeoJSON() {
  if (state.multi) {
    return { type: "FeatureCollection", features: state.multi.segments.map((f) => ({
      ...f, properties: { model: f.properties.kind, color: SEGMENT_COLORS[f.properties.kind] } })) };
  }
  const features = Object.values(state.routes).map((f) => ({
    ...f, properties: { model: f.properties.model, color: ROUTE_COLORS[f.properties.model] },
  }));
  return { type: "FeatureCollection", features };
}

// ------------------------------------------------------------------ bölge yükleme
async function loadRegion() {
  try {
    state.region = await api("region");
  } catch (err) {
    toast(`Bölge verisi yüklenemedi: ${err.message}`, true);
    return;
  }
  const r = state.region;
  $("regionName").textContent = r.name;
  for (const l of r.layers) state.layers[l.id] = { on: l.id === "hillshade", opacity: l.id === "hillshade" ? 0.55 : 0.7 };
  if (!r.has_osm) {
    $("usePaths").checked = false;
    $("usePaths").disabled = true;
    $("usePaths").parentElement.title = "Bu bölge için OSM verisi hazırlanmamış";
  }
  if (r.offline_basemap) {
    maplibregl.addProtocol("pmtiles", new pmtiles.Protocol().tile);
    $("offlineOpt").hidden = false;
    document.querySelector("input[name=basemap][value=offline]").checked = true;
    offline = true;  // çevrimiçi altlık zaman aşımı uyarısını kapat
    map.setStyle(styleFor("offline"));
  }
  buildLayerPanel();
  buildLegends();
  $("waterKind").hidden = !r.has_sea;
  $("useDamageLbl").hidden = !r.has_damage;
  map.fitBounds([[r.bounds[0], r.bounds[1]], [r.bounds[2], r.bounds[3]]], { padding: 30, duration: 0 });
  if (map.isStyleLoaded()) addOverlays();
  readHash();
}

function buildLayerPanel() {
  const list = $("layerList");
  list.innerHTML = "";
  for (const l of state.region.layers) {
    const cfg = state.layers[l.id];
    const row = document.createElement("div");
    row.className = "layer-row";
    row.innerHTML = `<label class="check"><input type="checkbox" ${cfg.on ? "checked" : ""}> ${l.name}</label>
      <input type="range" min="0.1" max="1" step="0.05" value="${cfg.opacity}" title="Saydamlık">`;
    const [chk, range] = row.querySelectorAll("input");
    chk.addEventListener("change", () => toggleLayer(l.id, chk.checked));
    range.addEventListener("input", () => {
      cfg.opacity = Number(range.value);
      map.setPaintProperty(`layer-${l.id}`, "raster-opacity", cfg.opacity);
    });
    row.dataset.layer = l.id;
    list.appendChild(row);
  }
}

function toggleLayer(id, on = !state.layers[id].on) {
  state.layers[id].on = on;
  map.setLayoutProperty(`layer-${id}`, "visibility", on ? "visible" : "none");
  const chk = document.querySelector(`[data-layer="${id}"] input[type=checkbox]`);
  if (chk) chk.checked = on;
}

function buildLegends() {
  $("lcLegend").innerHTML = state.region.legend.landcover
    .map((c) => `<li><span class="swatch" style="background:${c.color}"></span>${c.name}</li>`).join("");
  let lo = 0;
  $("slopeLegend").innerHTML = state.region.legend.slope.map((s) => {
    const label = s.max_deg >= 90 ? `${lo}°+` : `${lo}–${s.max_deg}°`;
    lo = s.max_deg;
    return `<li><span class="swatch" style="background:${s.color}"></span>${label}</li>`;
  }).join("");
}

// ------------------------------------------------------------------ sekmeler
function setTab(tab) {
  state.tab = tab;
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  document.querySelectorAll(".tab").forEach((s) => s.classList.toggle("active", s.id === `tab-${tab}`));
  $("profile").hidden = tab !== "route" || !primaryRoute() || !!state.multi;
  if (!$("profile").hidden) drawProfile();
}
document.querySelectorAll("#tabs button").forEach((b) => b.addEventListener("click", () => setTab(b.dataset.tab)));

// Haritaya tıklama, açık sekmeye göre farklı iş yapar
function handlePoint(lngLat, { shift = false } = {}) {
  const p = [lngLat[0], lngLat[1]];
  if (state.tab === "route" && state.travel.pickPark) setParkPoint(p);
  else if (state.tab === "route" || state.tab === "layers") addWaypoint(p, shift);
  else if (state.tab === "reach") (state.sub.reach === "water" ? setWaterPoint : setReachPoint)(p);
  else if (state.tab === "view") (state.sub.view === "lz" ? setLzPoint : setViewPoint)(p);
}
map.on("click", (e) => handlePoint([e.lngLat.lng, e.lngLat.lat], { shift: e.originalEvent.shiftKey }));

// ------------------------------------------------------------------ ROTA
function makeMarker(color, draggable = true) {
  return new maplibregl.Marker({ color, draggable });
}

function addWaypoint(p, nearest = false) {
  let index = state.waypoints.length;
  if (nearest && state.waypoints.length >= 2) index = bestInsertIndex(p);
  state.waypoints.splice(index, 0, p);
  renderWaypoints();
  updateRoute();
}

// En az uzatan yere ara nokta ekle (Shift+tık)
function bestInsertIndex(p) {
  const d = (a, b) => Math.hypot(a[0] - b[0], (a[1] - b[1]) * 1.25);
  let best = 1, bestCost = Infinity;
  for (let i = 1; i < state.waypoints.length; i++) {
    const a = state.waypoints[i - 1], b = state.waypoints[i];
    const cost = d(a, p) + d(p, b) - d(a, b);
    if (cost < bestCost) [best, bestCost] = [i, cost];
  }
  return best;
}

function removeWaypoint(i) {
  state.waypoints.splice(i, 1);
  renderWaypoints();
  updateRoute();
}

function renderWaypoints() {
  state.markers.forEach((m) => m.remove());
  const n = state.waypoints.length;
  state.markers = state.waypoints.map((p, i) => {
    const color = i === 0 ? "#2a9d8f" : i === n - 1 && n > 1 ? "#1d1d1b" : "#e9a23b";
    const m = makeMarker(color).setLngLat(p).addTo(map);
    m.on("dragend", () => {
      const ll = m.getLngLat();
      state.waypoints[i] = [ll.lng, ll.lat];
      renderWaypoints();
      updateRoute();
    });
    m.getElement().addEventListener("contextmenu", (e) => {
      e.preventDefault();
      e.stopPropagation();
      removeWaypoint(i);
    });
    return m;
  });
  $("waypoints").innerHTML = state.waypoints.map((p, i) => {
    const label = i === 0 ? "Başlangıç" : i === n - 1 ? "Bitiş" : `Ara ${i}`;
    return `<li><span><b>${label}</b> <span class="mono">${fmtMgrs(p)}</span></span>
      <button data-i="${i}" title="Sil">×</button></li>`;
  }).join("");
  $("waypoints").querySelectorAll("button").forEach((b) =>
    b.addEventListener("click", () => removeWaypoint(Number(b.dataset.i))));
}

async function updateRoute() {
  const id = ++state.requestId;
  const ready = state.waypoints.length >= 2;
  ["gpxBtn", "geojsonBtn", "shareBtn", "sheetBtn"].forEach((b) => ($(b).disabled = !ready));
  if (!ready) {
    state.routes = {};
    state.multi = null;
    refreshRoutes();
    return;
  }
  if (state.travel.mode !== "yaya") return runMulti(id);
  state.multi = null;
  await busy(async () => {
    const body = { points: state.waypoints, params: params() };
    if ($("compare").checked) {
      const res = await api("route/compare", body);
      if (id !== state.requestId) return;
      state.routes = res.routes;
      state.overlap = res.overlap_percent;
    } else {
      const feature = await api("route", body);
      if (id !== state.requestId) return;
      state.routes = { [feature.properties.model]: feature };
      state.overlap = null;
    }
    refreshRoutes();
    writeHash();
  });
}

function primaryRoute() {
  return state.routes[$("model").value] ?? Object.values(state.routes)[0];
}

function refreshRoutes() {
  map.getSource("routes")?.setData(routesGeoJSON());
  if (state.multi) {
    $("profile").hidden = true;
    $("routeResult").hidden = false;
    renderMultiResult();
    return;
  }
  const route = primaryRoute();
  $("routeResult").hidden = !route;
  $("profile").hidden = !route || state.tab !== "route";
  if (!route) return;
  renderRouteResult(route);
  drawProfile();
}

function renderRouteResult(route) {
  const s = route.properties.stats;
  const lcColors = Object.fromEntries(state.region.legend.landcover.map((c) => [c.code, c.color]));
  const bar = s.landcover.map((c) =>
    `<i style="width:${c.percent}%;background:${lcColors[c.code] ?? "#999"}" title="${c.name}: %${c.percent}"></i>`).join("");
  const top = s.landcover.slice(0, 3).map((c) => `${c.name} %${c.percent}`).join(" · ");
  const surface = s.surface.filter((c) => c.code > 0).map((c) => `${c.name} %${c.percent}`).join(" · ");
  let html = `<dl>
    <dt>Mesafe</dt><dd>${fmtKm(s.distance_m)}</dd>
    <dt>Tahmini süre</dt><dd>${fmtTime(s.duration_s)}</dd>
    <dt>Tırmanış / iniş</dt><dd>${Math.round(s.ascent_m)} m / ${Math.round(s.descent_m)} m</dd>
    <dt>Yükseklik</dt><dd>${Math.round(s.min_elevation_m)}–${Math.round(s.max_elevation_m)} m</dd>
    <dt>En dik nokta</dt><dd>${s.max_slope_deg}°</dd>
  </dl>
  <div class="bar">${bar}</div><div class="small muted">${top}</div>`;
  if (surface) html += `<div class="small muted">Yol/patika: ${surface}</div>`;

  if (state.overlap !== null && state.routes.tobler && state.routes.arazi) {
    const a = state.routes.arazi.properties.stats, t = state.routes.tobler.properties.stats;
    html += `<table class="compare-table">
      <tr><th></th><th><span class="swatch" style="background:${ROUTE_COLORS.arazi}"></span>Arazi</th>
        <th><span class="swatch" style="background:${ROUTE_COLORS.tobler}"></span>Tobler</th></tr>
      <tr><td>Mesafe</td><td>${fmtKm(a.distance_m)}</td><td>${fmtKm(t.distance_m)}</td></tr>
      <tr><td>Süre (kendi modeline göre)</td><td>${fmtTime(a.duration_s)}</td><td>${fmtTime(t.duration_s)}</td></tr>
      <tr><td>Tırmanış</td><td>${Math.round(a.ascent_m)} m</td><td>${Math.round(t.ascent_m)} m</td></tr>
      </table>
      <div class="small muted">Rotaların örtüşmesi: %${state.overlap} (60 m tolerans)</div>`;
  }
  $("routeResult").innerHTML = html;
}

["model", "compare", "maxSlope", "rubble", "usePaths", "speed", "vehicle", "offroad", "useDamage"].forEach((id) =>
  $(id).addEventListener("change", () => {
    updateRoute();
    if (state.reach.point) runReach();
  }));
$("speedPreset").addEventListener("change", (e) => {
  if (e.target.value === "custom") return;
  $("speed").value = e.target.value;
  $("speedVal").textContent = Number(e.target.value).toFixed(2);
  $("speed").dispatchEvent(new Event("change"));
});
$("speed").addEventListener("input", (e) => {
  $("speedVal").textContent = Number(e.target.value).toFixed(2);
  $("speedPreset").value = [...$("speedPreset").options].some((o) => o.value === e.target.value) ? e.target.value : "custom";
});
$("maxSlope").addEventListener("input", (e) => ($("slopeVal").textContent = e.target.value));
$("rubble").addEventListener("input", (e) => ($("rubbleVal").textContent = Number(e.target.value).toFixed(2)));

$("gpxBtn").addEventListener("click", () => busy(async () => {
  download(await api("route.gpx", { points: state.waypoints, params: params() }), "rota.gpx");
}));
$("geojsonBtn").addEventListener("click", () => {
  const fc = { type: "FeatureCollection", features: state.multi ? state.multi.segments : Object.values(state.routes) };
  download(new Blob([JSON.stringify(fc)], { type: "application/geo+json" }), "rota.geojson");
});
$("shareBtn").addEventListener("click", async () => {
  writeHash();
  await navigator.clipboard.writeText(location.href);
  toast("Bağlantı panoya kopyalandı");
});
$("clearRoute").addEventListener("click", clearRoute);

function clearRoute() {
  state.waypoints = [];
  clearPark();
  renderWaypoints();
  updateRoute();
  history.replaceState(null, "", location.pathname);
}

// ------------------------------------------------------------------ yükseklik profili
const canvas = $("profileCanvas");
function drawProfile(hoverIndex = null) {
  const route = primaryRoute();
  if (!route) return;
  const { distance_m: dist, elevation_m: elev } = route.properties.profile;
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  canvas.width = w * dpr;
  canvas.height = h * dpr;
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, w, h);
  const pad = { l: 44, r: 12, t: 12, b: 22 };
  const maxD = dist[dist.length - 1] || 1;
  const minE = Math.min(...elev), maxE = Math.max(...elev);
  const span = Math.max(maxE - minE, 20);
  const x = (d) => pad.l + (d / maxD) * (w - pad.l - pad.r);
  const y = (e) => h - pad.b - ((e - minE) / span) * (h - pad.t - pad.b);

  ctx.fillStyle = "#6b6b66";
  ctx.font = "10px system-ui";
  ctx.fillText(`${Math.round(maxE)} m`, 4, pad.t + 4);
  ctx.fillText(`${Math.round(minE)} m`, 4, h - pad.b);
  ctx.fillText("0", pad.l, h - 6);
  ctx.fillText(fmtKm(maxD), w - pad.r - 40, h - 6);

  ctx.beginPath();
  ctx.moveTo(x(0), h - pad.b);
  dist.forEach((d, i) => ctx.lineTo(x(d), y(elev[i])));
  ctx.lineTo(x(maxD), h - pad.b);
  ctx.closePath();
  ctx.fillStyle = "rgba(192,57,43,.15)";
  ctx.fill();
  ctx.beginPath();
  dist.forEach((d, i) => (i ? ctx.lineTo(x(d), y(elev[i])) : ctx.moveTo(x(d), y(elev[i]))));
  ctx.strokeStyle = ROUTE_COLORS[route.properties.model];
  ctx.lineWidth = 1.5;
  ctx.stroke();

  for (const wi of route.properties.waypoint_index) {
    ctx.fillStyle = "#1d1d1b";
    ctx.fillRect(x(dist[wi]) - 1, pad.t, 2, h - pad.t - pad.b);
  }
  if (hoverIndex !== null) {
    ctx.strokeStyle = "#000";
    ctx.beginPath();
    ctx.moveTo(x(dist[hoverIndex]), pad.t);
    ctx.lineTo(x(dist[hoverIndex]), h - pad.b);
    ctx.stroke();
  }
  canvas._scale = { pad, w, maxD };
}

canvas.addEventListener("mousemove", (e) => {
  const route = primaryRoute();
  if (!route || !canvas._scale) return;
  const { pad, w, maxD } = canvas._scale;
  const d = ((e.offsetX - pad.l) / (w - pad.l - pad.r)) * maxD;
  const prof = route.properties.profile;
  let i = prof.distance_m.findIndex((v) => v >= d);
  if (i < 0) i = prof.distance_m.length - 1;
  drawProfile(i);
  const p = route.geometry.coordinates[i];
  map.getSource("hover")?.setData({ type: "Point", coordinates: p });
  const tip = $("profileTip");
  tip.hidden = false;
  tip.textContent = `${fmtKm(prof.distance_m[i])} · ${Math.round(prof.elevation_m[i])} m · ${fmtTime(prof.time_s[i])}`;
});
canvas.addEventListener("mouseleave", () => {
  map.getSource("hover")?.setData(EMPTY);
  $("profileTip").hidden = true;
  drawProfile();
});
window.addEventListener("resize", () => drawProfile());

// ------------------------------------------------------------------ ARAMA ALANI
function setReachPoint(p) {
  state.reach.point = p;
  $("probBtn").disabled = false;
  state.reach.marker?.remove();
  state.reach.marker = makeMarker("#7f0000").setLngLat(p).addTo(map);
  state.reach.marker.on("dragend", () => {
    const ll = state.reach.marker.getLngLat();
    state.reach.point = [ll.lng, ll.lat];
    runReach();
  });
  runReach();
}

async function runReach() {
  const p = state.reach.point;
  if (!p) return;
  $("reachPoint").textContent = `${fmtDD(p)} · ${fmtMgrs(p)}`;
  await busy(async () => {
    const res = await api("reachability", {
      point: p,
      minutes: Number($("minutes").value),
      direction: document.querySelector("input[name=dir]:checked").value,
      params: params(),
      travel: reachTravel(),
    });
    state.reach.result = res;
    setImage("reach-img", res.image);
    map.getSource("reach-contours")?.setData(res.contours);
    const dir = document.querySelector("input[name=dir]:checked").value === "from" ? "ulaşılabilen" : "buraya ulaşabilen";
    $("reachResult").hidden = false;
    $("reachResult").innerHTML = `<dl><dt>Alan</dt><dd>${res.stats.area_km2} km²</dd>
      <dt>Eş-süre çizgileri</dt><dd>${res.stats.levels.join(", ")} dk</dd></dl>
      <div class="small muted">${$("minutes").value} dakikada ${dir} bölge (${reachModeLabel()}).</div>`;
  });
}
$("minutes").addEventListener("input", (e) => {
  $("minutesVal").textContent = e.target.value;
  $("reachMax").textContent = `${e.target.value} dk`;
});
$("minutes").addEventListener("change", runReach);
document.querySelectorAll("input[name=dir]").forEach((r) => r.addEventListener("change", runReach));
$("clearReach").addEventListener("click", clearReach);
function clearReach() {
  state.reach.marker?.remove();
  state.reach = { point: null, marker: null, result: null };
  setImage("reach-img", null);
  map.getSource("reach-contours")?.setData(EMPTY);
  $("reachResult").hidden = true;
  $("reachPoint").textContent = "Nokta seçilmedi";
}

// ------------------------------------------------------------------ GÖRÜŞ ALANI
function setViewPoint(p) {
  state.view.point = p;
  $("covBtn").disabled = false;
  state.view.marker?.remove();
  state.view.marker = makeMarker("#0077b6").setLngLat(p).addTo(map);
  state.view.marker.on("dragend", () => {
    const ll = state.view.marker.getLngLat();
    state.view.point = [ll.lng, ll.lat];
    runView();
  });
  runView();
}

async function runView() {
  const p = state.view.point;
  if (!p) return;
  $("viewPoint").textContent = `${fmtDD(p)} · ${fmtMgrs(p)}`;
  await busy(async () => {
    const res = await api("viewshed", {
      point: p,
      observer_h: Number($("observerPreset").value),
      target_h: Number($("target").value),
      radius_m: Number($("radius").value) * 1000,
    });
    state.view.result = res;
    setImage("view-img", res.image);
    $("viewResult").hidden = false;
    $("viewResult").innerHTML = `<dl><dt>Görünen alan</dt><dd>${res.stats.visible_km2} km²</dd>
      <dt>Yarıçap içindeki oran</dt><dd>%${res.stats.visible_percent}</dd>
      <dt>Zemin yüksekliği</dt><dd>${res.stats.observer_elevation_m} m</dd></dl>`;
  });
}
$("target").addEventListener("input", (e) => ($("targetVal").textContent = e.target.value));
$("radius").addEventListener("input", (e) => ($("radiusVal").textContent = e.target.value));
["observerPreset", "target", "radius"].forEach((id) => $(id).addEventListener("change", runView));
$("clearView").addEventListener("click", clearView);
function clearView() {
  state.view.marker?.remove();
  state.view = { point: null, marker: null, result: null };
  setImage("view-img", null);
  $("viewResult").hidden = true;
  $("viewPoint").textContent = "Nokta seçilmedi";
}

// ------------------------------------------------------------------ altlık
// Yerel PMTiles altlığı: internet gerektirmez (scripts/prepare_basemap.py ile hazırlanır).
function offlineStyle(url) {
  return {
    version: 8,
    glyphs: `${location.origin}/basemap/fonts/{fontstack}/{range}.pbf`,
    sprite: `${location.origin}/basemap/sprites/v4/light`,
    sources: {
      protomaps: { type: "vector", url: `pmtiles://${location.origin}${url}`,
        attribution: '<a href="https://protomaps.com">Protomaps</a> © <a href="https://openstreetmap.org">OpenStreetMap</a>' },
    },
    layers: basemaps.layers("protomaps", basemaps.namedFlavor("light"), { lang: "tr" }),
  };
}
const styleFor = (key) => (key === "offline" ? offlineStyle(state.region.offline_basemap) : BASEMAPS[key]);
document.querySelectorAll("input[name=basemap]").forEach((r) =>
  r.addEventListener("change", () => map.setStyle(styleFor(r.value))));

// ------------------------------------------------------------------ koordinat arama
$("search").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = $("searchInput").value.trim();
  if (!q) return;
  busy(async () => {
    const c = await api(`coords/parse?q=${encodeURIComponent(q)}`);
    $("searchResult").textContent = `${c.lat}, ${c.lon} · ${c.dms} · ${c.mgrs}`;
    map.flyTo({ center: [c.lon, c.lat], zoom: Math.max(map.getZoom(), 13) });
    handlePoint([c.lon, c.lat]);
    $("searchInput").blur();
  });
});

// ------------------------------------------------------------------ durum çubuğu
let pointTimer = null;
map.on("mousemove", (e) => {
  const p = [e.lngLat.lng, e.lngLat.lat];
  state.cursor = p;
  $("stCoord").textContent = fmtDD(p);
  $("stMgrs").textContent = fmtMgrs(p);
  clearTimeout(pointTimer);
  pointTimer = setTimeout(async () => {
    try {
      const info = await api(`point?lon=${p[0]}&lat=${p[1]}`);
      $("stInfo").textContent = info.in_region
        ? `${info.elevation_m} m · eğim ${info.slope_deg}° · ${info.landcover}`
        : "bölge dışı";
    } catch { /* durum çubuğu hatası önemsiz */ }
  }, 150);
});

// ------------------------------------------------------------------ bağlantı (URL) durumu
function writeHash() {
  if (state.waypoints.length < 2) return;
  const p = params();
  const h = new URLSearchParams({
    p: state.waypoints.map(([lo, la]) => `${lo.toFixed(5)},${la.toFixed(5)}`).join(";"),
    m: p.model, ms: p.max_slope_deg, s: p.speed_factor, rb: p.rubble_factor, up: p.use_paths ? 1 : 0,
    tm: state.travel.mode, v: $("vehicle").value, off: $("offroad").checked ? 1 : 0,
  });
  history.replaceState(null, "", `#${h}`);
}

function readHash() {
  const h = new URLSearchParams(location.hash.slice(1));
  if (!h.get("p")) return;
  const set = (id, v) => { if (v !== null) { $(id).value = v; $(id).dispatchEvent(new Event("input")); } };
  set("model", h.get("m"));
  set("maxSlope", h.get("ms"));
  set("speed", h.get("s"));
  set("rubble", h.get("rb"));
  if (h.get("up") !== null && !$("usePaths").disabled) $("usePaths").checked = h.get("up") === "1";
  if (h.get("v")) $("vehicle").dataset.pending = h.get("v");
  if (h.get("off") !== null) $("offroad").checked = h.get("off") === "1";
  if (h.get("tm")) setTravelMode(h.get("tm"), false);
  state.waypoints = h.get("p").split(";").map((s) => s.split(",").map(Number));
  renderWaypoints();
  updateRoute();
}

// ------------------------------------------------------------------ klavye kısayolları
document.addEventListener("keydown", (e) => {
  if (e.target.matches("input[type=text], input:not([type]), select, textarea")) {
    if (e.key === "Escape") e.target.blur();
    return;
  }
  const tabs = { 1: "route", 2: "reach", 3: "view", 4: "layers" };
  const modes = { y: "yaya", a: "arac", k: "karisik" };
  if (tabs[e.key]) setTab(tabs[e.key]);
  else if (state.tab === "route" && modes[e.key.toLowerCase()] && !e.ctrlKey && !e.metaKey) setTravelMode(modes[e.key.toLowerCase()]);
  else if (e.key.toLowerCase() === "w") toggleLayer("waterways");
  else if (e.key === "/") { e.preventDefault(); $("searchInput").focus(); }
  else if (e.key === "?") $("help").showModal();
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
    e.preventDefault();
    if (state.waypoints.length) removeWaypoint(state.waypoints.length - 1);
  } else if (e.key === "Escape") {
    ({ route: clearRoute,
       reach: () => (state.sub.reach === "water" ? clearWater() : (clearReach(), clearProb())),
       view: () => (state.sub.view === "lz" ? clearLz() : (clearView(), clearCov())) }[state.tab] ?? (() => {}))();
  } else if (e.key.toLowerCase() === "h") toggleLayer("hillshade");
  else if (e.key.toLowerCase() === "e") toggleLayer("slope");
  else if (e.key.toLowerCase() === "o") toggleLayer("landcover");
  else if (e.key.toLowerCase() === "c" && state.cursor) {
    navigator.clipboard.writeText(fmtMgrs(state.cursor)).then(() => toast(`Kopyalandı: ${fmtMgrs(state.cursor)}`));
  }
});
$("helpBtn").addEventListener("click", () => $("help").showModal());
map.getContainer().addEventListener("contextmenu", (e) => e.preventDefault());

loadRegion();
