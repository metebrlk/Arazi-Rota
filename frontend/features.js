// Saha özellikleri: kayıp kişi olasılığı, çoklu gözcü, helikopter iniş alanı,
// GPX izi karşılaştırma ve yazdırılabilir görev kartı. app.js'teki ortak yardımcıları kullanır.
"use strict";

const extra = {
  prob: null, probMarkers: [],
  cov: null, covMarkers: [],
  lz: { point: null, marker: null, result: null, markers: [] },
  track: null,
  profiles: {},
};

const BLANK_PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=";

// app.js'teki addOverlays tarafından çağrılır (altlık değişince de)
function addFeatureOverlays() {
  addImage("prob-img", extra.prob?.image.url ?? BLANK_PNG, 0.85, !!extra.prob);
  addImage("sector-img", extra.prob?.sectors_image.url ?? BLANK_PNG, 1, !!extra.prob);
  addImage("cov-img", extra.cov?.image.url ?? BLANK_PNG, 1, !!extra.cov);
  addImage("lz-img", extra.lz.result?.image.url ?? BLANK_PNG, 1, !!extra.lz.result);
  map.addSource("track", { type: "geojson", data: extra.track?.geojson ?? EMPTY });
  map.addLayer({ id: "track", type: "line", source: "track",
    paint: { "line-color": "#6a3d9a", "line-width": 3, "line-dasharray": [1, 1] } });
}

function pin(label, color, lngLat, onClick) {
  const el = document.createElement("div");
  el.className = "pin";
  el.style.background = color;
  el.textContent = label;
  if (onClick) el.addEventListener("click", (e) => { e.stopPropagation(); onClick(); });
  return new maplibregl.Marker({ element: el }).setLngLat(lngLat).addTo(map);
}

const clearMarkers = (list) => { list.forEach((m) => m.remove()); list.length = 0; };
const flyTo = (lon, lat) => map.flyTo({ center: [lon, lat], zoom: Math.max(map.getZoom(), 14) });

// ------------------------------------------------------------------ kayıp kişi olasılığı
async function loadProfiles() {
  try {
    extra.profiles = await api("lpb/profiles");
  } catch { return; }
  const sel = $("lpbProfile");
  sel.innerHTML = Object.entries(extra.profiles)
    .map(([k, v]) => `<option value="${k}">${v.name}</option>`).join("") + `<option value="ozel">Özel (kendi değerlerim)</option>`;
  updateProfileInfo();
}
function updateProfileInfo() {
  const v = $("lpbProfile").value;
  $("customQ").hidden = v !== "ozel";
  const p = extra.profiles[v];
  $("lpbSource").textContent = p ? `Kaynak: ${p.source}. Yüzdelikler: ${p.quantiles_km.join(" / ")} km.` : "";
}
$("lpbProfile").addEventListener("change", updateProfileInfo);
$("sectors").addEventListener("input", (e) => ($("sectorsVal").textContent = e.target.value));

async function runProb() {
  const p = state.reach.point;
  if (!p) return toast("Önce haritada son görülme noktasını seçin", true);
  const profile = $("lpbProfile").value;
  const body = { point: p, mode: $("lpbMode").value, sectors: Number($("sectors").value), params: params() };
  if (profile === "ozel") {
    body.quantiles_km = $("lpbQuantiles").value.split(/[,;\s]+/).filter(Boolean).map((x) => Number(x.replace(",", ".")));
  } else body.profile = profile;
  await busy(async () => {
    const res = await api("probability", body);
    extra.prob = res;
    setImage("prob-img", res.image);
    setImage("sector-img", res.sectors_image);
    clearMarkers(extra.probMarkers);
    res.sectors.forEach((s) => extra.probMarkers.push(pin(s.priority, s.color, [s.lon, s.lat], () => flyTo(s.lon, s.lat))));
    const st = res.stats;
    const rows = res.sectors.map((s) => `<li data-lon="${s.lon}" data-lat="${s.lat}">
        <span class="num" style="background:${s.color}">${s.priority}</span>
        <span><b>POA %${s.poa_percent}</b> · ${s.area_km2} km² · %${s.density_percent_per_km2}/km²<br>
        <span class="mono">${s.mgrs}</span></span></li>`).join("");
    $("probResult").hidden = false;
    $("probResult").innerHTML = `<dl>
        <dt>Medyan mesafe</dt><dd>${st.median_km} km</dd>
        <dt>Bölge içinde kalan olasılık</dt><dd>%${st.mass_inside_region_percent}</dd></dl>
      <div class="small muted">Sektörler, birim alandaki olasılığa (arama verimine) göre sıralıdır. POA: sektörün olasılığı.</div>
      <ul class="list">${rows}</ul>`;
    $("probResult").querySelectorAll("li").forEach((li) =>
      li.addEventListener("click", () => flyTo(Number(li.dataset.lon), Number(li.dataset.lat))));
    if (st.mass_inside_region_percent < 90) toast("Olasılığın önemli kısmı pilot bölgenin dışında kalıyor", true);
  });
}
function clearProb() {
  extra.prob = null;
  setImage("prob-img", null);
  setImage("sector-img", null);
  clearMarkers(extra.probMarkers);
  $("probResult").hidden = true;
}
$("probBtn").addEventListener("click", runProb);
$("clearProb").addEventListener("click", clearProb);

