/* SMS notification history and test alert controller. */

document.addEventListener("DOMContentLoaded", () => {
  async function loadNotifications() {
    const res = await SVS.api("/api/notifications");
    document.getElementById("notif-provider").textContent = res.provider.toUpperCase();
    document.getElementById("notif-recipient").textContent = res.configured_recipient || "Not set";
    const inp = document.getElementById("test-sms-recipient");
    if (!inp.value && res.configured_recipient) inp.value = res.configured_recipient;

    const body = document.getElementById("notifications-table-body");
    body.innerHTML = res.notifications.length
      ? res.notifications.map((n) => `
        <tr>
          <td class="mono">${SVS.escapeHtml(n.notification_id)}</td>
          <td><span class="mono">${SVS.escapeHtml(n.vehicle_id || "SYSTEM")}</span><div style="font-size:11px;color:var(--text-muted);">${SVS.escapeHtml(n.driver_name)}</div></td>
          <td class="mono">${SVS.escapeHtml(n.event_id || "—")}</td>
          <td class="mono">${SVS.escapeHtml(n.recipient)}</td>
          <td style="max-width:260px;font-size:11.5px;white-space:pre-line;color:var(--text-secondary);">${SVS.escapeHtml(n.message.slice(0, 140))}${n.message.length > 140 ? "…" : ""}</td>
          <td><span class="badge badge-neutral">${SVS.escapeHtml(n.provider.toUpperCase())}</span></td>
          <td>${SVS.statusBadge(n.notification_status)}</td>
          <td style="font-size:12px;">${SVS.formatDateTime(n.created_at)}</td>
        </tr>`).join("")
      : `<tr><td colspan="8" class="empty-state">No notification records yet.</td></tr>`;
  }

  document.getElementById("test-sms-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const r = await SVS.api("/api/notifications/test", {
        method: "POST",
        body: JSON.stringify({ recipient: document.getElementById("test-sms-recipient").value.trim() }),
      });
      SVS.toast(`Test SMS result: ${r.notification.notification_status}`, "success");
      loadNotifications();
    } catch (err) {
      SVS.toast(err.message, "danger");
    }
  });

  document.getElementById("btn-refresh-notifs").addEventListener("click", () => loadNotifications().catch((e) => SVS.toast(e.message, "danger")));
  loadNotifications().catch((e) => SVS.toast(e.message, "danger"));
});
