/* Suspected impact / accident events map & confirmation workflow controller. */

document.addEventListener("DOMContentLoaded", () => {
  if (!window.L) {
    document.getElementById("events-map").textContent = "Map library could not load. Check the internet connection and reload.";
    return;
  }
  const map = L.map("events-map").setView([13.0041, 80.2405], 12);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap",
  }).addTo(map);
  let activeMarker = null;
  let eventsCache = [];

  function focusEvent(evt) {
    const info = document.getElementById("event-selected-info");
    if (evt.gps_valid && evt.latitude != null && evt.longitude != null) {
      if (activeMarker) map.removeLayer(activeMarker);
      activeMarker = L.marker([evt.latitude, evt.longitude])
        .addTo(map)
        .bindPopup(`<strong>${SVS.escapeHtml(evt.event_id)}</strong><br>${SVS.escapeHtml(evt.vehicle_id)} — ${evt.acceleration_magnitude} g`)
        .openPopup();
      map.setView([evt.latitude, evt.longitude], 15);
      info.innerHTML = `<strong>${SVS.escapeHtml(evt.event_id)}</strong>: ${evt.latitude}, ${evt.longitude}<br>${SVS.escapeHtml(evt.notes || "")}`;
    } else {
      info.innerHTML = `<strong>${SVS.escapeHtml(evt.event_id)}</strong>: GPS unavailable at event time.`;
    }
  }

  async function loadEvents() {
    const params = new URLSearchParams();
    const vid = document.getElementById("event-vehicle-filter").value.trim();
    const st = document.getElementById("event-status-filter").value;
    if (vid) params.set("vehicle_id", vid);
    if (st) params.set("status", st);

    const res = await SVS.api(`/api/events?${params.toString()}`);
    eventsCache = res.events;
    const body = document.getElementById("events-table-body");
    if (!eventsCache.length) {
      body.innerHTML = `<tr><td colspan="7" class="empty-state">No suspected impact events recorded.</td></tr>`;
      return;
    }

    body.innerHTML = eventsCache.map((e) => {
      const canAct = e.confirmation_status === "PENDING_CONFIRMATION" || e.event_status === "NOTIFICATION_FAILED";
      const actions = canAct
        ? `<div class="btn-group">
             <button type="button" class="btn btn-sm btn-danger" data-confirm-evt="${SVS.escapeHtml(e.event_id)}">Confirm</button>
             <button type="button" class="btn btn-sm btn-outline" data-cancel-evt="${SVS.escapeHtml(e.event_id)}">Cancel</button>
           </div>`
        : `<button type="button" class="btn btn-sm btn-outline" data-focus-evt="${SVS.escapeHtml(e.event_id)}">Map</button>`;
      return `
        <tr data-row-evt="${SVS.escapeHtml(e.event_id)}" style="cursor:pointer;">
          <td class="mono"><strong>${SVS.escapeHtml(e.event_id)}</strong><div style="font-size:11px;">${SVS.escapeHtml(e.event_type)}</div></td>
          <td><span class="mono">${SVS.escapeHtml(e.vehicle_id)}</span><div style="font-size:11.5px;color:var(--text-muted);">${SVS.escapeHtml(e.driver_name)}</div></td>
          <td style="font-size:12px;">${SVS.formatDateTime(e.event_time)}</td>
          <td class="mono" style="font-size:11.5px;">A: ${e.acceleration_magnitude} g<br>G: ${e.gyroscope_magnitude} °/s</td>
          <td>${e.gps_valid ? `<span class="mono" style="font-size:11px;">${e.latitude}, ${e.longitude}</span>` : `<span class="badge badge-warning">NO FIX</span>`}</td>
          <td>${SVS.statusBadge(e.event_status)}<div style="font-size:10.5px;color:var(--text-muted);margin-top:2px;">SMS: ${SVS.escapeHtml(e.notification_status)}</div></td>
          <td>${actions}</td>
        </tr>`;
    }).join("");

    body.querySelectorAll("[data-row-evt]").forEach((row) => {
      row.addEventListener("click", (ev) => {
        if (ev.target.tagName === "BUTTON") return;
        const found = eventsCache.find((x) => x.event_id === row.dataset.rowEvt);
        if (found) focusEvent(found);
      });
    });
    body.querySelectorAll("[data-focus-evt]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const found = eventsCache.find((x) => x.event_id === btn.dataset.focusEvt);
        if (found) focusEvent(found);
      });
    });
    body.querySelectorAll("[data-confirm-evt]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.confirmEvt;
        SVS.confirmAction("Confirm Suspected Impact", `Confirm event ${id} and trigger the configured SMS alert?`, async () => {
          await SVS.api(`/api/events/${encodeURIComponent(id)}/confirm`, { method: "POST" });
          SVS.toast(`Event ${id} confirmed.`, "warning");
          loadEvents();
        }, "Confirm & Notify");
      });
    });
    body.querySelectorAll("[data-cancel-evt]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = btn.dataset.cancelEvt;
        try {
          await SVS.api(`/api/events/${encodeURIComponent(id)}/cancel`, { method: "POST" });
          SVS.toast(`Event ${id} cancelled.`, "info");
          loadEvents();
        } catch (err) {
          SVS.toast(err.message, "danger");
        }
      });
    });

    if (eventsCache[0]) focusEvent(eventsCache[0]);
  }

  document.getElementById("btn-filter-events").addEventListener("click", () => loadEvents().catch((e) => SVS.toast(e.message, "danger")));
  loadEvents().catch((e) => SVS.toast(e.message, "danger"));
});