// ------------------------------------------------------------------ çoklu gözcü
function updateCovLabels() {
  const reach = $("covTarget").value === "reach";
  const r = $("covSize");
  if (reach) Object.assign(r, { min: 15, max: 240, step: 15 }); else Object.assign(r, { min: 1, max: 10, step: 0.5 });
  if (reach && Number(r.value) < 15) r.value = 90;
  if (!reach && Number(r.value) > 10) r.value = 3;
  $("covSizeLabel").textContent = reach ? "Süre" : "Yarıçap";
  $("covSizeUnit").textContent = reach ? "dk" : "km";
  $("covSizeVal").textContent = r.value;
}
$("covTarget").addEventListener("change", updateCovLabels);
$("covSize").addEventListener("input", (e) => ($("covSizeVal").textContent = e.target.value));
$("covK").addEventListener("input", (e) => ($("covKVal").textContent = e.target.value));

async function runCov() {
  const p = state.view.point;
  if (!p) return toast("Önce haritada bir nokta seçin", true);
  const reach = $("covTarget").value === "reach";
  const body = {
    point: p, k: Number($("covK").value),
    observer_h: Number($("observerPreset").value), target_h: Number($("target").value),
    radius_m: Number($("radius").value) * 1000, params: params(),
  };
  if (reach) body.minutes = Number($("covSize").value); else body.target_radius_m = Number($("covSize").value) * 1000;
  await busy(async () => {
    const res = await api("coverage", body);
    extra.cov = res;
    setImage("cov-img", res.image);
    setImage("view-img", null);
    clearMarkers(extra.covMarkers);
    res.observers.forEach((o) => extra.covMarkers.push(pin(o.order, "#0077b6", [o.lon, o.lat], () => flyTo(o.lon, o.lat))));
    const rows = res.observers.map((o) => `<li data-lon="${o.lon}" data-lat="${o.lat}">
        <span class="num" style="background:#0077b6">${o.order}</span>
        <span>+%${o.gain_percent} (toplam %${o.cumulative_percent}) · ${Math.round(o.elevation_m)} m<br>
        <span class="mono">${o.mgrs}</span></span></li>`).join("");
    $("covResult").hidden = false;
    $("covResult").innerHTML = `<dl><dt>Hedef alan</dt><dd>${res.stats.target_km2} km²</dd>
        <dt>Görülen</dt><dd>%${res.stats.covered_percent}</dd>
        <dt>Denenen aday tepe</dt><dd>${res.stats.candidates}</dd></dl>
      <div class="small muted">Mavi: görülen, kırmızı: hiçbir gözcünün görmediği alan.</div>
      <ul class="list">${rows}</ul>`;
    $("covResult").querySelectorAll("li").forEach((li) =>
      li.addEventListener("click", () => flyTo(Number(li.dataset.lon), Number(li.dataset.lat))));
  });
}
function clearCov() {
  extra.cov = null;
  setImage("cov-img", null);
  clearMarkers(extra.covMarkers);
  $("covResult").hidden = true;
}
$("covBtn").addEventListener("click", runCov);
$("clearCov").addEventListener("click", clearCov);

