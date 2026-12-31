/* Driver management and R307 fingerprint enrolment workflow controller. */

document.addEventListener("DOMContentLoaded", () => {
  let driversCache = [];
  let vehiclesCache = [];

  async function loadVehiclesList() {
    const res = await SVS.api("/api/vehicles");
    vehiclesCache = res.vehicles;
    const checks = document.getElementById("df-vehicle-checks");
    checks.innerHTML = vehiclesCache.length
      ? vehiclesCache.map((v) => `
        <label class="checkbox-chip">
          <input type="checkbox" value="${SVS.escapeHtml(v.vehicle_id)}" class="df-veh-check" />
          <span class="mono">${SVS.escapeHtml(v.vehicle_id)}</span> (${SVS.escapeHtml(v.vehicle_name)})
        </label>`).join("")
      : `<span style="color:var(--text-muted);font-size:12px;">No vehicles registered yet.</span>`;

    const sel = document.getElementById("enrol-vehicle");
    sel.innerHTML = vehiclesCache.map((v) => `<option value="${SVS.escapeHtml(v.vehicle_id)}">${SVS.escapeHtml(v.vehicle_id)} — ${SVS.escapeHtml(v.vehicle_name)} (${SVS.escapeHtml(v.device_id || "No device")})</option>`).join("");
  }

  async function loadDrivers() {
    const search = document.getElementById("driver-search").value.trim();
    const qs = search ? `?search=${encodeURIComponent(search)}` : "";
    const res = await SVS.api(`/api/drivers${qs}`);
    driversCache = res.drivers;
    document.getElementById("driver-count-badge").textContent = `${res.count} driver${res.count === 1 ? "" : "s"}`;

    const body = document.getElementById("drivers-table-body");
    if (!res.drivers.length) {
      body.innerHTML = `<tr><td colspan="6" class="empty-state">No drivers found.</td></tr>`;
      return;
    }

    body.innerHTML = res.drivers.map((d) => {
      const slots = d.fingerprint_mappings.length
        ? d.fingerprint_mappings.map((m) => `<div style="font-size:11px;" class="mono">${SVS.escapeHtml(m.vehicle_id)}: #${m.fingerprint_id ?? "?"} (${SVS.escapeHtml(m.enrolment_status)})</div>`).join("")
        : `<div style="font-size:11px;color:var(--text-muted);">No slot mapped</div>`;
      return `
        <tr>
          <td>
            <a href="/drivers/${encodeURIComponent(d.driver_id)}"><strong>${SVS.escapeHtml(d.full_name)}</strong></a>
            <div class="mono" style="font-size:11px;color:var(--text-muted);">${SVS.escapeHtml(d.driver_id)} ${d.is_active ? "" : "(INACTIVE)"}</div>
          </td>
          <td><div>${SVS.escapeHtml(d.phone)}</div><div style="font-size:11.5px;color:var(--text-muted);">${SVS.escapeHtml(d.email || "—")}</div></td>
          <td>
            <div class="mono">${SVS.escapeHtml(d.licence_number)}</div>
            <div style="margin-top:3px;">${SVS.statusBadge(d.effective_licence_status)} <span class="badge badge-primary">${SVS.escapeHtml(d.licence_category)}</span></div>
            <div style="font-size:11px;color:var(--text-muted);">Exp: ${SVS.escapeHtml(d.licence_expiry_date)}</div>
          </td>
          <td class="mono">${SVS.escapeHtml(d.assigned_vehicle_ids.join(", ") || "None")}</td>
          <td>${SVS.statusBadge(d.fingerprint_status)}${slots}</td>
          <td>
            <div class="btn-group">
              <button type="button" class="btn btn-sm btn-primary" data-enrol="${SVS.escapeHtml(d.driver_id)}">Enrol FP</button>
              <button type="button" class="btn btn-sm btn-outline" data-edit="${SVS.escapeHtml(d.driver_id)}">Edit</button>
              ${d.is_active
                ? `<button type="button" class="btn btn-sm btn-danger" data-del="${SVS.escapeHtml(d.driver_id)}">Deactivate</button>`
                : `<button type="button" class="btn btn-sm btn-outline" data-on="${SVS.escapeHtml(d.driver_id)}">Reactivate</button>`}
            </div>
          </td>
        </tr>`;
    }).join("");

    body.querySelectorAll("[data-edit]").forEach((btn) => btn.addEventListener("click", () => openEdit(btn.dataset.edit)));
    body.querySelectorAll("[data-enrol]").forEach((btn) => btn.addEventListener("click", () => openEnrol(btn.dataset.enrol)));
    body.querySelectorAll("[data-on]").forEach((btn) => btn.addEventListener("click", async () => {
      try {
        await SVS.api(`/api/drivers/${encodeURIComponent(btn.dataset.on)}`, { method: "PUT", body: JSON.stringify({ is_active: true }) });
        loadDrivers();
      } catch (err) {
        SVS.toast(err.message, "danger");
      }
    }));
    body.querySelectorAll("[data-del]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.del;
        SVS.confirmAction("Deactivate Driver", `Deactivate driver ${id}? They will no longer be authorised to unlock vehicles.`, async () => {
          await SVS.api(`/api/drivers/${encodeURIComponent(id)}`, { method: "DELETE" });
          SVS.toast(`Driver ${id} deactivated.`, "success");
          loadDrivers();
        }, "Deactivate");
      });
    });
  }

  function openCreate() {
    document.getElementById("driver-modal-title").textContent = "Add Driver";
    document.getElementById("driver-edit-mode").value = "create";
    document.getElementById("driver-form").reset();
    document.getElementById("df-id").disabled = false;
    document.querySelectorAll(".df-veh-check").forEach((c) => { c.checked = false; });
    SVS.openModal("driver-modal");
  }

  function openEdit(id) {
    const d = driversCache.find((x) => x.driver_id === id);
    if (!d) return;
    document.getElementById("driver-modal-title").textContent = `Edit Driver: ${id}`;
    document.getElementById("driver-edit-mode").value = "edit";
    document.getElementById("df-id").value = d.driver_id;
    document.getElementById("df-id").disabled = true;
    document.getElementById("df-name").value = d.full_name;
    document.getElementById("df-phone").value = d.phone;
    document.getElementById("df-email").value = d.email || "";
    document.getElementById("df-lic-no").value = d.licence_number;
    document.getElementById("df-lic-cat").value = d.licence_category;
    document.getElementById("df-lic-exp").value = d.licence_expiry_date;
    document.getElementById("df-lic-status").value = d.licence_status;
    document.querySelectorAll(".df-veh-check").forEach((c) => {
      c.checked = d.assigned_vehicle_ids.includes(c.value);
    });
    SVS.openModal("driver-modal");
  }

  function openEnrol(id) {
    const d = driversCache.find((x) => x.driver_id === id);
    if (!d) return;
    document.getElementById("enrol-driver-id").value = id;
    document.getElementById("enrol-driver-name").textContent = `${d.full_name} (${id})`;
    document.getElementById("enrol-slot").value = "";
    SVS.openModal("enrol-modal");
  }

  document.getElementById("driver-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const mode = document.getElementById("driver-edit-mode").value;
    const id = document.getElementById("df-id").value.trim().toUpperCase();
    const assigned = Array.from(document.querySelectorAll(".df-veh-check:checked")).map((c) => c.value);
    const payload = {
      driver_id: id,
      full_name: document.getElementById("df-name").value.trim(),
      phone: document.getElementById("df-phone").value.trim(),
      email: document.getElementById("df-email").value.trim(),
      licence_number: document.getElementById("df-lic-no").value.trim().toUpperCase(),
      licence_category: document.getElementById("df-lic-cat").value,
      licence_expiry_date: document.getElementById("df-lic-exp").value,
      licence_status: document.getElementById("df-lic-status").value,
      assigned_vehicle_ids: assigned,
    };

    try {
      if (mode === "create") {
        await SVS.api("/api/drivers", { method: "POST", body: JSON.stringify(payload) });
      } else {
        await SVS.api(`/api/drivers/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(payload) });
      }
      SVS.closeModal("driver-modal");
      SVS.toast(`Driver ${id} saved.`, "success");
      loadDrivers();
    } catch (err) {
      SVS.toast(err.message, "danger");
    }
  });

  document.getElementById("enrol-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("enrol-driver-id").value;
    const payload = {
      vehicle_id: document.getElementById("enrol-vehicle").value,
      mode: document.getElementById("enrol-mode").value,
      fingerprint_id: document.getElementById("enrol-slot").value || null,
    };
    try {
      const res = await SVS.api(`/api/drivers/${encodeURIComponent(id)}/enrol-fingerprint`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      SVS.closeModal("enrol-modal");
      SVS.toast(res.message || "Enrolment initiated.", "success", 6000);
      loadDrivers();
    } catch (err) {
      SVS.toast(err.message, "danger");
    }
  });

  document.getElementById("btn-add-driver").addEventListener("click", openCreate);
  document.getElementById("driver-search").addEventListener("input", () => loadDrivers().catch(() => {}));

  Promise.all([loadVehiclesList(), loadDrivers()]).catch((err) => SVS.toast(err.message, "danger"));
});
