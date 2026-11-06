// Node DOM-stub harness — proves the extension observer half
// (Phase 7) without a real browser.
//
// Fake DOM + chrome + window + fetch/XHR/WebSocket, then the REAL
// bundles are loaded in order: devsnitcher-redaction.js,
// page-bus.js (MAIN world), observe.js (isolated world). The
// harness drives the two captures and asserts the exact bridge
// payloads that would be POSTed to http://127.0.0.1:8765/observe.
//
// Usage: node tests/node_observer_harness.js <repo-root>
// Exits non-zero with a message on the first failed check.
const fs = require("fs");
const path = require("path");

const ROOT = process.argv[2] || path.resolve(__dirname, "..");
const EXT = path.join(ROOT, "extension");

function check(cond, msg) {
  if (!cond) {
    console.error("FAIL:", msg);
    process.exit(1);
  }
}

// --- bridge posts recorded here --------------------------------------
const posts = [];

function makeResponse(bodyText) {
  return {
    ok: true,
    clone() {
      return this;
    },
    text() {
      return Promise.resolve(bodyText);
    },
    json() {
      return Promise.resolve(JSON.parse(bodyText));
    },
  };
}

function realFetch(url, opts) {
  if (typeof url === "string" && url.indexOf("http://127.0.0.1:8765") === 0) {
    posts.push(JSON.parse(opts.body));
    return Promise.resolve(makeResponse('{"accepted":true}'));
  }
  if (url === "replies.json") {
    const payload = JSON.stringify({
      replies: [
        {
          sender: "Theo",
          text: "Sounds good — see you at the Harbour Café. api_key: sk-live-99999",
          reply: true,
          when: "2026-11-05T14:07:00Z",
        },
      ],
    });
    return Promise.resolve(makeResponse(payload));
  }
  return Promise.reject(new Error("unexpected fetch " + url));
}

// --- minimal fake DOM --------------------------------------------------
const registry = [];

function descendants(el) {
  const out = [];
  (el.children || []).forEach((child) => {
    out.push(child);
    out.push(...descendants(child));
  });
  return out;
}

function matchOne(el, sel) {
  // One simple selector: optional tag, [attr] / [attr="val"], .class
  sel = sel.trim();
  if (!sel) return false;
  const tagMatch = sel.match(/^([a-zA-Z][a-zA-Z0-9]*)/);
  let rest = sel;
  if (tagMatch) {
    if (el.tagName.toLowerCase() !== tagMatch[1].toLowerCase()) return false;
    rest = sel.slice(tagMatch[1].length);
  }
  const attrRe = /\[([^\]=]+)(?:="([^"]*)")?\]/g;
  let m;
  while ((m = attrRe.exec(rest)) !== null) {
    const got = el.getAttribute(m[1]);
    if (got === null) return false;
    if (m[2] !== undefined && got !== m[2]) return false;
  }
  const classRe = /\.([A-Za-z0-9_-]+)/g;
  while ((m = classRe.exec(rest)) !== null) {
    const classes = (el.className || "").split(/\s+/);
    if (!classes.includes(m[1])) return false;
  }
  return true;
}

function queryAll(scope, sel) {
  const parts = sel.split(",").map((s) => s.trim());
  const pool = scope === documentStub ? registry : descendants(scope);
  return pool.filter((el) => parts.some((p) => matchOne(el, p)));
}

function makeEl(tag, attrs) {
  const el = {
    nodeType: 1,
    tagName: (tag || "div").toUpperCase(),
    attributes: Object.assign({}, attrs || {}),
    className: "",
    children: [],
    parentNode: null,
    textContent: "",
    value: undefined,
    form: null,
    _listeners: {},
    getAttribute(name) {
      return this.attributes[name] !== undefined ? this.attributes[name] : null;
    },
    setAttribute(name, val) {
      this.attributes[name] = String(val);
    },
    querySelectorAll(sel) {
      return queryAll(this, sel);
    },
    querySelector(sel) {
      const r = queryAll(this, sel);
      return r.length ? r[0] : null;
    },
    contains(node) {
      return node === this || descendants(this).includes(node);
    },
    closest() {
      return null;
    },
    addEventListener(type, fn) {
      (this._listeners[type] = this._listeners[type] || []).push(fn);
    },
    dispatchEvent(ev) {
      (this._listeners[ev.type] || []).forEach((fn) => fn(ev));
    },
    appendChild(child) {
      child.parentNode = this;
      this.children.push(child);
      return child;
    },
  };
  registry.push(el);
  return el;
}

