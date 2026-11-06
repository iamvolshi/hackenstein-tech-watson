// Scribe page bus — MAIN-world hook. Injected by the background
// worker BEFORE observe.js, with chrome.scripting.executeScript
// world "MAIN".
//
// Why MAIN: the isolated world sees the page's DOM but not the
// page's own JavaScript — window.fetch, XMLHttpRequest and
// WebSocket there are the browser's originals, not the page's.
// The reply comes back on the event bus in the page's world, so
// the hook has to live in the page's world to see it.
//
// What it does: wraps window.fetch and XMLHttpRequest (WebSocket
// best-effort) so that when a response arrives, it reads a copy
// of the payload, pulls out chat-shaped messages, and forwards
// them to observe.js (isolated world) with window.postMessage
// under the "__scribe_bus" namespace. observe.js redacts and
// POSTs to the bridge exactly as it does for DOM observations.
//
// What it never does: change a request, change a response, click,
// type, send, or touch the page. The wrapped fetch returns the
// original response untouched (the hook reads response.clone()).
// It reads no cookies, no localStorage, no passwords. If any
// step throws, the page carries on as if the hook were not there.
(function () {
  "use strict";

  // Injected again on tab update: hook once.
  if (window.__scribeBusHooked) return;
  window.__scribeBusHooked = true;

  // --- chat-shaped payloads ---------------------------------------
  // A message is an object with a text-shaped field and a
  // sender-shaped field. Containers (messages / replies / results /
  // data / items / events, or a nested .message object) are walked
  // one level at a time, to a bounded depth. Anything else —
  // health checks, bridge acks, HTML — yields nothing.
  function asMessage(obj) {
    if (!obj || typeof obj !== "object") return null;
    var text = obj.text || obj.content || obj.body || obj.message;
    var sender = obj.sender || obj.author || obj.from || obj.name;
    if (typeof text !== "string" || text.trim() === "") return null;
    if (typeof sender !== "string" || sender.trim() === "") return null;
    return {
      sender: sender,
      text: text,
      when: obj.when || obj.timestamp || obj.time || obj.created_at || null,
      reply: obj.reply === true || obj.is_reply === true,
    };
  }

  function extract(value) {
    var found = [];
    function walk(node, depth) {
      if (depth > 4 || node === null || node === undefined) return;
      if (Array.isArray(node)) {
        node.forEach(function (item) { walk(item, depth + 1); });
        return;
      }
      if (typeof node !== "object") return;
      var msg = asMessage(node);
      if (msg) {
        found.push(msg);
        return;
      }
      ["messages", "replies", "results", "data", "items", "events"].forEach(
        function (key) {
          if (Array.isArray(node[key])) walk(node[key], depth + 1);
        }
      );
      if (node.message && typeof node.message === "object") {
        walk(node.message, depth + 1);
      }
    }
    walk(value, 0);
    return found;
  }

  function handleText(text) {
    if (typeof text !== "string" || text === "") return;
    var parsed;
    try {
      parsed = JSON.parse(text);
    } catch (e) {
      return; // not JSON — nothing chat-shaped to forward
    }
    var messages = extract(parsed);
    if (messages.length) {
      window.postMessage({ __scribe_bus: true, messages: messages }, "*");
    }
  }

  // --- fetch ---------------------------------------------------------
  try {
    var origFetch = window.fetch;
    if (typeof origFetch === "function") {
      window.fetch = function () {
        return origFetch.apply(this, arguments).then(function (resp) {
          try {
            // Read a copy; the page gets the original untouched.
            resp.clone().text().then(handleText).catch(function () {});
          } catch (e) {
            // The page must never notice the hook failed.
          }
          return resp;
        });
      };
    }
  } catch (e) {
    // No fetch to wrap: the page carries on.
  }

  // --- XMLHttpRequest -----------------------------------------------
  try {
    if (typeof XMLHttpRequest !== "undefined" && XMLHttpRequest.prototype) {
      var origSend = XMLHttpRequest.prototype.send;
      XMLHttpRequest.prototype.send = function () {
        var xhr = this;
        try {
          xhr.addEventListener("load", function () {
            try {
              if (typeof xhr.responseText === "string") {
                handleText(xhr.responseText);
              } else if (xhr.response && typeof xhr.response === "string") {
                handleText(xhr.response);
              }
            } catch (e) {
              // The page must never notice the hook failed.
            }
          });
        } catch (e) {
          // No listener, no observation — the request still goes out.
        }
        return origSend.apply(this, arguments);
      };
    }
  } catch (e) {
    // No XHR to wrap: the page carries on.
  }

  // --- WebSocket (best-effort) ---------------------------------------
  // Text frames are observed the same way. If wrapping fails the
  // socket still opens — observation is never worth breaking chat.
  try {
    if (typeof window.WebSocket === "function") {
      var OrigWS = window.WebSocket;
      window.WebSocket = function (url, protocols) {
        var ws =
          protocols === undefined ? new OrigWS(url) : new OrigWS(url, protocols);
        try {
          ws.addEventListener("message", function (ev) {
            try {
              if (typeof ev.data === "string") handleText(ev.data);
            } catch (e) {
              // The socket must never notice the hook failed.
            }
          });
        } catch (e) {
          // No listener, no observation — the socket still works.
        }
        return ws;
      };
      window.WebSocket.prototype = OrigWS.prototype;
      window.WebSocket.CONNECTING = OrigWS.CONNECTING;
      window.WebSocket.OPEN = OrigWS.OPEN;
      window.WebSocket.CLOSING = OrigWS.CLOSING;
      window.WebSocket.CLOSED = OrigWS.CLOSED;
    }
  } catch (e) {
    // No WebSocket to wrap: the page carries on.
  }
})();
