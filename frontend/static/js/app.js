/* Shared utility functions for Smart Vehicle Security & Monitoring dashboard. */

window.SVS = (function () {
  async function api(url, options = {}) {
    const opts = {
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    };
    const resp = await fetch(url, opts);
    let data = {};
    try {
      data = await resp.json();
    } catch (_) {
      data = { ok: false, error: `Unexpected server response (HTTP ${resp.status})` };
    }
    if (!resp.ok) {
      if (resp.status === 401 && !url.includes("/api/auth/")) {
        window.location.href = "/login";
      }
      const err = new Error(data.error || `Request failed (HTTP ${resp.status})`);
      err.status = resp.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function toast(message, type = "info", durationMs = 4000) {
    const container = document.getElementById("toast-container");
    if (!container) return;
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.innerHTML = `<span>${escapeHtml(message)}</span>`;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 0.25s ease";
      setTimeout(() => el.remove(), 260);
    }, durationMs);
  }

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
  }

  function formatDateTime(iso) {
    if (!iso) return "—";
    try {
      const d = new Date(iso);
      return d.toLocaleString(undefined, {
        year: "numeric",
        month: "short",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
    } catch (_) {
      return iso;
    }
  }

  function timeAgo(iso) {
    if (!iso) return "Never";
    const diffSec = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
    if (diffSec < 5) return "just now";
    if (diffSec < 60) return `${diffSec}s ago`;
    if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
    if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
    return `${Math.floor(diffSec / 86400)}d ago`;
  }

  function statusBadge(status) {
    const s = String(status || "").toUpperCase();
    let cls = "badge-neutral";
    if (["ONLINE", "VALID", "ACTIVE", "AUTHORISED", "ENROLLED", "COMPLETED", "MOCK_SENT", "REQUEST_ACCEPTED", "NOTIFICATION_SENT", "UNLOCKED"].includes(s)) {
      cls = "badge-success";
    } else if (["OFFLINE", "EXPIRED", "INVALID", "REVOKED", "SUSPENDED", "FAILED", "NOTIFICATION_FAILED", "UNAUTHORISED", "DRIVER_NOT_REGISTERED", "DRIVER_NOT_PERMITTED", "LICENCE_EXPIRED", "LICENCE_INVALID", "CATEGORY_MISMATCH", "DETECTED", "CONFIRMED"].includes(s)) {
      cls = "badge-danger";
    } else if (["PENDING", "PENDING_CONFIRMATION", "SENT", "INTERRUPTED", "MANUAL_SIMULATION", "INACTIVE", "LOCKED"].includes(s)) {
      cls = "badge-warning";
    }
    if (s === "LOCKED") cls = "badge-neutral";
    return `<span class="badge ${cls}">${escapeHtml(s.replace(/_/g, " "))}</span>`;
  }

  function openModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add("open");
  }

  function closeModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.remove("open");
  }

  let confirmCallback = null;
  function confirmAction(title, message, onConfirm, confirmLabel = "Confirm", btnClass = "btn-danger") {
    const titleEl = document.getElementById("confirm-modal-title");
    const msgEl = document.getElementById("confirm-modal-message");
    const okBtn = document.getElementById("confirm-modal-ok");
    if (!titleEl || !msgEl || !okBtn) {
      if (window.confirm(message)) onConfirm();
      return;
    }
    titleEl.textContent = title;
    msgEl.textContent = message;
    okBtn.textContent = confirmLabel;
    okBtn.className = `btn ${btnClass}`;
    confirmCallback = onConfirm;
    openModal("confirm-modal");
  }

  function initGlobalUi() {
    const menuBtn = document.getElementById("mobile-menu-btn");
    const sidebar = document.getElementById("sidebar");
    const overlay = document.getElementById("sidebar-overlay");
    if (menuBtn && sidebar && overlay) {
      menuBtn.addEventListener("click", () => {
        sidebar.classList.toggle("open");
        overlay.classList.toggle("open");
      });
      overlay.addEventListener("click", () => {
        sidebar.classList.remove("open");
        overlay.classList.remove("open");
      });
    }

    const okBtn = document.getElementById("confirm-modal-ok");
    if (okBtn) {
      okBtn.addEventListener("click", async () => {
        const fn = confirmCallback;
        confirmCallback = null;
        closeModal("confirm-modal");
        try {
          if (typeof fn === "function") await fn();
        } catch (err) {
          toast(err.message, "danger");
        }
      });
    }

    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
    });
  }

  document.addEventListener("DOMContentLoaded", initGlobalUi);

  return { api, toast, escapeHtml, formatDateTime, timeAgo, statusBadge, openModal, closeModal, confirmAction };
})();