const body = makeEl("body");
const documentStub = {
  title: "Harbour Café — chat with Theo (Scribe demo)",
  body,
  querySelector(sel) {
    const r = queryAll(documentStub, sel);
    return r.length ? r[0] : null;
  },
  querySelectorAll(sel) {
    return queryAll(documentStub, sel);
  },
  createElement(tag) {
    return makeEl(tag);
  },
};

const windowListeners = {};
const windowStub = {
  location: { hostname: "localhost" },
  fetch: realFetch,
  addEventListener(type, fn) {
    (windowListeners[type] = windowListeners[type] || []).push(fn);
  },
  postMessage(data) {
    (windowListeners["message"] || []).forEach((fn) =>
      fn({ data, source: windowStub })
    );
  },
};

// --- chrome, MutationObserver, XHR, WebSocket stubs --------------------
const chromeListeners = [];
global.chrome = {
  runtime: {
    onMessage: {
      addListener(fn) {
        chromeListeners.push(fn);
      },
    },
  },
};

const moInstances = [];
class FakeMutationObserver {
  constructor(cb) {
    this.cb = cb;
    moInstances.push(this);
  }
  observe() {}
  __fire(addedNodes) {
    this.cb([{ addedNodes }]);
  }
}

class FakeXHR {
  constructor() {
    this._listeners = {};
    this.responseText = "";
    this.response = "";
  }
  open() {}
  addEventListener(type, fn) {
    (this._listeners[type] = this._listeners[type] || []).push(fn);
  }
  send() {
    FakeXHR.instances.push(this);
  }
  __respond(text) {
    this.responseText = text;
    this.response = text;
    (this._listeners["load"] || []).forEach((fn) => fn());
  }
}
FakeXHR.instances = [];

class FakeWS {
  constructor(url) {
    this.url = url;
    this._listeners = {};
    FakeWS.instances.push(this);
  }
  addEventListener(type, fn) {
    (this._listeners[type] = this._listeners[type] || []).push(fn);
  }
  __message(data) {
    (this._listeners["message"] || []).forEach((fn) => fn({ data }));
  }
}
FakeWS.instances = [];
FakeWS.CONNECTING = 0;
FakeWS.OPEN = 1;
FakeWS.CLOSING = 2;
FakeWS.CLOSED = 3;
windowStub.WebSocket = FakeWS;

global.window = windowStub;
global.document = documentStub;
global.MutationObserver = FakeMutationObserver;
global.XMLHttpRequest = FakeXHR;
global.console = console;

// --- the demo page, as the fake DOM sees it -----------------------------
function addRow(sender, text, isReply) {
  const attrs = { "data-scribe-message": "", "data-sender": sender, "data-text": text };
  if (isReply) attrs["data-reply"] = "true";
  const row = makeEl("div", attrs);
  row.textContent = text;
  body.appendChild(row);
  return row;
}
addRow("Mara", "Hi Theo — are we still on for coffee tomorrow?");
addRow("Theo", "Yes! Meet Tuesday at 3 at the Harbour Café?", true);

const composer = makeEl("textarea", {
  "data-scribe-input": "",
  "data-scribe-self": "Mara",
});
composer.value = "";
body.appendChild(composer);
const sendBtn = makeEl("button", { "data-scribe-send": "" });
body.appendChild(sendBtn);

// --- load the real bundles, in injection order -------------------------
eval(fs.readFileSync(path.join(EXT, "content", "devsnitcher-redaction.js"), "utf8"));
eval(fs.readFileSync(path.join(EXT, "content", "page-bus.js"), "utf8"));
// observe.js calls bare fetch(): in a browser that IS window.fetch
// (now wrapped by page-bus); route the global the same way.
global.fetch = (...args) => windowStub.fetch(...args);
eval(fs.readFileSync(path.join(EXT, "content", "observe.js"), "utf8"));

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const PAYLOAD_KEYS = [
  "capture",
  "endpoint",
  "kind",
  "observer",
  "sender",
  "source",
  "text",
  "when",
  "when_source",
];

function checkPayload(post, want) {
  check(
    JSON.stringify(Object.keys(post).sort()) === JSON.stringify(PAYLOAD_KEYS),
    "payload keys must be exactly " + PAYLOAD_KEYS.join(",") + ", got " +
      JSON.stringify(Object.keys(post).sort())
  );
  for (const [k, v] of Object.entries(want)) {
    check(post[k] === v, `payload ${k} must be ${JSON.stringify(v)}, got ${JSON.stringify(post[k])}`);
  }
}

