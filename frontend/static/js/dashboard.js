/* Overview dashboard controller (live polling every 10s). */

document.addEventListener("DOMContentLoaded", () => {
  async function loadSummary() {
    const res = await SVS.api("/api/dashboard/summary");
    const s = res.summary;

    document.getElementById("stat-total-vehicles").textContent = s.total_vehicles;
    document.getElementById("stat-online-meta").textContent = `${s.devices_count} paired devices`;
    document.getElementById("stat-online-vehicles").textContent = s.online_vehicles;
    document.getElementById("stat-offline-vehicles").textContent = s.offline_vehicles;
    document.getElementById("stat-lock-ratio").textContent = `${s.locked_vehicles} / ${s.unlocked_vehicles}`;
    document.getElementById("stat-drivers").textContent = s.registered_drivers;
    document.getElementById("stat-active-trips").textContent = s.active_trips;
    document.getElementById("stat-events").textContent = s.total_events;
    document.getElementById("stat-events-meta").textContent = `${s.pending_events} pending confirmation`;
    document.getElementById("stat-notifications").textContent = s.notifications_count;
    document.getElementById("stat-sms-meta").textContent = `Provider: ${res.sms_provider.toUpperCase()}`;

    const vBody = document.getElementById("overview-vehicles-body");
    vBody.innerHTML = res.vehicles.length
      ? res.vehicles.map((v) => `
        <tr>
          <td><a href="/vehicles/${encodeURIComponent(v.vehicle_id)}"><strong>${SVS.escapeHtml(v.vehicle_name)}</strong></a><div class="mono" style="font-size:11px;color:var(--text-muted);">${SVS.escapeHtml(v.vehicle_id)}</div></td>
          <td>${SVS.statusBadge(v.connection_status)}</td>
          <td>${SVS.statusBadge(v.lock_status)}</td>
          <td>${SVS.statusBadge(v.trip_status)}</td>
          <td style="font-size:12px;color:var(--text-secondary);">${SVS.timeAgo(v.last_seen)}</td>
        </tr>`).join("")
      : `<tr><td colspan="5" class="empty-state">No vehicles registered yet.</td></tr>`;

    const actList = document.getElementById("overview-activity-list");
    actList.innerHTML = res.recent_activity.length
      ? res.recent_activity.map((item) => `
        <div class="activity-item">
          <div style="display:flex;gap:10px;align-items:flex-start;">
            <span class="activity-dot ${SVS.escapeHtml(item.status)}"></span>
            <div>
              <div style="font-weight:600;font-size:13px;">${SVS.escapeHtml(item.title)}</div>
              <div style="font-size:12px;color:var(--text-secondary);">${SVS.escapeHtml(item.detail)}</div>
            </div>
          </div>
          <span style="font-size:11px;color:var(--text-muted);white-space:nowrap;">${SVS.timeAgo(item.timestamp)}</span>
        </div>`).join("")
      : `<div class="empty-state">No recent activity yet.</div>`;

    const aBody = document.getElementById("overview-auth-body");
    aBody.innerHTML = res.recent_auth.length
      ? res.recent_auth.slice(0, 6).map((a) => `
        <tr>
          <td style="font-size:12px;">${SVS.timeAgo(a.attempted_at)}</td>
          <td class="mono">${SVS.escapeHtml(a.vehicle_id)}</td>
          <td class="mono">#${a.fingerprint_id ?? "—"}</td>
          <td>${SVS.statusBadge(a.result)}</td>
        </tr>`).join("")
      : `<tr><td colspan="4" class="empty-state">No authentication attempts logged.</td></tr>`;

    const eBody = document.getElementById("overview-events-body");
    eBody.innerHTML = res.recent_events.length
      ? res.recent_events.map((e) => `
        <tr>
          <td class="mono"><a href="/events">${SVS.escapeHtml(e.event_id)}</a></td>
          <td class="mono">${SVS.escapeHtml(e.vehicle_id)}</td>
          <td>${e.acceleration_magnitude} g</td>
          <td>${SVS.statusBadge(e.event_status)}</td>
        </tr>`).join("")
      : `<tr><td colspan="4" class="empty-state">No suspected impact events recorded.</td></tr>`;

    const lBody = document.getElementById("overview-locations-body");
    lBody.innerHTML = res.latest_locations.length
      ? res.latest_locations.map((loc) => `
        <tr>
          <td><a href="/vehicles/${encodeURIComponent(loc.vehicle_id)}"><strong>${SVS.escapeHtml(loc.vehicle_name)}</strong></a> <span class="mono" style="color:var(--text-muted);">${SVS.escapeHtml(loc.vehicle_id)}</span></td>
          <td>${SVS.statusBadge(loc.connection_status)}</td>
          <td class="mono">${loc.latitude}, ${loc.longitude}</td>
          <td>${loc.speed != null ? loc.speed + " km/h" : "—"}</td>
          <td>${loc.satellites ?? "—"}</td>
          <td>${loc.age_seconds}s ago ${loc.is_stale ? '<span class="badge badge-warning">STALE</span>' : ""}</td>
        </tr>`).join("")
      : `<tr><td colspan="6" class="empty-state">No valid GPS locations recorded yet.</td></tr>`;

    document.getElementById("overview-refresh-label").textContent = `Updated ${new Date().toLocaleTimeString()}`;
  }

  document.getElementById("btn-refresh-overview").addEventListener("click", () => {
    loadSummary().catch((err) => SVS.toast(err.message, "danger"));
  });

  loadSummary().catch((err) => SVS.toast(err.message, "danger"));
  setInterval(() => loadSummary().catch(() => {}), 10000);
});
