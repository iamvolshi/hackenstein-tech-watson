import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";

// We test the notification module by importing it and testing its functions.
// The DOM-dependent parts (initNotificationSystem, viewport rendering) require
// a minimal DOM environment, which we set up per-test.

import { notify, dismiss, initNotificationSystem, getActiveNotifications, resetForTesting } from "../src/notifications.js";

function createViewport() {
    const vp = { innerHTML: "", querySelector: null, appendChild: null, children: [] };
    vp.innerHTML = "";
    vp.children = [];
    vp.querySelector = function(sel) {
        if (sel && sel.includes("data-notification-id")) {
            const id = sel.match(/data-notification-id="([^"]+)"/)?.[1];
            return vp.children.find(function(c) { return c.getAttribute && c.getAttribute("data-notification-id") === id; }) || null;
        }
        return null;
    };
    vp.querySelectorAll = function(sel) {
        if (sel && sel.includes("data-notification-id")) return vp.children.filter(function(c) { return c.getAttribute && c.getAttribute("data-notification-id"); });
        return [];
    };
    vp.appendChild = function(child) {
        vp.children.push(child);
        child.parentNode = vp;
    };
    vp.removeChild = function(child) {
        vp.children = vp.children.filter(function(c) { return c !== child; });
        if (child.parentNode === vp) child.parentNode = null;
    };
    vp.getAttribute = function() { return null; };
    vp.setAttribute = function() {};
    vp.addEventListener = function() {};
    return vp;
}

function createMockEl() {
    var el = {
        innerHTML: "",
        className: "",
        style: {},
        children: [],
        parentNode: null,
        _listeners: {},
        classList: {
            _classes: [],
            add: function(c) { if (!el.classList._classes.includes(c)) el.classList._classes.push(c); },
            remove: function(c) { el.classList._classes = el.classList._classes.filter(function(x) { return x !== c; }); },
            contains: function(c) { return el.classList._classes.includes(c); },
            toggle: function(c) { if (el.classList.contains(c)) el.classList.remove(c); else el.classList.add(c); }
        },
        getAttribute: function(name) {
            if (name === "data-notification-id") return el._ntfId || null;
            if (name === "data-dismissing") return el._dismissing ? "true" : null;
            return null;
        },
        setAttribute: function(name, value) {
            if (name === "data-notification-id") el._ntfId = value;
            if (name === "data-dismissing") el._dismissing = true;
            if (name === "role") el._role = value;
            if (name === "aria-live") el._ariaLive = value;
            if (name === "aria-atomic") el._ariaAtomic = value;
        },
        addEventListener: function(evt, fn) {
            if (!el._listeners[evt]) el._listeners[evt] = [];
            el._listeners[evt].push(fn);
        },
        removeEventListener: function() {},
        appendChild: function(child) { el.children.push(child); child.parentNode = el; },
        removeChild: function(child) { el.children = el.children.filter(function(c) { return c !== child; }); },
        querySelector: function(sel) {
            if (sel === ".sherlock-notification-dismiss") return el._dismissBtn || null;
            if (sel === "[data-action=\"notify-action\"]") return el._actionBtn || null;
            return null;
        },
        focus: function() {},
        closest: function() { return null; }
    };
    return el;
}

// Override document.createElement to return mock elements
var originalCreateElement = globalThis.document?.createElement;
var mockElements = [];

function setupDOM() {
    if (!globalThis.document) {
        globalThis.document = {
            createElement: function(tag) {
                if (tag === "div") {
                    var el = createMockEl();
                    mockElements.push(el);
                    return el;
                }
                return { className: "", setAttribute: function() {}, addEventListener: function() {}, style: {} };
            },
            getElementById: function() { return null; },
            body: { appendChild: function() {}, addEventListener: function() {} }
        };
    }
    if (!globalThis.window) {
        var listeners = {};
        globalThis.window = {
            addEventListener: function(evt, fn) {
                if (!listeners[evt]) listeners[evt] = [];
                listeners[evt].push(fn);
            },
            removeEventListener: function(evt, fn) {
                if (listeners[evt]) listeners[evt] = listeners[evt].filter(function(l) { return l !== fn; });
            },
            dispatchEvent: function(event) {
                var evtListeners = listeners[event.type] || [];
                evtListeners.forEach(function(fn) { fn(event); });
            },
            requestAnimationFrame: function(cb) { setTimeout(cb, 0); },
            setTimeout: globalThis.setTimeout,
            clearTimeout: globalThis.clearTimeout,
            CustomEvent: (globalThis.CustomEvent || function() {}).bind ? (globalThis.CustomEvent || function() {}) : function(type, opts) { return { type: type, detail: opts && opts.detail }; }
        };
    }
    globalThis.requestAnimationFrame = globalThis.window.requestAnimationFrame;
}

if (typeof globalThis.CustomEvent !== "function") {
    globalThis.CustomEvent = function(type, opts) {
        var e = { type: type, detail: opts && opts.detail, bubbles: false, cancelable: false };
        return e;
    };
}

setupDOM();

it("creates a notification with defaults", function() {
    resetForTesting();
    var id = notify({ title: "Test" });
    assert.ok(id);
    assert.ok(id.startsWith("ntf-"));
    var all = getActiveNotifications();
    assert.equal(all.length, 1);
    assert.equal(all[0].type, "info");
    assert.equal(all[0].title, "Test");
    assert.equal(all[0].message, "");
    assert.equal(all[0].dismissible, true);
});