// ------------------------------------------------------------------ helikopter iniş alanı
function setLzPoint(p) {
  extra.lz.point = p;
  extra.lz.marker?.remove();
  extra.lz.marker = makeMarker("#2b8a3e").setLngLat(p).addTo(map);
  extra.lz.marker.on("dragend", () => {
    const ll = extra.lz.marker.getLngLat();
    extra.lz.point = [ll.lng, ll.lat];
    runLz();
  });
  runLz();
}
["lzSlope", "lzRadius"].forEach((id) => $(id).addEventListener("input", (e) => ($(`${id}Val`).textContent = e.target.value)));
["lzSlope", "lzSize", "lzBuffer", "lzRadius"].forEach((id) => $(id).addEventListener("change", () => extra.lz.result && runLz()));

async function runLz() {
  const p = extra.lz.point;
  $("lzPoint").textContent = p ? `${fmtDD(p)} · ${fmtMgrs(p)}` : "Nokta seçilmedi (tüm bölge)";
  const body = {
    max_slope_deg: Number($("lzSlope").value), size: Number($("lzSize").value),
    obstacle_buffer: Number($("lzBuffer").value), limit: 25, params: params(),
  };
  if (p) Object.assign(body, { center: p, radius_m: Number($("lzRadius").value) * 1000, from_point: p });
  await busy(async () => {
    const res = await api("hlz", body);
    extra.lz.result = res;
    setImage("lz-img", res.image);
    clearMarkers(extra.lz.markers);
    res.candidates.forEach((c) => extra.lz.markers.push(pin(c.rank, "#2b8a3e", [c.lon, c.lat], () => flyTo(c.lon, c.lat))));
    const rows = res.candidates.map((c) => `<li data-lon="${c.lon}" data-lat="${c.lat}">
        <span class="num" style="background:#2b8a3e">${c.rank}</span>
        <span><b>${Math.round(c.area_m2 / 100) / 100} ha</b> · eğim ${c.mean_slope_deg}° · ${c.landcover_name}
        ${c.walk_min != null ? ` · <b>${fmtTime(c.walk_min * 60)}</b> yürüme` : ""}<br>
        <span class="mono">${c.mgrs}</span> · ${Math.round(c.elevation_m)} m</span></li>`).join("");
    $("lzResult").hidden = false;
    $("lzResult").innerHTML = `<dl><dt>Uygun alan</dt><dd>${res.stats.suitable_km2} km²</dd>
        <dt>Listelenen aday</dt><dd>${res.stats.count}</dd></dl>
      <div class="small muted">${p ? "Seçili noktadan yürüme süresine göre sıralı." : "Büyüklük ve düzlüğe göre sıralı."}</div>
      <ul class="list">${rows || "<li>Aday yok. Ölçütleri gevşetin.</li>"}</ul>`;
    $("lzResult").querySelectorAll("li[data-lon]").forEach((li) =>
      li.addEventListener("click", () => flyTo(Number(li.dataset.lon), Number(li.dataset.lat))));
  });
}
function clearLz() {
  extra.lz.marker?.remove();
  clearMarkers(extra.lz.markers);
  extra.lz = { point: null, marker: null, result: null, markers: [] };
  setImage("lz-img", null);
  $("lzResult").hidden = true;
  $("lzPoint").textContent = "Nokta seçilmedi (tüm bölge)";
}
$("lzBtn").addEventListener("click", runLz);
$("clearLz").addEventListener("click", clearLz);

// ------------------------------------------------------------------ GPX izi
function parseGpx(text) {
  const doc = new DOMParser().parseFromString(text, "application/xml");
  if (doc.querySelector("parsererror")) throw new Error("GPX dosyası okunamadı");
  let pts = [...doc.getElementsByTagName("trkpt")];
  if (!pts.length) pts = [...doc.getElementsByTagName("rtept")];
  if (pts.length < 2) throw new Error("GPX içinde iz noktası bulunamadı");
  const coords = [], times = [];
  for (const p of pts) {
    coords.push([Number(p.getAttribute("lon")), Number(p.getAttribute("lat"))]);
    const t = p.getElementsByTagName("time")[0]?.textContent;
    times.push(t ? Date.parse(t) / 1000 : null);
  }
  return { coords, times: times.some((t) => t !== null) ? times : null };
}

