/* ============================================
   SHERLOCK — Accessible Notification System
   OCME Modernization — July 2026
   ============================================ */

const NOTIFICATION_TYPES = ["success", "info", "warning", "error"];
const DEFAULT_DURATIONS = { success: 4500, info: 5000, warning: 7000, error: 10000 };
const VISIBLE_LIMIT = 4;
const DUPLICATE_WINDOW_MS = 3000;

let idCounter = 0;
let activeNotifications = [];
let viewportEl = null;
let initialized = false;

function installHeaderNotificationStyles() {
  var header = document.getElementById("mission-header");
  if (!header) return;

  var divider = header.querySelector(".header-divider");
  if (divider) divider.remove();

  var status = document.getElementById("mission-status");
  var slot = header.querySelector(".header-status-slot");
  if (!slot) {
    slot = document.createElement("div");
    slot.className = "header-status-slot";
    var actions = header.querySelector(".header-actions");
    header.insertBefore(slot, actions || null);
  }

  if (status && status.parentElement !== slot) slot.appendChild(status);
  if (viewportEl && viewportEl.parentElement !== slot) slot.appendChild(viewportEl);

  if (document.getElementById("sherlock-header-notification-styles")) return;
  var style = document.createElement("style");
  style.id = "sherlock-header-notification-styles";
  style.textContent = `
    @media (min-width: 769px) {
      #mission-header {
        grid-template-columns: 250px auto minmax(0, 1fr) auto !important;
      }
      #mission-header .header-divider,
      #mission-header .header-spacer {
        display: none !important;
      }
      #mission-header .header-case {
        margin-left: 0 !important;
        padding-left: 0 !important;
      }
      .header-status-slot {
        min-width: 0;
        height: 72px;
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 0 20px;
        overflow: hidden;
      }
      .header-status-slot #mission-status {
        margin: 0 !important;
        padding: 0 !important;
        border: 0 !important;
        background: transparent !important;
        white-space: nowrap;
      }
      .header-status-slot .sherlock-notification-viewport {
        position: static !important;
        inset: auto !important;
        width: min(520px, 100%) !important;
        max-width: 520px !important;
        margin: 0 !important;
        z-index: auto !important;
      }
      .header-status-slot .sherlock-notification {
        width: 100%;
        min-height: 54px;
        max-height: 56px;
        align-items: center;
        padding: 7px 10px;
        box-shadow: none;
        overflow: hidden;
      }
      .header-status-slot .sherlock-notification-icon,
      .header-status-slot .sherlock-notification-actions {
        margin-top: 0;
      }
      .header-status-slot .sherlock-notification-message {
        margin-top: 2px;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
      }
      .header-status-slot.has-notification #mission-status {
        display: none !important;
      }
    }

    body:not(.sherlock-landing-active) #workspace-ingestion {
      min-height: calc(100dvh - 72px) !important;
      height: calc(100dvh - 72px) !important;
      padding: 8px !important;
      gap: 0 !important;
      display: block !important;
      overflow: hidden !important;
    }
    body:not(.sherlock-landing-active) #workspace-ingestion .case-hero {
      display: none !important;
    }
    body:not(.sherlock-landing-active) #chronos-import-overlay {
      width: 100% !important;
      height: 100% !important;
      min-height: 0 !important;
      margin: 0 !important;
      padding: 0 !important;
      display: block !important;
    }
    body:not(.sherlock-landing-active) #chronos-persistent-root {
      width: 100% !important;
      max-width: none !important;
      height: 100% !important;
      min-height: 0 !important;
      margin: 0 !important;
    }
    body:not(.sherlock-landing-active) #chronos-persistent-root .chronos-import-chamber {
      width: 100% !important;
      height: 100% !important;
      min-height: 0 !important;
      max-height: none !important;
      grid-template-rows: auto minmax(0, 1fr) 52px !important;
    }
    body:not(.sherlock-landing-active) #chronos-persistent-root .chronos-import-body {
      height: 100% !important;
      min-height: 0 !important;
    }
    body:not(.sherlock-landing-active) #chronos-persistent-root .chronos-watch-zone,
    body:not(.sherlock-landing-active) #chronos-persistent-root .chronos-tree-zone,
    body:not(.sherlock-landing-active) #chronos-persistent-root .chronos-events-zone {
      height: 100% !important;
    }
    body:not(.sherlock-landing-active) #chronos-persistent-root .chronos-watch-zone {
      justify-content: center !important;
      padding-top: 18px !important;
      padding-bottom: 18px !important;
    }
    body:not(.sherlock-landing-active) #chronos-persistent-root .chronos-watch {
      width: clamp(200px, 14vw, 260px) !important;
      max-width: 78% !important;
      margin: 0 auto 12px !important;
    }
    body:not(.sherlock-landing-active) #chronos-persistent-root .chronos-import-footer {
      height: 52px !important;
      min-height: 52px !important;
      max-height: 52px !important;
      align-self: end !important;
    }

    body:not(.sherlock-landing-active) #workspace-timeline:not(.hidden) {
      width: 100% !important;
      max-width: none !important;
      height: calc(100dvh - 72px) !important;
      min-height: calc(100dvh - 72px) !important;
      margin: 0 !important;
      padding: 8px !important;
      overflow: hidden !important;
      box-sizing: border-box !important;
    }
    body:not(.sherlock-landing-active) #workspace-timeline:not(.hidden) > .tempus-landing-panel {
      width: 100% !important;
      max-width: none !important;
      height: 100% !important;
      min-height: 0 !important;
      margin: 0 !important;
      display: grid !important;
      grid-template-rows: auto minmax(0, 1fr) !important;
      overflow: hidden !important;
      box-sizing: border-box !important;
    }
    body:not(.sherlock-landing-active) #workspace-timeline:not(.hidden) > .tempus-landing-panel > .pane-header {
      min-height: 86px !important;
      margin: 0 !important;
      padding: 14px 20px !important;
      align-items: center !important;
      border-bottom: 1px solid var(--sites-line) !important;
      background: var(--sites-panel) !important;
    }
    body:not(.sherlock-landing-active) #workspace-timeline:not(.hidden) > .tempus-landing-panel > .pane-header .pane-title {
      margin: 0 0 4px !important;
    }
    body:not(.sherlock-landing-active) #workspace-timeline:not(.hidden) #tempus-explorer-root {
      height: 100% !important;
      min-height: 0 !important;
      padding: 18px 20px 20px !important;
      overflow: auto !important;
      box-sizing: border-box !important;
    }
    body:not(.sherlock-landing-active) #workspace-timeline:not(.hidden) .tempus-living-shell {
      min-height: 100% !important;
    }
    body:not(.sherlock-landing-active) #workspace-timeline:not(.hidden) .tempus-living-months {
      grid-template-columns: repeat(4, minmax(0, 1fr)) !important;
      gap: 10px !important;
    }

    @media (max-width: 1180px) {
      body:not(.sherlock-landing-active) #workspace-ingestion {
        height: auto !important;
        min-height: calc(100dvh - 72px) !important;
        overflow: auto !important;
      }
      body:not(.sherlock-landing-active) #chronos-import-overlay,
      body:not(.sherlock-landing-active) #chronos-persistent-root,
      body:not(.sherlock-landing-active) #chronos-persistent-root .chronos-import-chamber {
        height: auto !important;
        min-height: 620px !important;
      }
      body:not(.sherlock-landing-active) #workspace-timeline:not(.hidden) {
        height: auto !important;
        min-height: calc(100dvh - 72px) !important;
        overflow: auto !important;
      }
      body:not(.sherlock-landing-active) #workspace-timeline:not(.hidden) > .tempus-landing-panel {
        height: auto !important;
        min-height: 620px !important;
      }
      body:not(.sherlock-landing-active) #workspace-timeline:not(.hidden) .tempus-living-months {
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
      }
    }
    @media (max-width: 700px) {
      body:not(.sherlock-landing-active) #workspace-timeline:not(.hidden) .tempus-living-months {
        grid-template-columns: 1fr !important;
      }
    }
  `;
  document.head.appendChild(style);
}

