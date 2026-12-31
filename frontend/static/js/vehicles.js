/* Vehicle management CRUD controller. */

document.addEventListener("DOMContentLoaded", () => {
  let vehiclesCache = [];

  async function loadVehicles() {
    const search = document.getElementById("vehicle-search").value.trim();
    const status = document.getElementById("vehicle-status-filter").value;
    const params = new URLSearchParams();
    if (search) params.set("search", search);
    if (status) params.set("status", status);

    const res = await SVS.api(`/api/vehicles?${params.toString()}`);
    vehiclesCache = res.vehicles;
    document.getElementById("vehicle-count-badge").textContent = `${res.count} vehicle${res.count === 1 ? "" : "s"}`;

    const body = document.getElementById("vehicles-table-body");
    if (!res.vehicles.length) {
      body.innerHTML = `<tr><td colspan="8" class="empty-state">No vehicles match your filter. Click "+ Add Vehicle" to register one.</td></tr>`;
      return;
    }

    body.innerHTML = res.vehicles.map((v) => {
      const gpsText = v.last_location
        ? `<span class="mono">${v.last_location.latitude}, ${v.last_location.longitude}</span><div style="font-size:11px;color:var(--text-muted);">${v.last_location.age_seconds}s ago</div>`
        : `<span style="color:var(--text-muted);">No valid fix</span>`;
      const demoTag = v.is_demo ? `<span class="badge badge-warning" style="margin-left:4px;">DEMO</span>` : "";
      return `
        <tr>
          <td class="mono"><a href="/vehicles/${encodeURIComponent(v.vehicle_id)}"><strong>${SVS.escapeHtml(v.vehicle_id)}</strong></a></td>
          <td><strong>${SVS.escapeHtml(v.vehicle_name)}</strong>${demoTag}<div class="mono" style="font-size:11px;color:var(--text-muted);">${SVS.escapeHtml(v.registration_number || "No reg number")}</div></td>
          <td class="mono">${SVS.escapeHtml(v.device_id || "Unpaired")}</td>
          <td>${SVS.statusBadge(v.connection_status)}<div style="font-size:11px;color:var(--text-muted);">${SVS.timeAgo(v.last_seen)}</div></td>
          <td>${SVS.statusBadge(v.lock_status)}</td>
          <td>${SVS.statusBadge(v.trip_status)}</td>
          <td>${gpsText}</td>
          <td>
            <div class="btn-group">
              <a href="/vehicles/${encodeURIComponent(v.vehicle_id)}" class="btn btn-sm btn-outline">View</a>
              <button type="button" class="btn btn-sm btn-outline" data-edit="${SVS.escapeHtml(v.vehicle_id)}">Edit</button>
              <button type="button" class="btn btn-sm btn-danger" data-del="${SVS.escapeHtml(v.vehicle_id)}">Deactivate</button>
            </div>
          </td>
        </tr>`;
    }).join("");

    body.querySelectorAll("[data-edit]").forEach((btn) => {
      btn.addEventListener("click", () => openEdit(btn.dataset.edit));
    });
    body.querySelectorAll("[data-del]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const vid = btn.dataset.del;
        SVS.confirmAction(
          "Deactivate Vehicle",
          `Mark ${vid} as INACTIVE and set simulated lock state to LOCKED?`,
          async () => {
            await SVS.api(`/api/vehicles/${encodeURIComponent(vid)}`, { method: "DELETE" });
            SVS.toast(`${vid} deactivated.`, "success");
            loadVehicles();
          },
          "Deactivate"
        );
      });
    });
  }

  function openCreate() {
    document.getElementById("vehicle-modal-title").textContent = "Add Vehicle";
    document.getElementById("vehicle-edit-mode").value = "create";
    document.getElementById("vf-id").disabled = false;
    document.getElementById("vehicle-form").reset();
    document.getElementById("vf-status").value = "ACTIVE";
    SVS.openModal("vehicle-modal");
  }

  function openEdit(vid) {
    const v = vehiclesCache.find((x) => x.vehicle_id === vid);
    if (!v) return;
    document.getElementById("vehicle-modal-title").textContent = `Edit Vehicle: ${vid}`;
    document.getElementById("vehicle-edit-mode").value = "edit";
    document.getElementById("vf-id").value = v.vehicle_id;
    document.getElementById("vf-id").disabled = true;
    document.getElementById("vf-name").value = v.vehicle_name;
    document.getElementById("vf-reg").value = v.registration_number || "";
    document.getElementById("vf-type").value = v.vehicle_type || "MOTORCYCLE";
    document.getElementById("vf-device").value = v.device_id || "";
    document.getElementById("vf-status").value = v.active_status || "ACTIVE";
    document.getElementById("vf-desc").value = v.description || "";
    SVS.openModal("vehicle-modal");
  }

  document.getElementById("vehicle-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const mode = document.getElementById("vehicle-edit-mode").value;
    const vid = document.getElementById("vf-id").value.trim().toUpperCase();
    const payload = {
      vehicle_id: vid,
      vehicle_name: document.getElementById("vf-name").value.trim(),
      registration_number: document.getElementById("vf-reg").value.trim(),
      vehicle_type: document.getElementById("vf-type").value,
      device_id: document.getElementById("vf-device").value.trim().toUpperCase(),
      active_status: document.getElementById("vf-status").value,
      description: document.getElementById("vf-desc").value.trim(),
    };

    try {
      const res =
        mode === "create"
          ? await SVS.api("/api/vehicles", { method: "POST", body: JSON.stringify(payload) })
          : await SVS.api(`/api/vehicles/${encodeURIComponent(vid)}`, { method: "PUT", body: JSON.stringify(payload) });

      SVS.closeModal("vehicle-modal");
      SVS.toast(`Vehicle ${vid} saved.`, "success");

      if (res.device_token_once) {
        document.getElementById("issued-token-value").textContent = res.device_token_once;
        SVS.openModal("token-modal");
      }
      loadVehicles();
    } catch (err) {
      SVS.toast(err.message, "danger");
    }
  });

  document.getElementById("btn-add-vehicle").addEventListener("click", openCreate);
  document.getElementById("vehicle-search").addEventListener("input", () => loadVehicles().catch(() => {}));
  document.getElementById("vehicle-status-filter").addEventListener("change", () => loadVehicles().catch(() => {}));
  document.getElementById("btn-copy-token").addEventListener("click", async () => {
    await navigator.clipboard.writeText(document.getElementById("issued-token-value").textContent);
    SVS.toast("Device token copied.", "success");
  });

  loadVehicles().catch((err) => SVS.toast(err.message, "danger"));
});
