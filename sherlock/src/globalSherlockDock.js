let initialized = false;
let mountObserver = null;

function installStyles() {
  if (document.getElementById("global-sherlock-dock-styles")) return;
  const style = document.createElement("style");
  style.id = "global-sherlock-dock-styles";
  style.textContent = `
    #global-sherlock-launcher {
      position: static;
      left: auto;
      right: auto;
      bottom: auto;
      z-index: 1180;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 10px;
      width: 100%;
      box-sizing: border-box;
      min-height: 48px;
      padding: 8px 12px;
      margin-top: 8px;
      border: 1px solid var(--sites-line, #d7ddd9);
      border-radius: 10px;
      background: color-mix(in srgb, var(--sites-panel, #fff) 94%, transparent);
      color: var(--sites-ink, #17201d);
      font-family: "IBM Plex Mono", monospace;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: .08em;
      cursor: pointer;
      backdrop-filter: blur(12px);
      transition: background .18s ease, border-color .18s ease, color .18s ease;
    }
    #global-sherlock-launcher:hover,
    #global-sherlock-launcher:focus-visible {
      background: color-mix(in srgb, var(--sites-pale, #eaf0ed) 60%, var(--sites-panel, #fff));
      border-color: var(--sites-green-2, #2f6a56);
      outline: none;
    }
    #global-sherlock-launcher img {
      width: 40px;
      height: 40px;
      object-fit: contain;
      border-radius: 50%;
    }
    #global-sherlock-dock {
      position: fixed;
      top: 72px;
      right: 0;
      bottom: 0;
      z-index: 1170;
      width: min(470px, calc(100vw - 24px));
      display: grid;
      grid-template-rows: 64px minmax(0, 1fr);
      border-left: 1px solid var(--sites-line, #d7ddd9);
      background: var(--sites-panel, #fff);
      box-shadow: -18px 0 50px rgba(24, 42, 35, .18);
      transform: translateX(102%);
      visibility: hidden;
      transition: transform .22s ease, visibility 0s linear .22s;
    }
    body.sherlock-ask-dock-open #global-sherlock-dock {
      transform: translateX(0);
      visibility: visible;
      transition: transform .22s ease;
    }
    body.sherlock-ask-dock-open #global-sherlock-launcher {
      opacity: 0;
      pointer-events: none;
      transform: translateY(8px);
    }
    .global-sherlock-dock-header {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 10px 14px;
      border-bottom: 1px solid var(--sites-line, #d7ddd9);
      background: var(--sites-paper, #f7f8f6);
    }
    .global-sherlock-dock-header img {
      width: 42px;
      height: 42px;
      object-fit: contain;
    }
    .global-sherlock-dock-title {
      min-width: 0;
      flex: 1;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .global-sherlock-dock-title strong {
      color: var(--sites-ink, #17201d);
      font-family: "IBM Plex Mono", monospace;
      font-size: 13px;
      letter-spacing: .11em;
    }
    .global-sherlock-dock-title span {
      color: var(--sites-muted, #66716d);
      font-size: 11px;
    }
    .global-sherlock-dock-close {
      width: 34px;
      height: 34px;
      display: grid;
      place-items: center;
      border: 1px solid var(--sites-line, #d7ddd9);
      border-radius: 6px;
      background: transparent;
      color: var(--sites-ink, #17201d);
      cursor: pointer;
      font-size: 20px;
    }
    .global-sherlock-dock-close:hover,
    .global-sherlock-dock-close:focus-visible {
      border-color: var(--sites-green-2, #2f6a56);
      outline: none;
    }
    .global-sherlock-dock-body {
      min-height: 0;
      overflow: hidden;
      background: var(--sites-panel, #fff);
    }
    #global-sherlock-dock #sherlock-companion-root {
      height: 100%;
      min-height: 0;
      display: flex;
      border-top: 0;
      background: transparent;
    }
    #global-sherlock-dock .sherlock-companion {
      width: 100%;
      height: 100%;
      min-height: 0;
      max-height: none;
    }
    #global-sherlock-dock .sc-header {
      display: none;
    }
    #global-sherlock-dock .sc-conversation {
      padding: 16px;
      gap: 10px;
    }
    #global-sherlock-dock .sc-conversation-empty {
      min-height: 220px;
    }
    #global-sherlock-dock .sc-message {
      max-width: 92%;
    }
    #global-sherlock-dock .sc-message-text {
      padding: 9px 11px;
      line-height: 1.5;
    }
    #global-sherlock-dock .sc-suggestions {
      padding: 10px 14px;
      border-top: 1px solid var(--sites-line, #d7ddd9);
    }
    #global-sherlock-dock .sc-composer {
      padding: 12px 14px;
    }
    #global-sherlock-dock .sc-textarea {
      min-height: 42px;
      padding: 10px 12px;
    }
    #global-sherlock-dock .sc-send-btn {
      width: 42px;
      height: 42px;
    }
    #global-sherlock-dock .sc-status-bar {
      min-height: 28px;
      padding: 4px 14px;
    }
    body.sherlock-landing-active #global-sherlock-launcher,
    body.sherlock-landing-active #global-sherlock-dock {
      display: none !important;
    }
    @media (max-width: 768px) {
      #global-sherlock-launcher {
        min-height: 44px;
      }
      #global-sherlock-dock {
        top: 64px;
        width: 100vw;
      }
    }
    @media (prefers-reduced-motion: reduce) {
      #global-sherlock-launcher,
      #global-sherlock-dock {
        transition: none;
      }
    }
  `;
  document.head.appendChild(style);
}

