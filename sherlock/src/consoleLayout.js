const LS_KEY = "sherlock.console.height";
const FLOAT_LS_KEY = "sherlock.console.float";
const MIN_H = 200;
const DEFAULT_H = 420;
const MAX_H_FRAC = 0.75;

let panelEl = null;
let handleEl = null;
let floatOverlay = null;
let floatWindow = null;
let isDragging = false;
let dragStartY = 0;
let dragStartH = 0;
let isFloating = false;
let floatDragX = 0;
let floatDragY = 0;
let floatResizeW = 0;
let floatResizeH = 0;
let floatResizeMode = null;

function loadHeight() {
    try { const v = localStorage.getItem(LS_KEY); if (v) return Math.max(MIN_H, Math.min(parseFloat(v), window.innerHeight * MAX_H_FRAC)); } catch {}
    return null;
}

function saveHeight(h) {
    try { localStorage.setItem(LS_KEY, String(h)); } catch {}
}

function loadFloatState() {
    try { const v = localStorage.getItem(FLOAT_LS_KEY); if (v) return JSON.parse(v); } catch {}
    return null;
}

function saveFloatState(state) {
    try { localStorage.setItem(FLOAT_LS_KEY, JSON.stringify(state)); } catch {}
}

function removeFloatState() {
    try { localStorage.removeItem(FLOAT_LS_KEY); } catch {}
}

function applyHeight(h) {
    if (!panelEl) return;
    const clamped = Math.max(MIN_H, Math.min(h, window.innerHeight * MAX_H_FRAC));
    panelEl.style.height = clamped + "px";
    panelEl.classList.add("is-resized");
    saveHeight(clamped);
}

function resetHeight() {
    if (!panelEl) return;
    panelEl.style.height = "";
    panelEl.classList.remove("is-resized");
    try { localStorage.removeItem(LS_KEY); } catch {}
}

function onResizeStart(e) {
    if (!panelEl) return;
    isDragging = true;
    dragStartY = e.clientY ?? e.touches?.[0]?.clientY ?? 0;
    dragStartH = panelEl.offsetHeight;
    handleEl?.classList.add("sherlock-resize-handle--active");
    document.body.style.cursor = "ns-resize";
    document.body.style.userSelect = "none";
    document.addEventListener("mousemove", onResizeMove);
    document.addEventListener("mouseup", onResizeEnd);
    document.addEventListener("touchmove", onResizeMove, { passive: true });
    document.addEventListener("touchend", onResizeEnd);
}

function onResizeMove(e) {
    if (!isDragging || !panelEl) return;
    const clientY = e.clientY ?? e.touches?.[0]?.clientY ?? 0;
    const deltaY = clientY - dragStartY;
    applyHeight(dragStartH - deltaY);
}

function onResizeEnd() {
    isDragging = false;
    handleEl?.classList.remove("sherlock-resize-handle--active");
    document.body.style.cursor = "";
    document.body.style.userSelect = "";
    document.removeEventListener("mousemove", onResizeMove);
    document.removeEventListener("mouseup", onResizeEnd);
    document.removeEventListener("touchmove", onResizeMove);
    document.removeEventListener("touchend", onResizeEnd);
}

function buildFloatWindow() {
    const existing = document.querySelector(".sherlock-float-overlay");
    if (existing) existing.remove();
    const existingW = document.querySelector(".sherlock-float-window");
    if (existingW) existingW.remove();

    floatOverlay = document.createElement("div");
    floatOverlay.className = "sherlock-float-overlay";

    floatWindow = document.createElement("div");
    floatWindow.className = "sherlock-float-window";

    const statusEl = panelEl?.querySelector(".ask-sherlock-status");
    const statusText = statusEl?.textContent || "Investigating...";
    const statusClass = statusEl?.className || "";

    floatWindow.innerHTML = `
        <div class="sherlock-float-header">
            <span class="sherlock-float-label">SHERLOCK</span>
            <span class="sherlock-float-status ${statusClass}">${escapeHtml(statusText)}</span>
            <div class="sherlock-float-controls">
                <button class="float-dock">Dock</button>
                <button class="float-close">Close</button>
            </div>
        </div>
        <div class="sherlock-float-body"></div>
        <div class="sherlock-float-resize"></div>
    `;

    document.body.appendChild(floatOverlay);
    document.body.appendChild(floatWindow);

    const body = floatWindow.querySelector(".sherlock-float-body");
    if (panelEl && body) {
        const msgEl = panelEl.querySelector(".ask-sherlock-messages");
        const composerEl = panelEl.querySelector(".ask-sherlock-composer");
        if (msgEl) body.appendChild(msgEl.cloneNode(true));
        if (composerEl) body.appendChild(composerEl.cloneNode(true));
    }

    const dockBtn = floatWindow.querySelector(".float-dock");
    const closeBtn = floatWindow.querySelector(".float-close");
    const header = floatWindow.querySelector(".sherlock-float-header");
    const resizeCorner = floatWindow.querySelector(".sherlock-float-resize");
    const saved = loadFloatState();

    if (saved) {
        floatWindow.style.left = saved.x + "px";
        floatWindow.style.top = saved.y + "px";
        floatWindow.style.width = saved.w + "px";
        floatWindow.style.height = saved.h + "px";
    } else {
        floatWindow.style.left = "10%";
        floatWindow.style.top = "10%";
        floatWindow.style.width = "480px";
        floatWindow.style.height = "420px";
    }

    dockBtn.addEventListener("click", dockFromFloat);
    closeBtn.addEventListener("click", closeFloat);
    header.addEventListener("mousedown", onFloatDragStart);
    resizeCorner.addEventListener("mousedown", onFloatResizeStart);

    floatOverlay.classList.add("is-open");

    return floatWindow;
}

