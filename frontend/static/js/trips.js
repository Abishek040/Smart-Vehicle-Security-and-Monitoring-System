/* Trip history filtering and completion controller. */

document.addEventListener("DOMContentLoaded", () => {
  async function loadTrips() {
    const params = new URLSearchParams();
    const vid = document.getElementById("trip-vehicle-filter").value.trim();
    const did = document.getElementById("trip-driver-filter").value.trim();
    const st = document.getElementById("trip-status-filter").value;
    const df = document.getElementById("trip-date-from").value;
    const dt = document.getElementById("trip-date-to").value;
    if (vid) params.set("vehicle_id", vid);
    if (did) params.set("driver_id", did);
    if (st) params.set("status", st);
    if (df) params.set("date_from", df);
    if (dt) params.set("date_to", dt);

    const res = await SVS.api(`/api/trips?${params.toString()}`);
    document.getElementById("trip-count-badge").textContent = `${res.count} trip${res.count === 1 ? "" : "s"}`;
    const body = document.getElementById("trips-table-body");
    if (!res.trips.length) {
      body.innerHTML = `<tr><td colspan="9" class="empty-state">No trips match your filters.</td></tr>`;
      return;
    }

    body.innerHTML = res.trips.map((t) => {
      const startLoc = t.start_lat != null ? `${t.start_lat.toFixed(4)}, ${t.start_lon.toFixed(4)}` : "—";
      const lastLoc = t.last_lat != null ? `${t.last_lat.toFixed(4)}, ${t.last_lon.toFixed(4)}` : "—";
      const action = t.trip_status === "ACTIVE"
        ? `<button type="button" class="btn btn-sm btn-outline" data-end="${SVS.escapeHtml(t.session_id)}">Complete</button>`
        : "—";
      return `
        <tr>
          <td class="mono">${SVS.escapeHtml(t.session_id)}</td>
          <td><strong>${SVS.escapeHtml(t.vehicle_name)}</strong><div class="mono" style="font-size:11px;color:var(--text-muted);">${SVS.escapeHtml(t.vehicle_id)}</div></td>
          <td>${SVS.escapeHtml(t.driver_name)}<div class="mono" style="font-size:11px;color:var(--text-muted);">${SVS.escapeHtml(t.driver_id || "—")}</div></td>
          <td style="font-size:12px;">${SVS.formatDateTime(t.start_time)}</td>
          <td style="font-size:12px;">${SVS.formatDateTime(t.end_time)}</td>
          <td class="mono" style="font-size:11px;">S: ${startLoc}<br>L: ${lastLoc}</td>
          <td>${t.event_count}</td>
          <td>${SVS.statusBadge(t.trip_status)}</td>
          <td>${action}</td>
        </tr>`;
    }).join("");

    body.querySelectorAll("[data-end]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sid = btn.dataset.end;
        SVS.confirmAction("Complete Active Trip", `End trip ${sid} and return the simulated lock state to LOCKED?`, async () => {
          await SVS.api(`/api/trips/${encodeURIComponent(sid)}/complete`, { method: "POST" });
          SVS.toast(`Trip ${sid} completed.`, "success");
          loadTrips();
        }, "Complete Trip", "btn-primary");
      });
    });
  }

  document.getElementById("btn-filter-trips").addEventListener("click", () => loadTrips().catch((e) => SVS.toast(e.message, "danger")));
  loadTrips().catch((e) => SVS.toast(e.message, "danger"));
});