$("gpxFile").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  await busy(async () => {
    const { coords, times } = parseGpx(await file.text());
    // Çok uzun izleri seyrelt (sunucuya en fazla ~5000 nokta)
    const step = Math.max(1, Math.ceil(coords.length / 5000));
    const idx = coords.map((_, i) => i).filter((i) => i % step === 0 || i === coords.length - 1);
    const body = { track: idx.map((i) => coords[i]), params: params() };
    if (times) body.times = idx.map((i) => times[i]);
    if (state.waypoints.length >= 2) body.route_points = state.waypoints;
    const res = await api("track/compare", body);
    extra.track = { geojson: { type: "Feature", geometry: { type: "LineString", coordinates: coords } }, result: res };
    map.getSource("track")?.setData(extra.track.geojson);
    const b = coords.reduce((acc, [x, y]) => [Math.min(acc[0], x), Math.min(acc[1], y), Math.max(acc[2], x), Math.max(acc[3], y)],
      [Infinity, Infinity, -Infinity, -Infinity]);
    map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 60 });
    renderTrack(res, file.name);
  });
  e.target.value = "";
});

function renderTrack(r, name) {
  let html = `<div class="small muted">${name}: ${r.points} nokta, ${r.points_inside} tanesi bölge içinde</div><dl>
    <dt>Mesafe</dt><dd>${fmtKm(r.distance_m)}</dd>
    <dt>Tırmanış / iniş</dt><dd>${Math.round(r.ascent_m)} m / ${Math.round(r.descent_m)} m</dd>
    <dt>Model tahmini</dt><dd>${r.model_duration_s != null ? fmtTime(r.model_duration_s) : "hesaplanamadı (iz geçilemez sayılan yerden geçiyor)"}</dd>`;
  if (r.actual_duration_s != null) html += `<dt>Gerçek süre</dt><dd>${fmtTime(r.actual_duration_s)}</dd>`;
  if (r.actual_to_model_ratio != null) html += `<dt>Gerçek / model</dt><dd>${r.actual_to_model_ratio}</dd>`;
  html += "</dl>";
  if (r.deviation) {
    const d = r.deviation;
    html += `<div class="small" style="margin-top:6px"><b>Plandan sapma:</b> ortalama ${Math.round(d.mean_m)} m,
      en fazla ${Math.round(d.max_m)} m, izin %${d.within_60m_percent}'i plana 60 m'den yakın.</div>`;
  }
  $("trackResult").hidden = false;
  $("trackResult").innerHTML = html;
}
$("clearTrack").addEventListener("click", () => {
  extra.track = null;
  map.getSource("track")?.setData(EMPTY);
  $("trackResult").hidden = true;
});