function updateHeaderStatusVisibility() {
  var slot = viewportEl && viewportEl.closest(".header-status-slot");
  if (slot) slot.classList.toggle("has-notification", activeNotifications.length > 0);
}

function generateId() { return "ntf-" + String(++idCounter); }

function normalize(partial) {
  if (!partial || typeof partial !== "object") partial = {};
  const rawType = String(partial.type || "info").toLowerCase();
  const type = NOTIFICATION_TYPES.includes(rawType) ? rawType : "info";
  const title = String(partial.title || "Notification").slice(0, 120);
  const message = partial.message ? String(partial.message).slice(0, 300) : "";
  const duration = typeof partial.duration === "number" && partial.duration >= 0 ? partial.duration : (DEFAULT_DURATIONS[type] || 5000);
  const dismissible = partial.dismissible !== false;
  const persistent = partial.persistent === true;
  const action = partial.action && typeof partial.action === "object" ? {
    label: String(partial.action.label || "OK").slice(0, 40),
    callback: typeof partial.action.callback === "function" ? partial.action.callback : null
  } : null;
  return { id: generateId(), type, title, message, duration, dismissible, persistent, action, createdAt: Date.now() };
}

function isDuplicate(candidate) {
  const now = Date.now();
  return activeNotifications.some(function(n) {
    return n.type === candidate.type && n.title === candidate.title && n.message === candidate.message && (now - n.createdAt) < DUPLICATE_WINDOW_MS;
  });
}

function removeNotification(id) {
  activeNotifications = activeNotifications.filter(function(n) { return n.id !== id; });
  updateHeaderStatusVisibility();
  var el = viewportEl && viewportEl.querySelector("[data-notification-id=\"" + id + "\"]");
  if (el) {
    el.setAttribute("data-dismissing", "true");
    if (typeof el.addEventListener === "function") {
      el.addEventListener("animationend", function() { if (el && el.parentNode) el.parentNode.removeChild(el); });
    }
    if (!el.parentNode) return;
    setTimeout(function() { if (el && el.parentNode) el.parentNode.removeChild(el); }, 300);
  }
}

