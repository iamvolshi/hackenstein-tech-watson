const crypto = require("crypto");

const RECOVERY_SCHEMA_VERSION = 1;
const MAX_RECOVERY_ITEMS_PER_SOURCE = 2000;
const RECOVERY_TYPES = [
  "document",
  "handoff",
  "architecture_note",
  "milestone_report",
  "plan",
  "application",
  "prompt",
  "decision",
  "code_or_configuration",
  "unclassified"
];

const TYPE_SIGNALS = [
  ["handoff", [/\bhandoff\b/i, /\bcurrent (?:status|baseline)\b/i, /\bnext steps?\b/i]],
  ["milestone_report", [/\bmilestone\b/i, /\bverification\b/i, /\bproduction validation\b/i]],
  ["architecture_note", [/\barchitecture\b/i, /\bdata model\b/i, /\bcanonical\b/i, /\bschema\b/i]],
  ["application", [/\bapplication\b/i, /\bcover letter\b/i, /\bcandidate\b/i, /\bresume\b/i]],
  ["plan", [/\bplan\b/i, /\bobjective\b/i, /\bsuccess criteria\b/i, /\bimplementation order\b/i]],
  ["decision", [/\bdecision\b/i, /\bdecided\b/i, /\baccepted\b/i, /\brejected\b/i, /\brationale\b/i]],
  ["prompt", [/\bprompt\b/i, /\byou are\b/i, /\binstructions?\b/i, /\breturn format\b/i]],
  ["code_or_configuration", [/```[\s\S]*```/, /\b(?:const|let|function|class|import|export)\b/, /^\s*[\w.-]+\s*[:=]\s*\S+/m]]
];

function sha256(value) {
  return crypto.createHash("sha256").update(String(value || ""), "utf8").digest("hex");
}