// ------------------------------------------------------------------ görev kartı
function profileImage() {
  drawProfile();
  return $("profileCanvas").toDataURL("image/png");
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

function sheetRouteSection() {
  const route = state.multi ? null : primaryRoute();
  if (!route) return "";
  const prof = profileImage();
  const s = route.properties.stats;
  const p = route.properties.params;
  const { profile, waypoint_index: wi } = route.properties;
  const wpRows = wi.map((idx, i) => {
    const [lon, lat] = route.geometry.coordinates[idx];
    const label = i === 0 ? "Başlangıç" : i === wi.length - 1 ? "Bitiş" : `Ara ${i}`;
    const leg = i === 0 ? "-" : fmtKm(profile.distance_m[idx] - profile.distance_m[wi[i - 1]]);
    const legT = i === 0 ? "-" : fmtTime(profile.time_s[idx] - profile.time_s[wi[i - 1]]);
    return `<tr><td>${label}</td><td class="m">${fmtMgrs([lon, lat])}</td><td class="m">${lat.toFixed(5)}, ${lon.toFixed(5)}</td>
      <td>${Math.round(profile.elevation_m[idx])} m</td><td>${leg}</td><td>${legT}</td><td>${fmtTime(profile.time_s[idx])}</td></tr>`;
  }).join("");
  const lc = s.landcover.slice(0, 4).map((c) => `${escapeHtml(c.name)} %${c.percent}`).join(", ");
  return `<h2>Yaya rotası</h2>
    <div class="meta">Model: ${p.model}, hız ${p.speed_factor}, azami eğim ${p.max_slope_deg}°, enkaz ${p.rubble_factor}</div>
    <div class="grid">
      <div>Mesafe<b>${fmtKm(s.distance_m)}</b></div><div>Tahmini süre<b>${fmtTime(s.duration_s)}</b></div>
      <div>Tırmanış / iniş<b>${Math.round(s.ascent_m)} / ${Math.round(s.descent_m)} m</b></div><div>En dik nokta<b>${s.max_slope_deg}°</b></div>
    </div>
    <h2>Yükseklik profili</h2><img class="prof" src="${prof}">
    <h2>Noktalar</h2>
    <table><tr><th>Nokta</th><th>MGRS</th><th>Enlem, boylam</th><th>Yükseklik</th><th>Bacak</th><th>Bacak süresi</th><th>Toplam süre</th></tr>${wpRows}</table>
    <div style="margin-top:6px">Zemin: ${lc}</div>`;
}

function sheetMultiSection() {
  if (!state.multi) return "";
  const s = state.multi.summary;
  const v = (typeof vehicles !== "undefined" && vehicles[$("vehicle").value]?.name) || "Araç";
  const modeName = state.travel.mode === "arac" ? "Sadece araç" : "Araç + yürüyüş";
  const pts = state.waypoints.map((p, i) => `<tr><td>${i === 0 ? "Başlangıç" : i === state.waypoints.length - 1 ? "Bitiş" : `Ara ${i}`}</td>
    <td class="m">${fmtMgrs(p)}</td><td class="m">${p[1].toFixed(5)}, ${p[0].toFixed(5)}</td></tr>`).join("");
  const car = state.multi.segments.find((f) => f.properties.kind === "arac");
  const types = car ? car.properties.by_type.map((t) => `${escapeHtml(t.name)} ${fmtKm(t.distance_m)}`).join(", ") : "";
  return `<h2>Rota: ${modeName} (${escapeHtml(v)})</h2>
    <div class="grid">
      <div>Araçla<b>${fmtKm(s.car_m)} · ${fmtTime(s.car_s)}</b></div>
      <div>Yürüyerek<b>${fmtKm(s.walk_m)} · ${fmtTime(s.walk_s)}</b></div>
      <div>Toplam süre<b>${fmtTime(s.total_s)}</b></div>
      <div>Park yeri<b class="m">${s.park ? fmtMgrs(s.park) : "-"}</b></div>
    </div>
    <table style="margin-top:6px"><tr><th>Nokta</th><th>MGRS</th><th>Enlem, boylam</th></tr>${pts}</table>
    ${types ? `<div style="margin-top:6px">Yol türleri: ${types}</div>` : ""}`;
}

function sheetWaterSection() {
  if (typeof water === "undefined" || !water.result) return "";
  const r = water.result.results.find((x) => x.hours === water.hour);
  if (!r) return "";
  const sea = water.kind === "sea";
  const label = { 1: "1 saat", 6: "6 saat", 24: "1 gün", 72: "3 gün" }[r.hours] ?? `${r.hours} saat`;
  const pct = (x) => `%${Math.round(x * 100)}`;
  const params = sea
    ? `Akıntı ${escapeHtml($("curSpeed").value.split(",")[0])} m/s, rüzgâr ${escapeHtml($("windSpeed").value.split(",")[0])} m/s (ilk saat)`
    : `Debi ${escapeHtml($("discharge").value)} m³/s`;
  const rows = r.points.map((p, i) => `<tr><td>${i + 1}</td><td class="m">${p.mgrs}</td><td>${pct(p.probability)}</td>
    <td>${sea ? (p.beached > 0.01 ? `kıyıya vurmuş ${pct(p.beached)}` : "") : `${p.km} km · ${escapeHtml(p.features.join(", "))}`}</td></tr>`).join("");
  return `<h2>${sea ? "Denizde" : "Akarsuda"} sürüklenme: ${label} sonra</h2>
    <div class="meta">Düşme: <span class="m">${fmtMgrs(water.point)}</span> · ${escapeHtml($("fallTime").value.replace("T", " "))} ·
      ${$("floating").value === "1" ? "yüzüyor / can yelekli" : "batmış olabilir"} · su ${escapeHtml($("waterTemp").value)} °C · ${params}</div>
    <div class="grid">
      <div>En olası uzaklık<b>${r.median_km} km</b></div><div>%10–%90 aralık<b>${r.range_km[0]}–${r.range_km[1]} km</b></div>
      <div>${sea ? "Kıyıya vurmuş" : "Takılmış"}<b>${pct(sea ? r.beached : r.stuck)}</b></div><div>Bölgeden çıkmış<b>${pct(r.exited)}</b></div>
    </div>
    <table style="margin-top:6px"><tr><th>#</th><th>MGRS</th><th>Olasılık</th><th>Not</th></tr>${rows}</table>
    <div class="warn">${water.result.limits.map(escapeHtml).join(" ")}</div>`;
}

function openSheet() {
  const body = sheetRouteSection() + sheetMultiSection() + sheetWaterSection();
  if (!body && !extra.lz.result && !extra.prob) return toast("Görev kartı için önce bir rota ya da sürüklenme hesaplayın.", true);
  const mapImg = map.getCanvas().toDataURL("image/png");
  let extraHtml = "";
  if (extra.lz.result?.candidates?.length) {
    extraHtml += `<h2>İniş alanı adayları</h2><table><tr><th>#</th><th>MGRS</th><th>Alan</th><th>Eğim</th><th>Zemin</th></tr>` +
      extra.lz.result.candidates.slice(0, 5).map((c) => `<tr><td>${c.rank}</td><td class="m">${c.mgrs}</td>
        <td>${Math.round(c.area_m2 / 100) / 100} ha</td><td>${c.mean_slope_deg}°</td><td>${escapeHtml(c.landcover_name)}</td></tr>`).join("") + "</table>";
  }
  if (extra.prob?.sectors?.length) {
    extraHtml += `<h2>Arama sektörleri (karada)</h2><table><tr><th>Öncelik</th><th>Merkez (MGRS)</th><th>POA</th><th>Alan</th></tr>` +
      extra.prob.sectors.map((x) => `<tr><td>${x.priority}</td><td class="m">${x.mgrs}</td><td>%${x.poa_percent}</td><td>${x.area_km2} km²</td></tr>`).join("") + "</table>";
  }
  const now = new Date().toLocaleString("tr-TR");
  const html = `<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>Görev kartı</title><style>
    body{font:12px/1.4 system-ui,sans-serif;margin:16mm;color:#111} h1{font-size:18px;margin:0}
    h2{font-size:13px;margin:14px 0 4px;border-bottom:1px solid #999} .meta{color:#555;margin-bottom:8px}
    img.map{width:100%;border:1px solid #999} img.prof{width:100%;height:120px;object-fit:fill;border:1px solid #ccc}
    table{border-collapse:collapse;width:100%} td,th{border:1px solid #bbb;padding:3px 5px;text-align:left}
    .m{font-family:ui-monospace,monospace} .grid{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}
    .grid div{border:1px solid #bbb;padding:4px 6px} .grid b{display:block;font-size:14px}
    .warn{font-size:11px;color:#555;margin-top:10px} @media print{button{display:none}}
  </style></head><body>
    <button onclick="print()">Yazdır / PDF</button>
    <h1>Görev kartı</h1>
    <div class="meta">${escapeHtml(state.region.name)} · ${now}</div>
    <h2>Harita</h2><img class="map" src="${mapImg}">
    ${body}
    ${extraHtml}
    <div class="warn">Süreler ve olasılıklar model tahminidir; dinlenme molası, trafik ve yol kapanması dahil değildir.
      30 m çözünürlüklü veri küçük engelleri göstermez. Veri: Copernicus DEM GLO-30, ESA WorldCover 2021,
      © OpenStreetMap katkıcıları${typeof water !== "undefined" && water.result ? ", GloFAS / Open-Meteo" : ""}.</div>
  </body></html>`;
  const w = window.open("", "_blank");
  if (!w) return toast("Açılır pencere engellendi. Tarayıcıda bu site için izin verin.", true);
  w.document.write(html);
  w.document.close();
}
$("sheetBtn").addEventListener("click", openSheet);

loadProfiles();
