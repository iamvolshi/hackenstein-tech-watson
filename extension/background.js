// Scribe Observer — background service worker.
//
// The gate lives here: this worker injects the content scripts only
// into tabs whose host the user has enabled. Known hosts
// (web.whatsapp.com, linkedin.com) are never injected until the
// user enables them in the popup. The worker never injects anywhere
// on its own, never opens tabs, never clicks anything.
//
// Injection order, per tab:
//   1. content/page-bus.js — in the MAIN world, so it can wrap the
//      page's own fetch / XHR / WebSocket and see replies arriving
//      on the event bus. It only observes; it never changes a
//      request or a response.
//   2. content/devsnitcher-redaction.js + content/observe.js — in
//      the isolated world, so observe.js can call
//      DevsnitcherRedaction.redactText and listen for the bus
//      messages page-bus.js forwards with window.postMessage.
//
// It also carries the bridge health: the popup asks "is Scribe
// running?" and this worker answers from a real fetch to
// http://127.0.0.1:8765/health.
import { ALWAYS_ALLOWED, KNOWN_HOSTS, BRIDGE_URL } from "./gates.js";

const STORE_KEY = "scribe-enabled-hosts";

async function enabledHosts() {
  const data = await chrome.storage.local.get(STORE_KEY);
  return data[STORE_KEY] || [];
}

async function isEnabled(host) {
  if (ALWAYS_ALLOWED.includes(host)) return true;
  return (await enabledHosts()).includes(host);
}

async function setObserving(on) {
  await chrome.storage.local.set({ "scribe-observing": on });
  chrome.action.setBadgeText({ text: on ? "●" : "" });
  chrome.action.setBadgeBackgroundColor({ color: "#2e7d32" });
}

async function injectInto(tabId, host) {
  if (!(await isEnabled(host))) return false;
  const observing = (await chrome.storage.local.get("scribe-observing"))["scribe-observing"];
  if (!observing) return false;
  // The bus hook goes in first, in the MAIN world, before the
  // isolated-world observer starts listening for its messages.
  await chrome.scripting.executeScript({
    target: { tabId },
    world: "MAIN",
    files: ["content/page-bus.js"],
  });
  await chrome.scripting.executeScript({
    target: { tabId },
    // The redaction bundle goes in first, in the same isolated
    // world, so observe.js can call DevsnitcherRedaction.redactText.
    files: ["content/devsnitcher-redaction.js", "content/observe.js"],
  });
  return true;
}

chrome.tabs.onUpdated.addListener(async (tabId, changeInfo, tab) => {
  if (changeInfo.status !== "complete" || !tab.url) return;
  const host = new URL(tab.url).hostname;
  await injectInto(tabId, host).catch(() => {});
});

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  (async () => {
    if (message.type === "scribe-bridge-health") {
      try {
        const res = await fetch(BRIDGE_URL + "/health");
        sendResponse({ up: res.ok });
      } catch (e) {
        sendResponse({ up: false });
      }
    } else if (message.type === "scribe-set-observing") {
      await setObserving(!!message.on);
      sendResponse({ ok: true });
    } else if (message.type === "scribe-snitch") {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      if (tab && tab.id) {
        await chrome.tabs.sendMessage(tab.id, { type: "scribe-snitch" }).catch(() => {});
      }
      sendResponse({ ok: true });
    } else if (message.type === "scribe-gates") {
      sendResponse({
        alwaysAllowed: ALWAYS_ALLOWED,
        known: KNOWN_HOSTS,
        enabled: await enabledHosts(),
        observing: !!(await chrome.storage.local.get("scribe-observing"))["scribe-observing"],
      });
    } else if (message.type === "scribe-enable-host") {
      const host = message.host;
      if (!KNOWN_HOSTS[host]) {
        sendResponse({ ok: false, error: "unknown host" });
        return;
      }
      const hosts = await enabledHosts();
      if (!hosts.includes(host)) hosts.push(host);
      await chrome.storage.local.set({ [STORE_KEY]: hosts });
      sendResponse({ ok: true });
    } else if (message.type === "scribe-disable-host") {
      const hosts = (await enabledHosts()).filter((h) => h !== message.host);
      await chrome.storage.local.set({ [STORE_KEY]: hosts });
      sendResponse({ ok: true });
    }
  })();
  return true;
});