function normalizeRecoveryText(value) {
  return String(value || "")
    .replace(/\r\n?/g, "\n")
    .replace(/[ \t]+/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

function normalizedComparisonText(value) {
  return normalizeRecoveryText(value)
    .toLowerCase()
    .replace(/```[\w-]*\n?/g, "")
    .replace(/[^\p{L}\p{N}\s]/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function inferRecoveryType(text, title = "") {
  const sample = `${title}\n${text}`.slice(0, 24000);
  let winner = { type: "unclassified", score: 0, signals: [] };
  for (const [type, patterns] of TYPE_SIGNALS) {
    const signals = patterns.filter((pattern) => pattern.test(sample)).map((pattern) => pattern.source);
    if (signals.length > winner.score) winner = { type, score: signals.length, signals };
  }
  if (winner.score === 0 && (
    /^#{1,6}\s+\S+/m.test(sample) ||
    /(?:^|\n)(?:[-*] |\d+\. )\S+/m.test(sample) ||
    sample.length >= 800
  )) {
    return { type: "document", confidence: 0.62, signals: ["document_structure"] };
  }
  return {
    type: winner.type,
    confidence: winner.score >= 2 ? 0.9 : winner.score === 1 ? 0.72 : 0.35,
    signals: winner.signals
  };
}

function isDocumentLike(text) {
  const value = normalizeRecoveryText(text);
  if (value.length < 40) return false;
  const structuralSignals = [
    /^#{1,6}\s+\S+/m,
    /```[\s\S]*```/,
    /(?:^|\n)(?:[-*] |\d+\. )\S+/m,
    /\|\s*[-:]{3,}\s*\|/,
    /\b(?:goal|objective|current status|deliverables|success criteria|next steps|architecture|milestone)\b/i
  ];
  return structuralSignals.some((pattern) => pattern.test(value)) || value.length >= 1200;
}

function parseConversationMessages(content) {
  const value = String(content || "");
  const marker = /(?:^|\n\n)(user|assistant|system|tool):\s*/g;
  const matches = [...value.matchAll(marker)];
  if (!matches.length) return [];
  return matches.map((match, index) => {
    const start = match.index + match[0].length;
    const end = index + 1 < matches.length ? matches[index + 1].index : value.length;
    return { index, role: match[1], content: value.slice(start, end).trim() };
  }).filter((message) => message.content);
}

function inferOrigin(messages) {
  const roles = new Set(messages.map((message) => message.role));
  const joined = messages.map((message) => message.content).join("\n");
  const copySignal = /\b(?:pasted|copied|source material|verbatim|attached text|text below)\b/i.test(joined);
  if (copySignal && roles.has("user")) return { origin: "copied_source", confidence: 0.68 };
  if (roles.size > 1) return { origin: "mixed", confidence: 0.75 };
  if (roles.has("assistant")) return { origin: "assistant_generated", confidence: 0.9 };
  if (roles.has("user")) return { origin: "user_created", confidence: 0.72 };
  return { origin: "unknown", confidence: 0.3 };
}

function inferTitle(text, fallback) {
  const heading = normalizeRecoveryText(text).match(/^#{1,6}\s+(.+)$/m);
  if (heading) return heading[1].replace(/[*_`]/g, "").trim().slice(0, 200);
  const labeled = normalizeRecoveryText(text).match(/^(?:title|subject)\s*:\s*(.+)$/im);
  if (labeled) return labeled[1].trim().slice(0, 200);
  return String(fallback || "Recovered material").slice(0, 200);
}

function sortableDate(value) {
  if (!value) return "";
  if (typeof value.toDate === "function") return value.toDate().toISOString();
  const seconds = value._seconds ?? value.seconds;
  if (Number.isFinite(seconds)) return new Date(seconds * 1000).toISOString();
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? "" : parsed.toISOString();
}

function buildRecoveryItem({ artifact, messages, content, startIndex, endIndex }) {
  const normalized = normalizeRecoveryText(content);
  const classification = inferRecoveryType(normalized, artifact.title);
  const origin = inferOrigin(messages);
  const contentHash = sha256(normalized);
  const comparisonHash = sha256(normalizedComparisonText(normalized));
  const range = { start: startIndex, end: endIndex };
  const recoveryId = `recovery_${sha256(`${artifact.id}:${startIndex}:${endIndex}:${contentHash}`).slice(0, 24)}`;
  const title = inferTitle(normalized, artifact.title);
  const estimated = artifact.createdAt || null;
  const confidence = Math.min(classification.confidence, origin.confidence);
  return {
    recoveryId,
    schemaVersion: RECOVERY_SCHEMA_VERSION,
    sourceId: artifact.sourceId || null,
    sourceArtifactId: artifact.id,
    sourceConversationId: artifact.conversationId || null,
    sourceConversationTitle: artifact.title || null,
    sourceMessageRange: range,
    canonicalPath: `artifacts/${artifact.id}`,
    title,
    artifactType: classification.type,
    classification: {
      method: "deterministic_rules_v1",
      confidence: classification.confidence,
      signals: classification.signals.slice(0, 10),
      modelAssisted: false
    },
    origin: origin.origin,
    originConfidence: origin.confidence,
    projectId: artifact.projectId || null,
    estimatedCreatedAt: estimated,
    confidence,
    contentHash,
    comparisonHash,
    contentPreview: normalized.slice(0, 4000),
    charCount: normalized.length,
    exactDuplicateOf: null,
    duplicateGroupId: null,
    revisionGroupId: null,
    revisionIndex: 1,
    sortTitle: `${normalizedComparisonText(title).slice(0, 180)}|${recoveryId}`,
    sortCategory: `${classification.type}|${recoveryId}`,
    sortConfidence: `${String(Math.round(confidence * 10000)).padStart(5, "0")}|${recoveryId}`,
    sortEstimatedDate: `${sortableDate(estimated).slice(0, 30).padEnd(30, "0")}|${recoveryId}`
  };
}

function extractRecoverableItems(artifact, content) {
  if (!artifact?.id) return [];
  const normalized = normalizeRecoveryText(content);
  const hasNativeSource = artifact.type !== "conversation" && Boolean(
    (artifact.storagePath || artifact.sourceStoragePath) &&
    (artifact.archivePosition || artifact.originalFileName || artifact.fileName || artifact.title)
  );
  if (!normalized && !hasNativeSource) return [];
  if (artifact.type !== "conversation") {
    if (!hasNativeSource && !isDocumentLike(normalized) && !["document", "markdown", "code", "pdf", "source_document"].includes(artifact.type)) return [];
    const recoveryContent = normalized || artifact.title || artifact.originalFileName || artifact.fileName || "Recovered binary file";
    return [buildRecoveryItem({
      artifact,
      messages: [{ role: "user", content: recoveryContent }],
      content: recoveryContent,
      startIndex: 0,
      endIndex: 0
    })];
  }

  const messages = parseConversationMessages(normalized);
  const items = [];
  let active = null;
  for (const message of messages) {
    const documentLike = isDocumentLike(message.content);
    const continuation = active && (
      /^#{2,6}\s+/m.test(message.content) ||
      /^(?:continued|continuation|part \d+)\b/i.test(message.content) ||
      active.openFence
    );
    if (documentLike && (!active || !continuation)) {
      if (active) items.push(active);
      active = { messages: [message], startIndex: message.index, endIndex: message.index, openFence: false };
    } else if (active && (documentLike || continuation)) {
      active.messages.push(message);
      active.endIndex = message.index;
    } else if (active) {
      items.push(active);
      active = null;
    }
    if (active) {
      const fences = active.messages.map((item) => item.content).join("\n").match(/```/g);
      active.openFence = Boolean(fences && fences.length % 2 === 1);
    }
  }
  if (active) items.push(active);
  return items.slice(0, MAX_RECOVERY_ITEMS_PER_SOURCE).map((item) => buildRecoveryItem({
    artifact,
    messages: item.messages,
    content: item.messages.map((message) => message.content).join("\n\n"),
    startIndex: item.startIndex,
    endIndex: item.endIndex
  }));
}

function tokenSet(value) {
  return new Set(normalizedComparisonText(value).split(" ").filter((token) => token.length > 3).slice(0, 2000));
}

function jaccardSimilarity(a, b) {
  const left = tokenSet(a);
  const right = tokenSet(b);
  if (!left.size || !right.size) return 0;
  let intersection = 0;
  for (const token of left) if (right.has(token)) intersection++;
  return intersection / (left.size + right.size - intersection);
}

function groupRecoveryItems(items) {
  const sorted = [...items].sort((a, b) => (
    String(a.estimatedCreatedAt || "").localeCompare(String(b.estimatedCreatedAt || "")) ||
    a.recoveryId.localeCompare(b.recoveryId)
  ));
  const exact = new Map();
  const revisionGroups = [];

  for (const item of sorted) {
    const prior = exact.get(item.comparisonHash);
    if (prior) {
      item.exactDuplicateOf = prior.recoveryId;
      item.duplicateGroupId = prior.duplicateGroupId || `duplicate_${item.comparisonHash.slice(0, 20)}`;
      prior.duplicateGroupId = item.duplicateGroupId;
      continue;
    }
    exact.set(item.comparisonHash, item);
    const titleKey = normalizedComparisonText(item.title);
    let group = revisionGroups.find((candidate) => (
      candidate.artifactType === item.artifactType &&
      (candidate.titleKey === titleKey || jaccardSimilarity(candidate.seed.contentPreview, item.contentPreview) >= 0.72)
    ));
    if (!group) {
      group = { id: `revision_${sha256(`${item.artifactType}:${titleKey || item.comparisonHash}`).slice(0, 20)}`, artifactType: item.artifactType, titleKey, seed: item, items: [] };
      revisionGroups.push(group);
    }
    group.items.push(item);
  }

  for (const group of revisionGroups) {
    group.items.forEach((item, index) => {
      item.revisionGroupId = group.items.length > 1 ? group.id : null;
      item.revisionIndex = index + 1;
    });
  }
  return sorted;
}

function summarizeRecoveryItems(items) {
  const byType = Object.fromEntries(RECOVERY_TYPES.map((type) => [type, 0]));
  let exactDuplicates = 0;
  const revisionGroups = new Set();
  for (const item of items) {
    byType[item.artifactType] = (byType[item.artifactType] || 0) + 1;
    if (item.exactDuplicateOf) exactDuplicates++;
    if (item.revisionGroupId) revisionGroups.add(item.revisionGroupId);
  }
  return {
    schemaVersion: RECOVERY_SCHEMA_VERSION,
    total: items.length,
    byType,
    exactDuplicates,
    revisionGroups: revisionGroups.size,
    truncated: items.length >= MAX_RECOVERY_ITEMS_PER_SOURCE
  };
}

module.exports = {
  RECOVERY_SCHEMA_VERSION,
  MAX_RECOVERY_ITEMS_PER_SOURCE,
  RECOVERY_TYPES,
  normalizeRecoveryText,
  normalizedComparisonText,
  inferRecoveryType,
  isDocumentLike,
  parseConversationMessages,
  extractRecoverableItems,
  jaccardSimilarity,
  groupRecoveryItems,
  summarizeRecoveryItems
};
