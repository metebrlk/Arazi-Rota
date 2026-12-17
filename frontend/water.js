// Suda kaybolan kişi: akıntıyla sürüklenme olasılığı, takılma noktaları, debi ve yağış verisi.
"use strict";

const water = { point: null, marker: null, result: null, hour: null, markers: [], cond: null, kind: "river" };
const DRIFT_COLORS = ["#fff7bc", "#fec44f", "#fe9929", "#d95f0e", "#993404"];

function addWaterOverlays() {
  map.addSource("river", { type: "geojson", data: water.result?.river ?? EMPTY });
  map.addLayer({ id: "river", type: "line", source: "river",
    paint: { "line-color": "#08519c", "line-width": 2, "line-opacity": 0.8 } });
  map.addSource("drift", { type: "geojson", data: driftCells() });
  map.addLayer({ id: "drift", type: "circle", source: "drift",
    paint: {
      "circle-radius": ["interpolate", ["linear"], ["zoom"], 10, 2.5, 14, 6, 16, 10],
      "circle-color": ["interpolate", ["linear"], ["get", "r"], 0, DRIFT_COLORS[0], 0.25, DRIFT_COLORS[1],
        0.5, DRIFT_COLORS[2], 0.75, DRIFT_COLORS[3], 1, DRIFT_COLORS[4]],
      "circle-opacity": 0.9, "circle-stroke-color": "#5a2d0c", "circle-stroke-width": 0.3,
    } });
  map.addSource("snags", { type: "geojson", data: snagPoints() });
  map.addLayer({ id: "snags", type: "circle", source: "snags",
    paint: { "circle-radius": 4, "circle-color": "#fff", "circle-stroke-color": "#08519c", "circle-stroke-width": 2 } });
}

function currentResult() {
  return water.result?.results.find((r) => r.hours === water.hour) ?? null;
}
function driftCells() {
  const r = currentResult();
  if (!r) return EMPTY;
  const cells = r.cells ?? r.bins;
  const max = Math.max(...cells.map((c) => c[2]), 1e-9);
  return { type: "FeatureCollection", features: cells.map(([lon, lat, p]) => ({
    type: "Feature", geometry: { type: "Point", coordinates: [lon, lat] },
    properties: { p, r: Math.sqrt(p / max) } })) };
}
function snagPoints() {
  if (!water.result?.snags) return EMPTY;
  return { type: "FeatureCollection", features: water.result.snags.map((s) => ({
    type: "Feature", geometry: { type: "Point", coordinates: [s.lon, s.lat] }, properties: s })) };
}

// ------------------------------------------------------------------ nokta
function defaultFallTime() {
  const d = new Date(Date.now() - new Date().getTimezoneOffset() * 60000);
  return d.toISOString().slice(0, 16);
}
$("fallTime").value = defaultFallTime();

async function setWaterPoint(p) {
  water.marker?.remove();
  water.marker = makeMarker("#08519c").setLngLat(p).addTo(map);
  water.marker.on("dragend", () => {
    const ll = water.marker.getLngLat();
    setWaterPoint([ll.lng, ll.lat]);
  });
  water.point = p;
  $("driftBtn").disabled = false;
  $("condBtn").disabled = false;
  if (water.kind === "sea") {
    $("waterPoint").textContent = `${fmtDD(p)} · ${fmtMgrs(p)}`;
    return;
  }
  await busy(async () => {
    const info = await api(`water/info?lon=${p[0]}&lat=${p[1]}`);
    water.point = [info.lon, info.lat];
    water.marker.setLngLat(water.point);
    $("waterPoint").innerHTML = `${fmtDD(water.point)} · ${fmtMgrs(water.point)}<br>
      <span class="muted">Akarsuya ${Math.round(info.snapped_m)} m taşındı · havza ${info.area_km2} km² (bölge içi) ·
      eğim ‰${(info.slope * 1000).toFixed(1)} · bölge sınırına ${info.length_km} km</span>`;
  });
}

