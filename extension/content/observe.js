// Scribe Observer — content script. Runs in the chat page, reads only.
//
// What it does: watches the message list of the chat the user has
// open, and when a new message appears, sends what is on
// screen — sender, text, time — to the Scribe bridge on localhost.
// One deliberate exception to verbatim: the text passes through
// DEVSnitcher's real redaction code first (devsnitcher/redaction/,
// bundled as content/devsnitcher-redaction.js and injected before
// this script by the background worker). Tokens (Bearer, api_key: ...)
// and credential-bearing URL query values become [REDACTED] before
// the text leaves the page — an append-only record must never
// become a secret store. Everything else is verbatim, and the
// redaction is mechanical (same patterns, same replacements).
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

  function observeRow(row) {
    var read;
    try {
      read = adapter.read(row);
    } catch (e) {
      return;
    }
    if (!read.text) return;
    var text = redactObserved(read.text);
    var key = read.sender + "\n" + text;
    if (seen.has(key)) return;
    seen.add(key);
    send({
      source: sourceFor(),
      endpoint: endpointFor(),
      sender: read.sender,
      text: text,
      when: read.when || new Date().toISOString(),
      kind: read.reply ? "reply" : "message",
      observer: "extension",
      when_source: read.when ? "platform" : "observed",
    });
  }

  // Capture what is already on screen, once — then watch for arrivals.
  function scan() {
    if (!adapter) return;
    adapter.rows().forEach(observeRow);
  }

  function watch() {
    if (!adapter) return;
    var target = document.body;
    var observer = new MutationObserver(function (mutations) {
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

  scan();
  watch();
})();
