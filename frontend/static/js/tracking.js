/* Multi-vehicle Live GPS Tracking map using Leaflet.js & OpenStreetMap. */

document.addEventListener("DOMContentLoaded", () => {
  if (!window.L) {
    document.getElementById("live-map").textContent = "Map library could not load. Check the internet connection and reload.";
    return;
  }
  const map = L.map("live-map").setView([13.0067, 80.2206], 12);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);

  const markers = {};
  let selectedId = null;
  let lastData = [];
  let hasFittedOnce = false;

  function markerColor(v) {
    if (!v.is_online) return "#64748b";
    return v.lock_status === "UNLOCKED" ? "#16a34a" : "#2563eb";
  }

  function makeIcon(v) {
    const color = markerColor(v);
    return L.divIcon({
      className: "svs-map-pin",
      html: `<div style="background:${color};color:#fff;padding:4px 8px;border-radius:999px;font-size:11px;font-weight:700;border:2px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,0.35);white-space:nowrap;">${SVS.escapeHtml(v.vehicle_id)}</div>`,
      iconSize: [74, 24],
      iconAnchor: [37, 12],
    });
  }

  function isValidCoord(loc) {
    if (!loc) return false;
    const lat = Number(loc.latitude);
    const lon = Number(loc.longitude);
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) return false;
    if (Math.abs(lat) < 1e-6 && Math.abs(lon) < 1e-6) return false;
    return lat >= -90 && lat <= 90 && lon >= -180 && lon <= 180;
  }

  function renderDetail(v) {
    const panel = document.getElementById("tracking-detail-panel");
    const loc = v.latest_location;
    const gpsBlock = isValidCoord(loc)
      ? `<div class="kv-item"><div class="kv-label">Latitude / Longitude</div><div class="kv-val mono">${loc.latitude}, ${loc.longitude}</div></div>
         <div class="kv-item"><div class="kv-label">Speed / Satellites</div><div class="kv-val">${loc.speed ?? "—"} km/h &middot; ${loc.satellites ?? "—"} sats</div></div>
         <div class="kv-item"><div class="kv-label">Last GPS Update</div><div class="kv-val">${loc.age_seconds}s ago ${loc.is_stale ? '<span class="badge badge-warning">STALE</span>' : ""}</div></div>`
      : `<div class="alert-box warning" style="margin:8px 0 0;">GPS signal unavailable — no valid location stored.</div>`;

    panel.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
        <div><strong>${SVS.escapeHtml(v.vehicle_name)}</strong><div class="mono" style="font-size:11px;color:var(--text-muted);">${SVS.escapeHtml(v.vehicle_id)}</div></div>
        ${SVS.statusBadge(v.connection_status)}
      </div>
      <div class="kv-grid" style="grid-template-columns:1fr;gap:10px;">
        <div class="kv-item"><div class="kv-label">Driver</div><div class="kv-val">${SVS.escapeHtml(v.driver_name)}</div></div>
        <div class="kv-item"><div class="kv-label">Lock / Trip</div><div class="kv-val">${SVS.statusBadge(v.lock_status)} ${SVS.statusBadge(v.trip_status)}</div></div>
        <div class="kv-item"><div class="kv-label">Last Heartbeat</div><div class="kv-val">${SVS.timeAgo(v.last_seen)}</div></div>
        ${gpsBlock}
      </div>
      <div style="margin-top:12px;">
        <a href="/vehicles/${encodeURIComponent(v.vehicle_id)}" class="btn btn-sm btn-outline" style="width:100%;">Open Vehicle History</a>
      </div>`;
  }

  function renderList(vehicles) {
    const list = document.getElementById("tracking-vehicle-list");
    if (!vehicles.length) {
      list.innerHTML = `<div class="empty-state">No vehicles registered.</div>`;
      return;
    }
    list.innerHTML = vehicles.map((v) => `
      <div class="vehicle-list-item ${selectedId === v.vehicle_id ? "selected" : ""}" data-vid="${SVS.escapeHtml(v.vehicle_id)}">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <strong>${SVS.escapeHtml(v.vehicle_name)}</strong>
          ${SVS.statusBadge(v.connection_status)}
        </div>
        <div class="mono" style="font-size:11px;color:var(--text-muted);margin-top:2px;">
          ${SVS.escapeHtml(v.vehicle_id)} &middot; ${isValidCoord(v.latest_location) ? `${v.latest_location.latitude}, ${v.latest_location.longitude}` : "No GPS fix"}
        </div>
      </div>`).join("");

    list.querySelectorAll("[data-vid]").forEach((el) => {
      el.addEventListener("click", () => {
        selectedId = el.dataset.vid;
        const found = lastData.find((x) => x.vehicle_id === selectedId);
        if (found) {
          renderList(lastData);
          renderDetail(found);
          if (isValidCoord(found.latest_location)) {
            map.setView([found.latest_location.latitude, found.latest_location.longitude], 15, { animate: true });
            if (markers[selectedId]) markers[selectedId].openPopup();
          }
        }
      });
    });
  }

  function fitAll() {
    const latlngs = Object.values(markers).map((m) => m.getLatLng());
    if (latlngs.length === 1) {
      map.setView(latlngs[0], 14);
    } else if (latlngs.length > 1) {
      map.fitBounds(L.latLngBounds(latlngs).pad(0.2));
    }
  }

  async function refresh() {
    const res = await SVS.api("/api/locations/live");
    lastData = res.vehicles;

    lastData.forEach((v) => {
      if (!isValidCoord(v.latest_location)) return;
      const lat = v.latest_location.latitude;
      const lon = v.latest_location.longitude;
      const popupHtml = `
        <div style="font-family:Inter,sans-serif;font-size:12.5px;">
          <strong>${SVS.escapeHtml(v.vehicle_name)}</strong> (${SVS.escapeHtml(v.vehicle_id)})<br>
          Driver: ${SVS.escapeHtml(v.driver_name)}<br>
          Status: <strong>${v.connection_status}</strong> / ${v.lock_status}<br>
          Trip: ${v.trip_status}<br>
          GPS: ${lat}, ${lon} (${v.latest_location.age_seconds}s ago)
        </div>`;

      if (markers[v.vehicle_id]) {
        markers[v.vehicle_id].setLatLng([lat, lon]);
        markers[v.vehicle_id].setIcon(makeIcon(v));
        markers[v.vehicle_id].setPopupContent(popupHtml);
      } else {
        markers[v.vehicle_id] = L.marker([lat, lon], { icon: makeIcon(v) })
          .addTo(map)
          .bindPopup(popupHtml)
          .on("click", () => {
            selectedId = v.vehicle_id;
            renderList(lastData);
            renderDetail(lastData.find((x) => x.vehicle_id === v.vehicle_id) || v);
          });
      }
    });

    if (!hasFittedOnce && Object.keys(markers).length) {
      fitAll();
      hasFittedOnce = true;
    }

    if (!selectedId && lastData.length) {
      selectedId = lastData[0].vehicle_id;
    }
    renderList(lastData);
    const active = lastData.find((x) => x.vehicle_id === selectedId);
    if (active) renderDetail(active);

    document.getElementById("tracking-last-sync").textContent = `Synced ${new Date().toLocaleTimeString()}`;
  }

  document.getElementById("btn-fit-markers").addEventListener("click", fitAll);
  document.getElementById("btn-refresh-map").addEventListener("click", () => refresh().catch((e) => SVS.toast(e.message, "danger")));

  refresh().catch((e) => SVS.toast(e.message, "danger"));
  setInterval(() => refresh().catch(() => {}), 5000);
});