async function main() {
  // 1. The initial DOM scan files the two rows on screen (capture "dom").
  check(posts.length === 2, `initial scan must file 2 DOM rows, got ${posts.length}`);
  check(posts[0].capture === "dom" && posts[0].sender === "Mara", "first row is a dom capture from Mara");
  check(posts[1].capture === "dom" && posts[1].kind === "reply", "second row is a dom reply");
  check(posts[0].source === "demo", "source is demo on localhost");

  // 2. Typed input: Enter in the composer captures what was typed,
  //    redacted, with the exact bridge payload shape.
  composer.value = "Meet Tuesday at 3? api_key: sk-live-12345";
  composer.dispatchEvent({ type: "keydown", key: "Enter", shiftKey: false });
  check(posts.length === 3, `typed Enter must add 1 post, got ${posts.length}`);
  checkPayload(posts[2], {
    capture: "typed",
    sender: "Mara",
    text: "Meet Tuesday at 3? api_key: [REDACTED]",
    kind: "message",
    observer: "extension",
  });
  check(!posts.some((p) => p.text.includes("sk-live-12345")), "fake token must not appear in any post");

  // 3. Typed input via the send button (same capture path).
  composer.value = "I'll bring the slides.";
  sendBtn.dispatchEvent({ type: "click" });
  check(posts.length === 4, `send-button click must add 1 post, got ${posts.length}`);
  checkPayload(posts[3], { capture: "typed", sender: "Mara", text: "I'll bring the slides." });

  // 4. Event bus: the page fetches replies.json — the bus hook sees
  //    the reply in the fetch response and forwards it (capture "bus"),
  //    redacted before send. The fetch itself still returns the payload.
  const resp = await windowStub.fetch("replies.json");
  const data = await resp.json();
  check(data.replies.length === 1, "fetch must still return the replies payload untouched");
  await sleep(50);
  check(posts.length === 5, `bus fetch must add 1 post, got ${posts.length}`);
  checkPayload(posts[4], {
    capture: "bus",
    sender: "Theo",
    text: "Sounds good — see you at the Harbour Café. api_key: [REDACTED]",
    kind: "reply",
    when: "2026-11-05T14:07:00Z",
    when_source: "platform",
  });
  check(!posts.some((p) => p.text.includes("sk-live-99999")), "bus fake token must not appear in any post");

  // 5. Dedupe: the same reply arriving in the DOM afterwards files once.
  const dup = addRow("Theo", "Sounds good — see you at the Harbour Café. api_key: [REDACTED]", true);
  moInstances[0].__fire([dup]);
  check(posts.length === 5, `DOM re-sight of a bus reply must not add a post, got ${posts.length}`);

  // 6. Event bus via XHR: a chat-shaped XHR response is forwarded too.
  const xhr = new XMLHttpRequest();
  xhr.open("GET", "/api/chat/poll");
  xhr.send();
  xhr.__respond(
    JSON.stringify({
      messages: [
        { sender: "Theo", text: "The Saturday walk starts at the pier at ten.", reply: true },
      ],
    })
  );
  await sleep(20);
  check(posts.length === 6, `XHR bus reply must add 1 post, got ${posts.length}`);
  checkPayload(posts[5], {
    capture: "bus",
    sender: "Theo",
    text: "The Saturday walk starts at the pier at ten.",
    kind: "reply",
  });

  // 7. Event bus via WebSocket (best-effort): a chat-shaped text frame.
  const ws = new windowStub.WebSocket("wss://example.invalid/chat");
  ws.__message(
    JSON.stringify({ sender: "Theo", text: "Bring the reading-group slides.", reply: true })
  );
  await sleep(20);
  check(posts.length === 7, `WebSocket bus reply must add 1 post, got ${posts.length}`);
  checkPayload(posts[6], {
    capture: "bus",
    sender: "Theo",
    text: "Bring the reading-group slides.",
    kind: "reply",
  });

  // 8. A non-chat fetch response forwards nothing.
  const before = posts.length;
  await windowStub.fetch("replies.json").then((r) => r.text());
  await sleep(30);
  check(posts.length === before, "a second identical bus reply must dedupe, not re-file");

  console.log(
    `observer capture OK: ${posts.length} posts — ` +
      `${posts.filter((p) => p.capture === "dom").length} dom, ` +
      `${posts.filter((p) => p.capture === "typed").length} typed, ` +
      `${posts.filter((p) => p.capture === "bus").length} bus; redaction held on 2 fake tokens`
  );
}

main().catch((e) => {
  console.error("FAIL:", e && e.message ? e.message : e);
  process.exit(1);
});
