const GLYPHS = Object.freeze({ empty: "○", processing: "◐", populated: "●", verified: "✓", warning: "!" });

let initialized = false;
let lastDetail = null;
let observer = null;
let queued = false;

function toDate(value) {
  if (value === null || value === undefined || value === "") return null;
  if (typeof value?.toDate === "function") return value.toDate();
  if (typeof value?.seconds === "number") return new Date((value.seconds * 1000) + Math.floor((value.nanoseconds || 0) / 1e6));
  if (value instanceof Date) return Number.isNaN(value.getTime()) ? null : value;
  if (typeof value === "number") {
    const date = new Date(Math.abs(value) < 100000000000 ? value * 1000 : value);
    return Number.isNaN(date.getTime()) ? null : date;
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function firstDate(values) {
  for (const value of values) {
    const date = toDate(value);
    if (date) return date;
  }
  return null;
}

function monthKey(date) {
  if (!date) return null;
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

function eventDate(event) {
  return firstDate([
    event?.occurredAt,
    event?.startedAt,
    event?.startTime,
    event?.eventTime,
    event?.timestamp,
    event?.date,
    event?.endedAt,
    event?.endTime
  ]);
}

function artifactDate(artifact) {
  const metadata = artifact?.rawMetadata || artifact?.metadata || {};
  return firstDate([
    metadata.exifDateTimeOriginal,
    metadata.messageTimestamp,
    metadata.sentAt,
    metadata.capturedAt,
    metadata.sourceCreatedAt,
    metadata.sourceModifiedAt,
    metadata.dateCreated,
    metadata.dateModified,
    metadata.createdAt,
    metadata.modifiedAt,
    metadata.lastModified,
    artifact?.occurredAt,
    artifact?.startedAt,
    artifact?.startTime,
    artifact?.conversationStart,
    artifact?.firstMessageAt,
    artifact?.create_time,
    artifact?.createTime,
    artifact?.endedAt,
    artifact?.endTime,
    artifact?.conversationEnd,
    artifact?.lastMessageAt
  ]);
}

function recordId(record, prefix, index) {
  return String(record?.artifactId || record?.sourceId || record?.id || record?.conversationId || `${prefix}-${index}`);
}

function collect(detail) {
  const months = new Map();
  const global = new Set();
  const eventBacked = new Set();

  function add(key, id) {
    if (!key || !id) return;
    if (!months.has(key)) months.set(key, new Set());
    months.get(key).add(id);
    global.add(id);
  }

  (detail?.timelineEvents || []).forEach((event, index) => {
    const id = recordId(event, "event", index);
    const key = monthKey(eventDate(event));
    if (!key) return;
    add(key, id);
    eventBacked.add(id);
    if (event?.artifactId) eventBacked.add(String(event.artifactId));
    if (event?.sourceId) eventBacked.add(String(event.sourceId));
  });

  (detail?.artifacts || []).forEach((artifact, index) => {
    const id = recordId(artifact, "artifact", index);
    if (eventBacked.has(id)) return;
    const key = monthKey(artifactDate(artifact));
    if (!key) return;
    add(key, id);
  });

  return { months, global };
}

function labelFor(state) {
  if (state === "processing" || state === "populated") return "BUILDING";
  if (state === "verified") return "READY";
  return "PENDING";
}

function setText(element, text) {
  if (element && element.textContent !== text) element.textContent = text;
}

function setStatus(element, baseClass, state) {
  if (!element) return;
  const label = labelFor(state);
  element.className = `${baseClass} is-${label.toLowerCase()}`;
  setText(element, label);
}

function updateMonth(element, count, state) {
  if (!element) return;
  element.dataset.state = state;
  const glyph = element.querySelector(".tempus-state-glyph");
  if (glyph) {
    glyph.className = `tempus-state-glyph is-${state}`;
    setText(glyph, GLYPHS[state] || GLYPHS.empty);
  }
  setText(element.querySelector(".tempus-month-count"), `${count} evidence`);
  setStatus(element.querySelector(".tempus-month-status"), "tempus-month-status", state);
  element.querySelectorAll(".tempus-meta-status").forEach((status) => setStatus(status, "tempus-meta-status", state));
}

function updateYear(root, count, state) {
  const year = root.querySelector(".tempus-living-year");
  if (!year) return;
  year.dataset.state = state;
  setText(year.querySelector(":scope > .tempus-year-row .tempus-year-count"), `${count} evidence`);
  setStatus(year.querySelector(":scope > .tempus-year-row .tempus-year-status"), "tempus-year-status", state);
  year.querySelector(":scope > .tempus-meta")?.querySelectorAll(".tempus-meta-status")
    .forEach((status) => setStatus(status, "tempus-meta-status", state));
}

function apply() {
  queued = false;
  if (!lastDetail) return;
  const root = document.getElementById("tempus-explorer-root");
  if (!root || !root.querySelector(".tempus-living-month")) return;

  const { months, global } = collect(lastDetail);

  root.querySelectorAll(".tempus-living-month[data-month]").forEach((month) => {
    const count = months.get(month.dataset.month)?.size || 0;
    updateMonth(month, count, count > 0 ? "verified" : "empty");
  });

  updateYear(root, global.size, global.size > 0 ? "verified" : "empty");

  setText(
    root.querySelector(".tempus-living-status"),
    global.size > 0 ? "TEMPUS INDEXED FROM EXTRACTED EVIDENCE TIME" : "TEMPUS READY FOR EXTRACTED DATES"
  );

  const submessage = root.querySelector(".tempus-living-submessage");
  if (submessage && global.size > 0) submessage.remove();
}

function queueApply() {
  if (queued) return;
  queued = true;
  window.requestAnimationFrame(apply);
}

export function initTimelineLiveSync() {
  if (initialized) return;
  initialized = true;

  window.addEventListener("sherlock:chronos-state", (event) => {
    lastDetail = event.detail || {};
    queueApply();
  });

  document.getElementById("refresh-tempus-landing-btn")?.addEventListener("click", () => window.setTimeout(queueApply, 0));

  const root = document.getElementById("tempus-explorer-root");
  if (root) {
    observer = new MutationObserver(() => lastDetail && queueApply());
    observer.observe(root, { childList: true });
  }

  window.__sherlockTimelineLiveSync = {
    refresh: queueApply,
    destroy() {
      observer?.disconnect();
      observer = null;
      initialized = false;
    }
  };
}