function render() {
  if (!viewportEl) return;
  updateHeaderStatusVisibility();
  var ids = activeNotifications.map(function(n) { return n.id; });
  var existing = Array.from(viewportEl.querySelectorAll("[data-notification-id]"));
  existing.forEach(function(el) {
    if (ids.indexOf(el.getAttribute("data-notification-id")) === -1) {
      el.setAttribute("data-dismissing", "true");
      el.addEventListener("animationend", function() { if (el.parentNode) el.parentNode.removeChild(el); });
      setTimeout(function() { if (el.parentNode) el.parentNode.removeChild(el); }, 300);
    }
  });
  activeNotifications.forEach(function(n) {
    if (viewportEl.querySelector("[data-notification-id=\"" + n.id + "\"]")) return;
    var el = document.createElement("div");
    el.className = "sherlock-notification sherlock-notification--" + n.type;
    el.setAttribute("data-notification-id", n.id);
    el.setAttribute("role", n.type === "error" ? "alert" : "status");
    el.setAttribute("aria-live", n.type === "error" ? "assertive" : "polite");
    el.setAttribute("aria-atomic", "true");
    var iconMap = { success: "fa-solid fa-circle-check", info: "fa-solid fa-circle-info", warning: "fa-solid fa-triangle-exclamation", error: "fa-solid fa-circle-xmark" };
    var html = "<div class=\"sherlock-notification-icon\"><i class=\"" + (iconMap[n.type] || iconMap.info) + "\"></i></div><div class=\"sherlock-notification-body\"><div class=\"sherlock-notification-title\">" + escapeHtml(n.title) + "</div>";
    if (n.message) html += "<div class=\"sherlock-notification-message\">" + escapeHtml(n.message) + "</div>";
    html += "</div><div class=\"sherlock-notification-actions\">";
    if (n.action) html += "<button class=\"sherlock-notification-action-btn\" data-action=\"notify-action\">" + escapeHtml(n.action.label) + "</button>";
    if (n.dismissible) html += "<button class=\"sherlock-notification-dismiss\" aria-label=\"Dismiss notification\">&times;</button>";
    html += "</div>";
    el.innerHTML = html;
    var dismissBtn = el.querySelector(".sherlock-notification-dismiss");
    if (dismissBtn) dismissBtn.addEventListener("click", function() { removeNotification(n.id); });
    var actionBtn = el.querySelector("[data-action=\"notify-action\"]");
    if (actionBtn && n.action && n.action.callback) {
      actionBtn.addEventListener("click", function() {
        try { n.action.callback(); } catch (e) { /* safe */ }
        removeNotification(n.id);
      });
    }
    if (typeof el.addEventListener === "function") {
      el.addEventListener("mouseenter", function() { n._paused = true; });
      el.addEventListener("mouseleave", function() { n._paused = false; });
      el.addEventListener("focusin", function() { n._paused = true; });
      el.addEventListener("focusout", function() { n._paused = false; });
    }
    viewportEl.appendChild(el);
    requestAnimationFrame(function() { if (el.classList) el.classList.add("sherlock-notification--visible"); });
  });
}

function escapeHtml(str) {
  if (str == null) return "";
  return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function scheduleTimeouts() {
  activeNotifications.forEach(function(n) { if (n._timeout) clearTimeout(n._timeout); });
  activeNotifications.forEach(function(n) {
    if (n.persistent) return;
    var remaining = n._remaining != null ? n._remaining : n.duration;
    n._timeout = setTimeout(function() { removeNotification(n.id); }, remaining);
    n._startedAt = Date.now();
    n._remaining = null;
  });
}

export function notify(partial) {
  var n = normalize(partial);
  if (isDuplicate(n)) return n.id;
  activeNotifications.push(n);
  if (activeNotifications.length > VISIBLE_LIMIT) {
    var toRemove = activeNotifications.filter(function(x) { return !x.persistent; });
    if (toRemove.length > 0) removeNotification(toRemove[0].id);
  }
  render();
  scheduleTimeouts();
  return n.id;
}

export function dismiss(id) {
  removeNotification(id);
}

export function initNotificationSystem(viewportElement) {
  if (initialized) return;
  viewportEl = viewportElement;
  installHeaderNotificationStyles();
  updateHeaderStatusVisibility();
  initialized = true;
  window.addEventListener("sherlock:notify", function(e) {
    if (e.detail && typeof e.detail === "object") notify(e.detail);
  });
  window.addEventListener("sherlock:notification-dismiss", function(e) {
    if (e.detail && e.detail.id) dismiss(e.detail.id);
  });
}

export function getActiveNotifications() {
  return activeNotifications.slice();
}

export function resetForTesting() {
  activeNotifications.forEach(function(n) { if (n._timeout) clearTimeout(n._timeout); });
  activeNotifications = [];
  if (viewportEl) viewportEl.innerHTML = "";
  updateHeaderStatusVisibility();
  idCounter = 0;
}