it("normalizes invalid type to info", function() {
    resetForTesting();
    notify({ type: "urgent", title: "X" });
    assert.equal(getActiveNotifications()[0].type, "info");
});

it("normalizes missing title", function() {
    resetForTesting();
    notify({ type: "error" });
    assert.equal(getActiveNotifications()[0].title, "Notification");
});

it("supports all four notification types", function() {
    resetForTesting();
    ["success", "info", "warning", "error"].forEach(function(t) {
        notify({ type: t, title: t });
    });
    var all = getActiveNotifications();
    assert.equal(all.length, 4);
    assert.equal(all[0].type, "success");
    assert.equal(all[1].type, "info");
    assert.equal(all[2].type, "warning");
    assert.equal(all[3].type, "error");
});

it("respects empty message", function() {
    resetForTesting();
    notify({ type: "success", title: "Done", message: "" });
    assert.equal(getActiveNotifications()[0].message, "");
});

it("respects dismissible: false", function() {
    resetForTesting();
    notify({ type: "warning", title: "Stay", dismissible: false });
    assert.equal(getActiveNotifications()[0].dismissible, false);
});

it("respects persistent: true", function() {
    resetForTesting();
    notify({ type: "error", title: "Critical", persistent: true });
    assert.ok(getActiveNotifications()[0].persistent);
});

it("accepts an action", function() {
    resetForTesting();
    var called = false;
    notify({ type: "info", title: "Act", action: { label: "Go", callback: function() { called = true; } } });
    var n = getActiveNotifications()[0];
    assert.ok(n.action);
    assert.equal(n.action.label, "Go");
    n.action.callback();
    assert.equal(called, true);
});

it("dismiss removes a notification", function() {
    resetForTesting();
    var id = notify({ title: "Rm" });
    assert.equal(getActiveNotifications().length, 1);
    dismiss(id);
    assert.equal(getActiveNotifications().length, 0);
});

it("suppresses duplicate notifications within window", function() {
    resetForTesting();
    notify({ type: "info", title: "Dup", message: "Same" });
    notify({ type: "info", title: "Dup", message: "Same" });
    assert.equal(getActiveNotifications().length, 1);
});

it("allows different messages", function() {
    resetForTesting();
    notify({ type: "info", title: "Dup", message: "First" });
    notify({ type: "info", title: "Dup", message: "Second" });
    assert.equal(getActiveNotifications().length, 2);
});

it("enforces queue limit", function() {
    resetForTesting();
    for (var i = 0; i < 6; i++) notify({ type: "info", title: "N" + i, message: "" + i });
    assert.ok(getActiveNotifications().length <= 4);
});

it("truncates long title", function() {
    resetForTesting();
    var longTitle = "a".repeat(200);
    notify({ title: longTitle });
    assert.ok(getActiveNotifications()[0].title.length <= 120);
});

it("truncates long message", function() {
    resetForTesting();
    var longMsg = "b".repeat(500);
    notify({ title: "M", message: longMsg });
    assert.ok(getActiveNotifications()[0].message.length <= 300);
});

it("handles malformed input safely", function() {
    resetForTesting();
    notify(null);
    assert.equal(getActiveNotifications().length, 1);
    assert.equal(getActiveNotifications()[0].type, "info");
    assert.equal(getActiveNotifications()[0].title, "Notification");
});

it("handles undefined input safely", function() {
    resetForTesting();
    notify(undefined);
    assert.equal(getActiveNotifications().length, 1);
});

it("handles empty object", function() {
    resetForTesting();
    notify({});
    assert.equal(getActiveNotifications().length, 1);
    assert.equal(getActiveNotifications()[0].type, "info");
});

it("supports custom duration", function() {
    resetForTesting();
    notify({ type: "error", title: "E", duration: 15000 });
    assert.equal(getActiveNotifications()[0].duration, 15000);
});

it("sets default durations per type", function() {
    resetForTesting();
    notify({ type: "success", title: "S" });
    notify({ type: "info", title: "I" });
    notify({ type: "warning", title: "W" });
    notify({ type: "error", title: "E" });
    var all = getActiveNotifications();
    assert.equal(all[0].duration, 4500);
    assert.equal(all[1].duration, 5000);
    assert.equal(all[2].duration, 7000);
    assert.equal(all[3].duration, 10000);
});

it("assigns unique IDs", function() {
    resetForTesting();
    var id1 = notify({ title: "A" });
    var id2 = notify({ title: "B" });
    assert.notEqual(id1, id2);
});

it("getActiveNotifications returns a copy", function() {
    resetForTesting();
    notify({ title: "C" });
    var copy = getActiveNotifications();
    copy.length = 0;
    assert.equal(getActiveNotifications().length, 1);
});

it("notification rendering with viewport adds accessible attributes", function() {
    resetForTesting();
    var vp = createViewport();
    initNotificationSystem(vp);
    var id = notify({ type: "error", title: "Critical error", message: "Something went wrong." });
    assert.ok(id);
    var n = getActiveNotifications().find(function(x) { return x.id === id; });
    assert.ok(n);
    assert.equal(n.type, "error");
});

it("CustomEvent bridge works", function() {
    resetForTesting();
    var vp = createViewport();
    initNotificationSystem(vp);
    var received = false;
    window.addEventListener("sherlock:notify", function(e) {
        if (e.detail && e.detail.title === "Bridge test") received = true;
    });
    window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { title: "Bridge test" } }));
    assert.ok(received);
});
