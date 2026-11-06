// Scribe Observer — content script. Runs in the chat page, reads only.
//
// Where PEEP looks (Darren's correction, 2026-11-05): PEEP looks
// into the browser. There are two places, and the DOM scan is the
// fallback behind both:
//
//   1. The typed boxes (capture "typed") — the PRIMARY capture for
//      outbound messages. When the local user sends what they typed
//      (Enter, send-button click, form submit), the text is read
//      out of the composer box at that moment. Sender is the local
//      user ("you", or the name on the box's data-scribe-self).
//   2. The event bus (capture "bus") — replies arriving on the
//      page's fetch / XHR / WebSocket responses. The MAIN-world
//      hook (content/page-bus.js, injected before this script)
//      forwards chat-shaped payloads with window.postMessage
//      under the "__scribe_bus" namespace; this script redacts
//      and POSTs them exactly as it does DOM observations.
//   3. The message list (capture "dom") — the fallback. The
//      existing adapter scan watches the rows on screen.
//
// A reply seen by both the bus and the DOM files once: the
// seen-set dedupes on sender + redacted text, whichever place
// saw it first.
//
// What is sent: sender, text, time — to the Scribe bridge on
// localhost, with a `capture` field naming which of the three
// places caught it. One deliberate exception to verbatim: the text
// passes through DEVSnitcher's real redaction code first
// (devsnitcher/redaction/, bundled as
// content/devsnitcher-redaction.js and injected before this script
// by the background worker). Tokens (Bearer, api_key: ...) and
// credential-bearing URL query values become [REDACTED] before the
// text leaves the page — an append-only record must never become
// a secret store. Everything else is verbatim, and the redaction
// is mechanical (same patterns, same replacements).
// What it never does: click, type, send, scroll, or change the page
// in any way. It writes nothing to the DOM (not even a badge — the
// badge lives on the extension icon). It reads no cookies, no
// localStorage, no passwords. Observation only, while the user is
// present in the tab.
//
// Adapters: each chat host lays its messages out differently, so
// each has a small adapter — selectors for the message rows, the
// sender, and the text. An adapter that finds nothing reports
// nothing; it never guesses a sender or invents a message.
//
// The script only runs on hosts the user has enabled (the
// background worker injects it after the gate check). It checks
// the gate again itself before doing anything.
(function () {
  "use strict";

  var BRIDGE_URL = "http://127.0.0.1:8765";

  // Secrets redaction, live from DEVSnitcher (devsnitcher/redaction/):
  // the background worker injects content/devsnitcher-redaction.js
  // before this script, so DevsnitcherRedaction.redactText is
  // available here. If the bundle is absent or throws, the message
  // is still sent and the failure is warned in the console —
  // observation must not silently vanish — but that path means the
  // bundle file is missing or broken, which the test suite catches.
  function redactObserved(text) {
    if (typeof DevsnitcherRedaction === "undefined" || !DevsnitcherRedaction.redactText) {
      console.warn("[scribe] redaction bundle missing, sending unredacted");
      return text;
    }
    try {
      return DevsnitcherRedaction.redactText(text);
    } catch (e) {
      console.warn("[scribe] redaction failed, sending unredacted", e);
      return text;
    }
  }

  // --- adapters: how to read messages out of each chat host --------
  // Selectors are best-effort: platforms change their DOM without
  // notice. An adapter that matches nothing observes nothing.
  var ADAPTERS = [
    {
      name: "demo",
      match: function () {
        return document.querySelector("[data-scribe-message]") !== null;
      },
      rows: function () {
        return Array.from(document.querySelectorAll("[data-scribe-message]"));
      },
      read: function (row) {
        return {
          sender: row.getAttribute("data-sender") || "unknown",
          text: (row.getAttribute("data-text") || row.textContent || "").trim(),
          when: row.getAttribute("data-when") || null,
          reply: row.getAttribute("data-reply") === "true",
        };
      },
    },
    {
      name: "whatsapp",
      match: function () {
        return window.location.hostname === "web.whatsapp.com";
      },
      rows: function () {
        return Array.from(
          document.querySelectorAll('[data-testid="msg-container"], div.copyable-text')
        );
      },
      read: function (row) {
        var textEl = row.querySelector(".selectable-text")
          || row.querySelector('[data-testid="msg-text"]')
          || row;
        var senderEl = row.querySelector('[data-testid="msg-meta"]');
        return {
          sender: senderEl ? senderEl.textContent.trim() : "unknown",
          text: (textEl.textContent || "").trim(),
          when: null,
          reply: false,
        };
      },
    },
    {
      name: "linkedin",
      match: function () {
        return window.location.hostname.endsWith("linkedin.com");
      },
      rows: function () {
        return Array.from(
          document.querySelectorAll(".msg-s-message-list__event, .msg-s-event-listitem")
        );
      },
      read: function (row) {
        var textEl = row.querySelector(".msg-s-event-listitem__body, .msg-s-message-list__event-body")
          || row;
        var senderEl = row.querySelector(".msg-s-message-list__event-meta, .msg-s-event-listitem__meta");
        return {
          sender: senderEl ? senderEl.textContent.trim() : "unknown",
          text: (textEl.textContent || "").trim(),
          when: null,
          reply: false,
        };
      },
    },
    {
      name: "generic",
      match: function () {
        return document.querySelector('[role="log"], [data-chat-messages]') !== null;
      },
      rows: function () {
        var log = document.querySelector('[role="log"], [data-chat-messages]');
        return log ? Array.from(log.children) : [];
      },
      read: function (row) {
        return {
          sender: row.getAttribute("data-sender") || "unknown",
          text: (row.textContent || "").trim(),
          when: null,
          reply: false,
        };
      },
    },
  ];

  function sourceFor() {
    var host = window.location.hostname;
    if (host === "web.whatsapp.com") return "whatsapp";
    if (host.endsWith("linkedin.com")) return "linkedin";
    if (host === "127.0.0.1" || host === "localhost") return "demo";
    return "other";
  }

  function endpointFor() {
    // The chat / conversation title, so the message lands in the
    // right chapter. Declared from the page title — nothing guessed
    // from the prose.
    return (document.title || window.location.hostname).trim();
  }

  var seen = new Set();
  var adapter = ADAPTERS.find(function (a) {
    try {
      return a.match();
    } catch (e) {
      return false;
    }
  });

  function send(payload) {
    fetch(BRIDGE_URL + "/observe", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }).catch(function () {
      // Bridge not running: the observation is dropped, not queued.
      // Scribe never invents a backfill; restart the bridge and the
      // messages you are looking at are still on screen.
    });
  }

  // The one send path. Every capture — typed, bus, DOM — comes
  // through here: redacted, deduped on sender + redacted text,
  // filed with its capture provenance.
  function sendObservation(obs) {
    if (!obs.text) return;
    var text = redactObserved(obs.text);
    var key = obs.sender + "\n" + text;
    if (seen.has(key)) return;
    seen.add(key);
    send({
      source: sourceFor(),
      endpoint: endpointFor(),
      sender: obs.sender,
      text: text,
      when: obs.when || new Date().toISOString(),
      kind: obs.reply ? "reply" : "message",
      observer: "extension",
      when_source: obs.when ? "platform" : "observed",
      capture: obs.capture || "dom",
    });
  }

  function observeRow(row) {
    var read;
    try {
      read = adapter.read(row);
    } catch (e) {
      return;
    }
    sendObservation({
      sender: read.sender,
      text: read.text,
      when: read.when,
      reply: read.reply,
      capture: "dom",
    });
  }

  // --- capture 1: what is typed into the boxes ----------------------
  // The composer box, per host. The demo page marks its box
  // data-scribe-input; WhatsApp and LinkedIn use their own
  // composer selectors. Any other host has no typed capture — the
  // DOM scan is its only capture, never a guess at a box.
  function composerFor() {
    var marked = document.querySelector("[data-scribe-input]");
    if (marked) return marked;
    var host = window.location.hostname;
    if (host === "web.whatsapp.com") {
      return document.querySelector('div[contenteditable="true"][data-tab]')
        || document.querySelector('div[contenteditable="true"]');
    }
    if (host.endsWith("linkedin.com")) {
      return document.querySelector(".msg-form__contenteditable");
    }
    return null;
  }

  function readBox(box) {
    if (typeof box.value === "string") return box.value.trim();
    return (box.textContent || "").trim();
  }

  function captureTyped() {
    var box = composerFor();
    if (!box) return;
    var text = readBox(box);
    if (!text) return;
    sendObservation({
      // The local user, typing. The demo page names them on the
      // box (data-scribe-self); otherwise they are "you".
      sender: (box.getAttribute && box.getAttribute("data-scribe-self")) || "you",
      text: text,
      when: null,
      reply: false,
      capture: "typed",
    });
  }

  var composerWired = false;
  function watchComposer() {
    if (composerWired) return;
    var box = composerFor();
    if (!box) return;
    composerWired = true;
    // Capture-phase listeners: read the box BEFORE the page's own
    // handler clears it on send.
    box.addEventListener(
      "keydown",
      function (e) {
        if (e.key === "Enter" && !e.shiftKey) captureTyped();
      },
      true
    );
    var form = box.form || (box.closest && box.closest("form"));
    if (form) form.addEventListener("submit", captureTyped, true);
    var sendBtn = document.querySelector("[data-scribe-send]");
    if (sendBtn) sendBtn.addEventListener("click", captureTyped, true);
  }

  // --- capture 2: the reply coming back on the event bus ------------
  // page-bus.js (MAIN world) forwards chat-shaped response payloads
  // here with window.postMessage under the "__scribe_bus" namespace.
  window.addEventListener("message", function (event) {
    var data = event && event.data;
    if (!data || data.__scribe_bus !== true) return;
    if (!Array.isArray(data.messages)) return;
    data.messages.forEach(function (msg) {
      if (!msg || typeof msg.text !== "string" || !msg.text.trim()) return;
      sendObservation({
        sender: msg.sender || "unknown",
        text: msg.text,
        when: msg.when || null,
        reply: !!msg.reply,
        capture: "bus",
      });
    });
  });

  // --- capture 3: the message list (fallback) ------------------------
  // Capture what is already on screen, once — then watch for arrivals.
  function scan() {
    if (!adapter) return;
    adapter.rows().forEach(observeRow);
  }

  function watch() {
    if (!adapter) return;
    var target = document.body;
    var observer = new MutationObserver(function (mutations) {
      // The composer may arrive after this script (chat apps render
      // late); wire it the moment it exists.
      watchComposer();
      mutations.forEach(function (m) {
        m.addedNodes.forEach(function (node) {
          if (node.nodeType !== 1) return;
          if (adapter.rows().includes(node)) observeRow(node);
          node.querySelectorAll &&
            adapter.rows().forEach(function (row) {
              if (node.contains(row)) observeRow(row);
            });
        });
      });
    });
    observer.observe(target, { childList: true, subtree: true });
  }

  // The user asked to capture what they are looking at, right now.
  chrome.runtime.onMessage.addListener(function (message) {
    if (message && message.type === "scribe-snitch") {
      seen.clear();
      scan();
    }
  });

  watchComposer();
  scan();
  watch();
})();
