// Ulaşım modları (yürüyerek / araçla / araç + yürüyüş) ve sekme içi alt bölümler.
"use strict";

const MODE_HINTS = {
  yaya: "Haritaya tıkla: önce başlangıç, sonra varış. Sürükle: taşı · Sağ tık: sil",
  arac: "Başlangıç ve varış en yakın, bu araçla gidilebilen yola taşınır. Eğim sınırı toprak yol ve patikada uygulanır.",
  karisik: "Araç gidebildiği yere kadar gider, sonra yürünür. Aracın bırakılacağı yeri hesap kendisi seçer.",
};

// ------------------------------------------------------------------ bölümlü seçiciler
function segment(id, onChange) {
  const root = $(id);
  root.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
    setSegment(id, b.dataset.v);
    onChange(b.dataset.v);
  }));
}
function setSegment(id, value) {
  $(id).querySelectorAll("button").forEach((b) => b.classList.toggle("active", b.dataset.v === value));
}

segment("travelMode", (v) => setTravelMode(v));
segment("searchMode", (v) => {
  state.sub.reach = v;
  $("landBox").hidden = v !== "land";
  $("waterBox").hidden = v !== "water";
  if (v === "water" && !state.layers.waterways?.on) toggleLayer("waterways", true);
});
segment("analysisMode", (v) => {
  state.sub.view = v;
  $("viewBox").hidden = v !== "view";
  $("lzBox").hidden = v !== "lz";
});

// ------------------------------------------------------------------ araç tipi
const vehicles = {};
async function loadVehicles() {
  try {
    Object.assign(vehicles, await api("vehicles"));
  } catch { return; }
  const sel = $("vehicle");
  sel.innerHTML = Object.entries(vehicles).map(([k, v]) => `<option value="${k}">${v.name}</option>`).join("");
  if (sel.dataset.pending && vehicles[sel.dataset.pending]) sel.value = sel.dataset.pending;
  updateVehicleUi();
}
function updateVehicleUi() {
  const v = vehicles[$("vehicle").value];
  $("offroadLbl").hidden = !v?.offroad;
  if (!v?.offroad) $("offroad").checked = false;
}
$("vehicle").addEventListener("change", updateVehicleUi);

function setTravelMode(mode, rerun = true) {
  state.travel.mode = mode;
  setSegment("travelMode", mode);
  $("vehicleBox").hidden = mode === "yaya";
  $("parkLbl").hidden = mode !== "karisik";
  $("routeHint").textContent = MODE_HINTS[mode];
  $("compare").disabled = mode !== "yaya";
  if (mode !== "karisik") clearPark();
  if (rerun) updateRoute();
}

// ------------------------------------------------------------------ park yeri
$("parkKnown").addEventListener("change", (e) => {
  state.travel.pickPark = e.target.checked && !state.travel.park;
  $("parkHint").hidden = !state.travel.pickPark;
  if (!e.target.checked) clearPark(true);
});
function setParkPoint(p) {
  state.travel.park = p;
  state.travel.pickPark = false;
  $("parkHint").hidden = true;
  state.travel.parkMarker?.remove();
  const el = document.createElement("div");
  el.className = "pin";
  el.style.background = SEGMENT_COLORS.arac;
  el.textContent = "P";
  state.travel.parkMarker = new maplibregl.Marker({ element: el, draggable: true }).setLngLat(p).addTo(map);
  state.travel.parkMarker.on("dragend", () => {
    const ll = state.travel.parkMarker.getLngLat();
    state.travel.park = [ll.lng, ll.lat];
    updateRoute();
  });
  updateRoute();
}
function clearPark(rerun = false) {
  state.travel.parkMarker?.remove();
  state.travel.park = null;
  state.travel.parkMarker = null;
  state.travel.pickPark = false;
  $("parkKnown").checked = false;
  $("parkHint").hidden = true;
  if (rerun) updateRoute();
}

function travelBody(mode) {
  return {
    mode,
    vehicle: $("vehicle").value || "binek",
    offroad: $("offroad").checked,
    park_point: mode === "karisik" ? state.travel.park : null,
  };
}

// ------------------------------------------------------------------ araç / karışık rota
async function runMulti(id) {
  ["gpxBtn", "sheetBtn"].forEach((b) => ($(b).disabled = true));
  await busy(async () => {
    const res = await api("route/multi", {
      points: state.waypoints, params: params(), travel: travelBody(state.travel.mode),
    });
    if (id !== state.requestId) return;
    state.routes = {};
    state.multi = res;
    refreshRoutes();
    writeHash();
  });
}

function renderMultiResult() {
  const { summary: s, segments, snaps } = state.multi;
  const v = vehicles[$("vehicle").value]?.name ?? "";
  const rows = [];
  if (s.car_m) rows.push(`<dt><span class="legend-line" style="background:${SEGMENT_COLORS.arac}"></span>Araçla</dt>
    <dd>${fmtKm(s.car_m)} · ${fmtTime(s.car_s)}</dd>`);
  if (s.walk_m) rows.push(`<dt><span class="legend-line" style="background:${SEGMENT_COLORS.yaya}"></span>Yürüyerek</dt>
    <dd>${fmtKm(s.walk_m)} · ${fmtTime(s.walk_s)}</dd>`);
  rows.push(`<dt>Toplam süre</dt><dd>${fmtTime(s.total_s)}</dd>`);
  const car = segments.find((f) => f.properties.kind === "arac");
  const types = car ? car.properties.by_type.slice(0, 4).map((t) => `${t.name} ${fmtKm(t.distance_m)}`).join(" · ") : "";
  const moved = snaps.filter((x) => x.moved_m > 0)
    .map((x) => `${x.index === 0 ? "Başlangıç" : "Varış"} en yakın yola ${fmtKm(x.moved_m)} taşındı`).join(". ");
  let note = "";
  if (state.travel.mode === "karisik" && s.park) {
    note = `Araç <span class="mono">${fmtMgrs(s.park)}</span> noktasında bırakılır${state.travel.park ? " (bilinen yer)" : ""}.`;
  } else if (state.travel.mode === "karisik") {
    note = "Varışa araçla gitmek mümkün değil ya da yürümek daha kısa: tüm yol yürüyerek.";
  }
  $("routeResult").innerHTML = `<dl>${rows.join("")}</dl>
    ${types ? `<div class="small muted">${v}: ${types}</div>` : ""}
    ${note ? `<div class="small">${note}</div>` : ""}
    ${moved ? `<div class="small muted">${moved}.</div>` : ""}
    <div class="small muted">Araç hızları yol türüne göre sabit kabul edilir (trafik, yol kapanması yok). Enkaz ayarı yapılaşmış alandaki yollara uygulanır.</div>`;
}

// ------------------------------------------------------------------ kayıp kişi: hareket modu
function reachTravel() {
  return travelBody($("reachMode").value);
}
function reachModeLabel() {
  const m = $("reachMode").value;
  if (m === "yaya") return `yürüyerek, model ${params().model}`;
  const v = vehicles[$("vehicle").value]?.name ?? "araç";
  return m === "arac" ? `${v} ile` : `${v} + yürüyüş`;
}
$("reachMode").addEventListener("change", () => {
  const vehicle = $("reachMode").value !== "yaya";
  $("dirBox").querySelector("input[value=to]").disabled = vehicle;
  if (vehicle) $("dirBox").querySelector("input[value=from]").checked = true;
  runReach();
});

loadVehicles();