// ------------------------------------------------------------------ debi ve yağış
$("condBtn").addEventListener("click", () => busy(async () => {
  const p = water.point;
  if (!p) return;
  if (water.kind === "sea") return fetchSea(p);
  const t = $("fallTime").value;
  const c = await api(`water/conditions?lon=${p[0]}&lat=${p[1]}${t ? `&time=${encodeURIComponent(t)}` : ""}`);
  water.cond = c;
  const lines = [];
  if (c.discharge_series?.length) {
    const fall = t.slice(0, 10);
    const future = c.discharge_series.filter((d) => d.date >= fall && d.q != null).map((d) => d.q).slice(0, 4);
    lines.push(`<b>GloFAS debisi</b> (5 km ızgara): ${c.discharge_series.map((d) =>
      `${d.date.slice(5)}: ${d.q ?? "-"}`).join(" · ")} m³/s`);
    if (future.length) {
      // Büyük akarsuda GloFAS serisini kullan, küçük derede yağıştan tahmini
      const big = c.area_km2 >= 100;
      if (big || c.rational_q == null) {
        $("discharge").value = future.join(", ");
        $("qHint").textContent = "GloFAS günlük serisi";
      }
    }
  }
  if (c.weather) {
    const w = c.weather;
    lines.push(`<b>Yağış</b>: düşmeden önceki 24 sa ${w.precip_24h_before_mm} mm, 72 sa ${w.precip_72h_before_mm} mm ·
      sonraki 72 sa ${w.precip_72h_after_mm} mm · en yoğun 6 sa ${w.max_6h_intensity_mm_h} mm/sa`);
    if (w.water_temp_estimate_c != null) {
      lines.push(`<b>Hava</b>: son 7 gün ort. ${w.air_temp_7d_c} °C → su sıcaklığı tahmini ${w.water_temp_estimate_c} °C (kaba)`);
      $("waterTemp").value = w.water_temp_estimate_c;
    }
    if (c.rational_q != null) {
      lines.push(`<b>Küçük dere tahmini</b> (rasyonel yöntem, havza ${c.area_km2} km²): ${c.rational_q} m³/s`);
      if (c.area_km2 < 100) {
        $("discharge").value = c.rational_q;
        $("qHint").textContent = "yağıştan tahmin (küçük havza)";
      }
    }
  }
  if (c.errors?.length) lines.push(`<span style="color:var(--accent)">${c.errors.map(escapeHtml).join("<br>")}</span>
    <br><span class="muted">İnternet yoksa debiyi elle girin: dere 0.5–5, Asi normalde 10–40, taşkında 100+ m³/s.</span>`);
  $("condResult").hidden = false;
  $("condResult").innerHTML = lines.join("<br>");
}));

// ------------------------------------------------------------------ sürüklenme
function parseDischarge() {
  const q = $("discharge").value.split(/[,;\s]+/).map(Number).filter((x) => Number.isFinite(x) && x > 0);
  if (!q.length) throw new Error("Debi girin (m³/s), ör. 20 ya da 20, 35, 60");
  return q.slice(0, 10);
}

const nums = (id) => $(id).value.split(/[,;\s]+/).map(Number).filter(Number.isFinite);
$("driftBtn").addEventListener("click", () => busy(async () => {
  if (!water.point) return;
  const common = { point: water.point, floating: $("floating").value === "1",
    water_temp_c: Number($("waterTemp").value), hours: [1, 6, 24, 72] };
  const res = water.kind === "sea"
    ? await api("coast/drift", { ...common, current_ms: nums("curSpeed"), current_dir: nums("curDir"),
        wind_ms: nums("windSpeed"), wind_dir: nums("windDir") })
    : await api("water/drift", { ...common, discharge: parseDischarge() });
  water.result = res;
  map.getSource("river")?.setData(res.river ?? EMPTY);
  map.getSource("snags")?.setData(snagPoints());
  const labels = { 1: "1 sa", 6: "6 sa", 24: "1 gün", 72: "3 gün" };
  $("driftTimes").hidden = false;
  $("driftTimes").innerHTML = res.results.map((r) =>
    `<button data-v="${r.hours}">${labels[r.hours] ?? `${r.hours} sa`}</button>`).join("");
  $("driftTimes").querySelectorAll("button").forEach((b) =>
    b.addEventListener("click", () => showDriftHour(Number(b.dataset.v))));
  showDriftHour(res.results[res.results.length - 1].hours);
}));

function showDriftHour(h) {
  water.hour = h;
  setSegment("driftTimes", String(h));
  map.getSource("drift")?.setData(driftCells());
  const r = currentResult();
  clearMarkers(water.markers);
  r.points.forEach((p, i) => water.markers.push(pin(i + 1, "#993404", [p.lon, p.lat], () => flyTo(p.lon, p.lat))));
  const pct = (x) => `%${Math.round(x * 100)}`;
  if (water.kind === "sea") return renderSea(r, pct);
  const rows = r.points.map((p, i) => `<li data-lon="${p.lon}" data-lat="${p.lat}">
      <span class="num" style="background:#993404">${i + 1}</span>
      <span><b>${pct(p.probability)}</b> olasılık · akış yönünde ${p.km} km
      ${p.features.length ? ` · ${p.features.join(", ")}` : ""}<br>
      <span class="mono">${p.mgrs}</span>${p.stuck_probability > 0.01 ? ` · takılmış olma ${pct(p.stuck_probability)}` : ""}</span></li>`).join("");
  const i = water.result.info;
  $("driftResult").hidden = false;
  $("driftResult").innerHTML = `<dl>
      <dt>En olası mesafe</dt><dd>${r.median_km} km (aralık ${r.range_km[0]}–${r.range_km[1]} km)</dd>
      <dt>Takılmış</dt><dd>${pct(r.stuck)}</dd>
      ${$("floating").value === "0" ? `<dt>Dipte ilerliyor</dt><dd>${pct(r.submerged)}</dd>` : ""}
      <dt>Bölgeden çıkmış</dt><dd>${pct(r.exited)}</dd>
    </dl>
    <div class="small muted">Aralık: parçacıkların %10–%90'ı. Beyaz halkalar takılma noktaları
      (${water.result.snags.length}: köprü, keskin kıvrım). Akarsu eğimi medyan ‰${(i.slope_median * 1000).toFixed(1)}.</div>
    <h3>Öncelikli arama noktaları</h3>
    <ul class="list">${rows || "<li>Nokta yok</li>"}</ul>
    <div class="small muted">${water.result.limits.join(" ")}</div>`;
  $("driftResult").querySelectorAll("li[data-lon]").forEach((li) =>
    li.addEventListener("click", () => flyTo(Number(li.dataset.lon), Number(li.dataset.lat))));
}

