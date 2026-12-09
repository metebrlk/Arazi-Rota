// Arazi Rota ön yüzü: harita, nokta seçimi, rota çizimi ve GPX indirme.

// Geçici altlık: OpenFreeMap (ücretsiz, anahtar gerektirmez).
// Pilot bölge seçilince kendi PMTiles dosyamıza geçeceğiz.
const map = new maplibregl.Map({
  container: "map",
  style: "https://tiles.openfreemap.org/styles/liberty",
  center: [36.16, 36.2],
  zoom: 11,
});
map.addControl(new maplibregl.NavigationControl(), "top-right");
map.addControl(new maplibregl.ScaleControl({ unit: "metric" }));

const $ = (id) => document.getElementById(id);
const state = { start: null, end: null, markers: [] };

function formatPoint([lon, lat]) {
  return `${lat.toFixed(5)}, ${lon.toFixed(5)}<br>${mgrs.forward([lon, lat], 5)}`;
}

function formatDuration(seconds) {
  const m = Math.round(seconds / 60);
  return m < 60 ? `${m} dk` : `${Math.floor(m / 60)} sa ${m % 60} dk`;
}

function requestBody() {
  return JSON.stringify({ start: state.start, end: state.end, max_slope_deg: Number($("slope").value) });
}

async function drawRoute() {
  $("error").textContent = "";
  const res = await fetch("/api/route", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: requestBody(),
  });
  const data = await res.json();
  if (!res.ok) {
    $("error").textContent = data.detail ?? "Rota bulunamadı";
    return;
  }
  map.getSource("route").setData(data);
  $("distance").textContent = `${(data.properties.distance_m / 1000).toFixed(2)} km`;
  $("duration").textContent = formatDuration(data.properties.duration_s);
  $("gpx").disabled = false;
}

async function downloadGpx() {
  const res = await fetch("/api/route.gpx", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: requestBody(),
  });
  const url = URL.createObjectURL(await res.blob());
  Object.assign(document.createElement("a"), { href: url, download: "rota.gpx" }).click();
  URL.revokeObjectURL(url);
}

function reset() {
  state.markers.forEach((m) => m.remove());
  Object.assign(state, { start: null, end: null, markers: [] });
  map.getSource("route").setData({ type: "FeatureCollection", features: [] });
  ["start", "end", "distance", "duration"].forEach((id) => ($(id).textContent = "-"));
  $("error").textContent = "";
  $("gpx").disabled = true;
}

map.on("load", () => {
  map.addSource("route", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
  map.addLayer({
    id: "route", type: "line", source: "route",
    paint: { "line-color": "#d7263d", "line-width": 4 },
    layout: { "line-cap": "round", "line-join": "round" },
  });
});

map.on("mousemove", (e) => ($("cursor").innerHTML = formatPoint([e.lngLat.lng, e.lngLat.lat])));

map.on("click", (e) => {
  const point = [e.lngLat.lng, e.lngLat.lat];
  if (state.start && state.end) reset();
  const key = state.start ? "end" : "start";
  state[key] = point;
  $(key).innerHTML = formatPoint(point);
  state.markers.push(
    new maplibregl.Marker({ color: key === "start" ? "#2a9d8f" : "#264653" }).setLngLat(point).addTo(map)
  );
  if (state.end) drawRoute();
});

$("slope").addEventListener("input", (e) => ($("slopeVal").textContent = e.target.value));
$("slope").addEventListener("change", () => state.end && drawRoute());
$("gpx").addEventListener("click", downloadGpx);
$("reset").addEventListener("click", reset);