function onFloatDragStart(e) {
    if (e.target.closest(".sherlock-float-controls")) return;
    floatDragX = e.clientX - floatWindow.getBoundingClientRect().left;
    floatDragY = e.clientY - floatWindow.getBoundingClientRect().top;
    document.addEventListener("mousemove", onFloatDragMove);
    document.addEventListener("mouseup", onFloatDragEnd);
}

function onFloatDragMove(e) {
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const fw = floatWindow.offsetWidth;
    const fh = floatWindow.offsetHeight;
    let x = e.clientX - floatDragX;
    let y = e.clientY - floatDragY;
    x = Math.max(0, Math.min(x, vw - fw));
    y = Math.max(0, Math.min(y, vh - fh));
    floatWindow.style.left = x + "px";
    floatWindow.style.top = y + "px";
}

function onFloatDragEnd() {
    document.removeEventListener("mousemove", onFloatDragMove);
    document.removeEventListener("mouseup", onFloatDragEnd);
    persistFloatPosition();
}

function onFloatResizeStart(e) {
    e.stopPropagation();
    const rect = floatWindow.getBoundingClientRect();
    floatResizeW = rect.width;
    floatResizeH = rect.height;
    floatDragX = e.clientX;
    floatDragY = e.clientY;
    floatResizeMode = "se";
    document.addEventListener("mousemove", onFloatResizeMove);
    document.addEventListener("mouseup", onFloatResizeEnd);
}

function onFloatResizeMove(e) {
    if (!floatResizeMode) return;
    const dw = e.clientX - floatDragX;
    const dh = e.clientY - floatDragY;
    const nw = Math.max(380, floatResizeW + dw);
    const nh = Math.max(320, Math.min(floatResizeH + dh, window.innerHeight * 0.9));
    floatWindow.style.width = nw + "px";
    floatWindow.style.height = nh + "px";
}

function onFloatResizeEnd() {
    floatResizeMode = null;
    document.removeEventListener("mousemove", onFloatResizeMove);
    document.removeEventListener("mouseup", onFloatResizeEnd);
    persistFloatPosition();
}

function persistFloatPosition() {
    const rect = floatWindow.getBoundingClientRect();
    saveFloatState({ x: rect.left, y: rect.top, w: rect.width, h: rect.height });
}

function dockFromFloat() {
    if (!panelEl) return;
    panelEl.style.display = "";
    showPanel();
    if (floatWindow) { floatWindow.remove(); floatWindow = null; }
    if (floatOverlay) { floatOverlay.remove(); floatOverlay = null; }
    isFloating = false;
    removeFloatState();
}

function showPanel() {
    if (!panelEl) return;
    panelEl.style.display = "";
    panelEl.style.visibility = "";
}

function closeFloat() {
    if (floatWindow) { floatWindow.remove(); floatWindow = null; }
    if (floatOverlay) { floatOverlay.remove(); floatOverlay = null; }
    isFloating = false;
    removeFloatState();
    if (panelEl) { panelEl.style.display = "none"; }
}

function undockConsole() {
    if (!panelEl) return;
    isFloating = true;
    panelEl.style.display = "none";
    buildFloatWindow();
}

function initConsoleLayout(panel) {
    panelEl = panel;
    if (!panelEl) return;

    const saved = loadHeight();
    if (saved) {
        applyHeight(saved);
    }

    handleEl = document.createElement("div");
    handleEl.className = "sherlock-resize-handle";
    handleEl.addEventListener("mousedown", onResizeStart);
    handleEl.addEventListener("touchstart", onResizeStart, { passive: true });

    const parent = panelEl.parentNode;
    if (parent) {
        const terminal = parent.querySelector("#agent-terminal");
        if (terminal?.nextSibling === panelEl) {
            parent.insertBefore(handleEl, panelEl);
        } else if (terminal) {
            terminal.parentNode.insertBefore(handleEl, terminal.nextSibling);
        } else {
            parent.insertBefore(handleEl, panelEl);
        }
    }

    const floatBtn = panelEl.querySelector(".ask-sherlock-float-btn");
    if (floatBtn) {
        floatBtn.addEventListener("click", undockConsole);
    }

    window.addEventListener("resize", () => {
        if (panelEl.classList.contains("is-resized")) {
            const h = parseFloat(panelEl.style.height);
            if (h) applyHeight(h);
        }
    });
}

function escapeHtml(s) {
    if (typeof s !== "string") return "";
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

export { initConsoleLayout, undockConsole, dockFromFloat, applyHeight, resetHeight };