$("clearWater").addEventListener("click", clearWater);
function clearWater() {
  water.marker?.remove();
  clearMarkers(water.markers);
  Object.assign(water, { point: null, marker: null, result: null, hour: null, cond: null, kind: water.kind });
  ["river", "drift", "snags"].forEach((id) => map.getSource(id)?.setData(EMPTY));
  ["driftResult", "condResult", "driftTimes"].forEach((id) => ($(id).hidden = true));
  $("waterPoint").textContent = "Nokta seçilmedi";
  $("driftBtn").disabled = true;
  $("condBtn").disabled = true;
}

// ------------------------------------------------------------------ deniz / kıyı
segment("waterKind", (v) => {
  clearWater();
  water.kind = v;
  $("seaBox").hidden = v !== "sea";
  $("dischargeBox").hidden = v === "sea";
  if (v === "sea") $("floating").value = "1";
  $("waterHint").textContent = v === "sea"
    ? "Kişinin denize düştüğü ya da en son görüldüğü yere tıklayın. Kara üzerindeyse en yakın deniz hücresine taşınır."
    : "Kişinin suya düştüğü ya da en son suda görüldüğü yere tıklayın. Nokta en yakın akarsuya taşınır.";
});

async function fetchSea(p) {
  const t = $("fallTime").value;
  const c = await api(`coast/conditions?lon=${p[0]}&lat=${p[1]}${t ? `&time=${encodeURIComponent(t)}` : ""}`);
  const lines = [];
  if (c.current_ms?.length) {
    const r2 = (a) => a.map((x) => Math.round(x * 100) / 100);
    $("curSpeed").value = r2(c.current_ms).join(", ");
    $("curDir").value = c.current_dir.map(Math.round).join(", ");
    $("windSpeed").value = r2(c.wind_ms).join(", ");
    $("windDir").value = c.wind_dir.map(Math.round).join(", ");
    const avg = (a) => (a.reduce((s, x) => s + x, 0) / a.length).toFixed(2);
    lines.push(`<b>${c.current_ms.length} saatlik seri</b> yüklendi. Ortalama akıntı ${avg(c.current_ms)} m/s,
      ortalama rüzgâr ${avg(c.wind_ms)} m/s.`);
    lines.push(`<span class="muted">${c.sources.join(" · ")}</span>`);
  }
  if (c.errors?.length) lines.push(`<span style="color:var(--accent)">${c.errors.map(escapeHtml).join("<br>")}</span>`);
  $("condResult").hidden = false;
  $("condResult").innerHTML = lines.join("<br>");
}

function renderSea(r, pct) {
  const rows = r.points.map((p, i) => `<li data-lon="${p.lon}" data-lat="${p.lat}">
      <span class="num" style="background:#993404">${i + 1}</span>
      <span><b>${pct(p.probability)}</b> olasılık${p.beached > 0.01 ? ` · kıyıya vurmuş ${pct(p.beached)}` : ""}<br>
      <span class="mono">${p.mgrs}</span></span></li>`).join("");
  $("driftResult").hidden = false;
  $("driftResult").innerHTML = `<dl>
      <dt>Başlangıca uzaklık</dt><dd>${r.median_km} km (aralık ${r.range_km[0]}–${r.range_km[1]} km)</dd>
      <dt>Kıyıya vurmuş</dt><dd>${pct(r.beached)}</dd>
      ${r.sunk > 0 ? `<dt>Henüz batık (yerinde)</dt><dd>${pct(r.sunk)}</dd>` : ""}
      <dt>Bölgeden çıkmış</dt><dd>${pct(r.exited)}</dd>
    </dl>
    <div class="small muted">Noktalar ${r.bin_m} m'lik kareler. Aralık: parçacıkların %10–%90'ı.</div>
    <h3>Öncelikli arama alanları</h3>
    <ul class="list">${rows || "<li>Nokta yok</li>"}</ul>
    <div class="small muted">${water.result.limits.join(" ")}</div>`;
  $("driftResult").querySelectorAll("li[data-lon]").forEach((li) =>
    li.addEventListener("click", () => flyTo(Number(li.dataset.lon), Number(li.dataset.lat))));
}

$("sheetBtn2").addEventListener("click", openSheet);