function currentWorkspaceContext() {
  const activeButton = document.querySelector("[data-workspace].active");
  const workspace = activeButton?.dataset?.workspace || "ingestion";
  const activeTab = document.querySelector(`#workspace-${workspace} .workspace-tab.is-active`);
  return {
    workspace,
    tab: activeTab?.dataset?.tab || null
  };
}

function mountDock(root) {
  if (!root || document.getElementById("global-sherlock-dock")) return Boolean(root);
  installStyles();

  const launcher = document.createElement("button");
  launcher.id = "global-sherlock-launcher";
  launcher.type = "button";
  launcher.setAttribute("aria-controls", "global-sherlock-dock");
  launcher.setAttribute("aria-expanded", "false");
  launcher.setAttribute("aria-label", "Ask SHERLOCK");
  launcher.innerHTML = '<img src="/images/faviconweb.png" alt=""><span>ASK SHERLOCK</span>';

  const dock = document.createElement("aside");
  dock.id = "global-sherlock-dock";
  dock.setAttribute("aria-hidden", "true");
  dock.setAttribute("aria-label", "Ask SHERLOCK investigation companion");
  dock.innerHTML = `
    <div class="global-sherlock-dock-header">
      <img src="/images/faviconweb.png" alt="">
      <div class="global-sherlock-dock-title">
        <strong>ASK SHERLOCK</strong>
        <span>Investigate the active case from anywhere.</span>
      </div>
      <button type="button" class="global-sherlock-dock-close" aria-label="Close Ask SHERLOCK">×</button>
    </div>
    <div class="global-sherlock-dock-body"></div>
  `;

  const body = dock.querySelector(".global-sherlock-dock-body");
  body.appendChild(root);
  const sidebar = document.getElementById("sherlock-nav");
  const ingest = document.getElementById("nav-ingest");
  if (sidebar && ingest && ingest.nextSibling) {
    sidebar.insertBefore(launcher, ingest.nextSibling);
  } else {
    document.body.append(launcher);
  }
  document.body.append(dock);

  function open() {
    document.body.classList.add("sherlock-ask-dock-open");
    launcher.setAttribute("aria-expanded", "true");
    dock.setAttribute("aria-hidden", "false");
    window.dispatchEvent(new CustomEvent("sherlock:context-change", {
      detail: currentWorkspaceContext()
    }));
    window.setTimeout(() => dock.querySelector(".sc-textarea")?.focus(), 80);
  }

  function close() {
    document.body.classList.remove("sherlock-ask-dock-open");
    launcher.setAttribute("aria-expanded", "false");
    dock.setAttribute("aria-hidden", "true");
    launcher.focus({ preventScroll: true });
  }

  launcher.addEventListener("click", open);
  dock.querySelector(".global-sherlock-dock-close")?.addEventListener("click", close);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && document.body.classList.contains("sherlock-ask-dock-open")) close();
  });
  window.addEventListener("sherlock:workspace-reset", close);

  window.__sherlockAskDock = { open, close };
  return true;
}

export function initGlobalSherlockDock() {
  if (initialized) return;
  initialized = true;

  const root = document.getElementById("sherlock-companion-root");
  if (mountDock(root)) return;

  mountObserver = new MutationObserver(() => {
    const candidate = document.getElementById("sherlock-companion-root");
    if (!candidate) return;
    mountObserver?.disconnect();
    mountObserver = null;
    mountDock(candidate);
  });
  mountObserver.observe(document.body, { childList: true, subtree: true });
}
