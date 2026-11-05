const admin = require("firebase-admin");
const { onDocumentWritten } = require("firebase-functions/v2/firestore");
const logger = require("firebase-functions/logger");
const fs = require("fs");
const path = require("path");
const os = require("os");
const unzipper = require("unzipper");
const { discoverAllFiles } = require("./ingestion/fileDiscovery");
const { classifyFile } = require("./ingestion/fileClassifier");
const { computeContentChecksum, generateFileArtifactId, generateAssetArtifactId } = require("./ingestion/artifactIdentity");
const { extractPreview } = require("./ingestion/previewExtractor");
const {
  writeMixedArtifacts,
  buildFileArtifact,
  buildAssetArtifact,
  externalizeArtifactPayloads
} = require("./ingestion/artifactWriter");
const { classifyEvidenceClass } = require("./ingestion/evidenceClassifier");
const { identifyFile } = require("./ingestion/fileSignature");
const { prepareTextPayload } = require("./ingestion/artifactPayload");
const { rebuildRecoveryInventory } = require("./ingestion/recoveryInventory");
const {
  allocateTranscriptFileName,
  getConversationSpan,
  formatTranscript,
  normalizeTimestamp,
  buildRecoveryActivityEvent,
} = require("./ingestion/recoveredFile");
const { appendIngestionEvent, appendIngestionEvents } = require("./ingestionEventWriter");

const BUCKET_NAME = process.env.FIREBASE_STORAGE_BUCKET
  || process.env.STORAGE_BUCKET
  || (process.env.GCLOUD_PROJECT ? `${process.env.GCLOUD_PROJECT}.firebasestorage.app` : undefined);

admin.initializeApp(BUCKET_NAME ? { storageBucket: BUCKET_NAME } : undefined);

const db = admin.firestore();
const bucket = admin.storage().bucket(BUCKET_NAME);
const { FieldValue } = require("firebase-admin/firestore");

const MAX_CONVERSATIONS_ENTRY_BYTES = 200 * 1024 * 1024;
const MAX_ARCHIVE_SIZE_BYTES = 1024 * 1024 * 1024;
const ARCHIVE_MIME_PREFIXES = ["application/zip", "application/x-zip", "application/x-compressed"];

function normalizeText(value) {
  return String(value || "").trim();
}

function stableStringify(value) {
  if (value === null || value === undefined) return "null";
  if (typeof value === "string") return JSON.stringify(value);
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  if (Array.isArray(value)) return `[${value.map(stableStringify).join(",")}]`;
  const keys = Object.keys(value).sort();
  return `{${keys.map((k) => `${JSON.stringify(k)}:${stableStringify(value[k])}`).join(",")}}`;
}

function checksumArtifact(obj) {
  const json = stableStringify(obj);
  let hash = 0;
  for (let i = 0; i < json.length; i++) {
    const chr = json.charCodeAt(i);
    hash = ((hash << 5) - hash + chr) | 0;
  }
  return (hash >>> 0).toString(16).padStart(8, "0");
}

function truncatePreview(text, maxLen = 500) {
  if (!text || text.length <= maxLen) return text || "";
  return text.substring(0, maxLen) + "...";
}

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function mapWithConcurrency(items, concurrency, mapper) {
  const results = new Array(items.length);
  let cursor = 0;
  async function worker() {
    while (true) {
      const index = cursor++;
      if (index >= items.length) return;
      results[index] = await mapper(items[index], index);
    }
  }
  await Promise.all(Array.from({ length: Math.min(concurrency, items.length) }, () => worker()));
  return results;
}

async function downloadFileFromStorage(storagePath, expectedSize) {
  const file = bucket.file(storagePath);

  const maxAttempts = 5;
  const baseDelay = 1000;

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const [meta] = await file.getMetadata().catch(() => [null]);
    if (!meta) {
      if (attempt === maxAttempts) {
        throw new Error(`File not found in storage after ${maxAttempts} attempts: ${storagePath}`);
      }
      await delay(baseDelay * attempt);
      continue;
    }

    const remoteSize = Number(meta.size);

    if (expectedSize != null && remoteSize < expectedSize) {
      if (attempt === maxAttempts) {
        throw new Error(
          `File incomplete after ${maxAttempts} attempts: ${remoteSize} of ${expectedSize} bytes in storage: ${storagePath}`
        );
      }
      await delay(baseDelay * attempt);
      continue;
    }

    const [buffer] = await file.download();
    return { buffer, storageMeta: meta };
  }
}

function extractText(buffer, fileName) {
  const content = buffer.toString("utf-8");
  const ext = (fileName || "").toLowerCase().split(".").pop();

  if (ext === "json") {
    const parsed = JSON.parse(content);
    return JSON.stringify(parsed, null, 2);
  }

  return content;
}

async function writeTimelineEvent({
  uid,
  projectId,
  sourceId,
  title,
  occurredAt = null,
  startedAt = null,
  endedAt = null,
  durationMs = null,
  artifactId = null,
  eventType = null,
  containerCollection = "projects"
}) {
  const event = {
    sourceId,
    title,
    timestampMarker: FieldValue.serverTimestamp()
  };
  if (occurredAt) event.occurredAt = occurredAt;
  if (startedAt) event.startedAt = startedAt;
  if (endedAt) event.endedAt = endedAt;
  if (durationMs != null) event.durationMs = durationMs;
  if (artifactId) event.artifactId = artifactId;
  if (eventType) event.eventType = eventType;

  await db
    .collection("users")
    .doc(uid)
    .collection(containerCollection)
    .doc(projectId)
    .collection("timelineEvents")
    .add(event);
}

async function extractTimelineEvents(content, sourceId, uid, projectId, containerCollection = "projects") {
  const lines = content.split("\n");
  const events = [];
  const MAX_EVENTS = 50;
  const CONTEXT_LIMIT = 100;

  const datePattern = /\b(\d{4}-\d{2}-\d{2}|\d{2}\/\d{2}\/\d{4})\b/g;
  const keywordPattern = /\b(Meeting|Task|Deadline|Project)\b/gi;

  for (let i = 0; i < lines.length && events.length < MAX_EVENTS; i++) {
    const line = lines[i].trim();
    if (!line) continue;

    const matchedKeywords = new Set();

    let dateMatch;
    while ((dateMatch = datePattern.exec(line)) !== null && events.length < MAX_EVENTS) {
      const raw = dateMatch[0];
      const ctx = line.length > CONTEXT_LIMIT ? line.substring(0, CONTEXT_LIMIT - 3) + "..." : line;

      let occurredAt;
      if (raw.includes("-")) {
        const [y, m, d] = raw.split("-").map(Number);
        occurredAt = new Date(Date.UTC(y, m - 1, d));
      } else {
        const [m, d, y] = raw.split("/").map(Number);
        occurredAt = new Date(Date.UTC(y, m - 1, d));
      }

      events.push({
        sourceId,
        title: `Date found: ${raw} — ${ctx}`,
        occurredAt
      });
    }

    let kwMatch;
    while ((kwMatch = keywordPattern.exec(line)) !== null && events.length < MAX_EVENTS) {
      const word = kwMatch[0];
      const lower = word.toLowerCase();
      if (matchedKeywords.has(lower)) continue;
      matchedKeywords.add(lower);

      const ctx = line.length > CONTEXT_LIMIT ? line.substring(0, CONTEXT_LIMIT - 3) + "..." : line;
      events.push({
        sourceId,
        title: `${word} referenced — ${ctx}`,
        occurredAt: FieldValue.serverTimestamp()
      });
    }
  }

  if (events.length === 0) return;

  const batch = db.batch();
  const timelineRef = db
    .collection("users")
    .doc(uid)
    .collection(containerCollection)
    .doc(projectId)
    .collection("timelineEvents");

  for (const evt of events) {
    const ref = timelineRef.doc();
    batch.set(ref, evt);
  }

  await batch.commit();

  await updateTemporalSummaries(events, uid, projectId, containerCollection);
}

function pad(n) {
  return String(n).padStart(2, "0");
}

function getISOWeek(date) {
  const d = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
  const dayNum = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() + 4 - dayNum);
  const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
  return Math.ceil((((d - yearStart) / 86400000) + 1) / 7);
}

function getISOWeekYear(date) {
  const d = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
  const dayNum = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() + 4 - dayNum);
  return d.getUTCFullYear();
}

function getDateKeys(date) {
  const y = date.getFullYear();
  const m = pad(date.getMonth() + 1);
  const d = pad(date.getDate());
  return {
    day: `${y}-${m}-${d}`,
    week: `${getISOWeekYear(date)}-W${pad(getISOWeek(date))}`,
    month: `${y}-${m}`,
    year: String(y)
  };
}

async function updateTemporalSummaries(events, uid, projectId, containerCollection = "projects") {
  if (events.length === 0) return;

  const tiers = ["day", "week", "month", "year"];
  const agg = {};

  for (const event of events) {
    const date = event.occurredAt instanceof Date ? event.occurredAt : new Date();
    const keys = getDateKeys(date);
    const titleWords = event.title.split(/\s+/).filter(Boolean).length;

    for (const tier of tiers) {
      const docId = `${tier}_${keys[tier]}`;
      if (!agg[docId]) {
        agg[docId] = {
          tier,
          dateKey: keys[tier],
          eventCount: 0,
          wordCount: 0,
          summaries: []
        };
      }
      agg[docId].eventCount += 1;
      agg[docId].wordCount += titleWords;
      agg[docId].summaries.push({ title: event.title, sourceId: event.sourceId });
    }
  }

  const temporalBase = db
    .collection("users")
    .doc(uid)
    .collection(containerCollection)
    .doc(projectId)
    .collection("temporalSummaries");

  const batch = db.batch();

  for (const [docId, data] of Object.entries(agg)) {
    const ref = temporalBase.doc(docId);
    batch.set(ref, {
      tier: data.tier,
      dateKey: data.dateKey,
      eventCount: FieldValue.increment(data.eventCount),
      wordCount: FieldValue.increment(data.wordCount),
      summaries: FieldValue.arrayUnion(...data.summaries)
    }, { merge: true });
  }

  await batch.commit();
}

const MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const DAY_NAMES = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

function formatChronologyBucketId(date) {
  const year = date.getFullYear();
  const month = MONTH_NAMES[date.getMonth()];
  const dayOfMonth = date.getDate();
  const firstDayOfMonth = new Date(date.getFullYear(), date.getMonth(), 1).getDay();
  const weekInMonth = Math.ceil((dayOfMonth + firstDayOfMonth) / 7);
  const week = `W${weekInMonth}`;
  const dayName = DAY_NAMES[date.getDay()];
  const hour = `H${String(date.getHours()).padStart(2, "0")}`;
  return `${year}_${month}_${week}_${dayName}_${hour}`;
}

async function updateChronologyBuckets(content, sourceId, uid, projectId, containerCollection = "projects") {
  const now = new Date();
  const bucketId = formatChronologyBucketId(now);
  const ref = db
    .collection("users")
    .doc(uid)
    .collection(containerCollection)
    .doc(projectId)
    .collection("chronology_buckets")
    .doc(bucketId);

  const wordCount = content.split(/\s+/).filter(Boolean).length;
  const lineCount = content.split("\n").length;

  await ref.set({
    artifactIds: FieldValue.arrayUnion(sourceId),
    sourceCount: FieldValue.increment(1),
    totalWords: FieldValue.increment(wordCount),
    totalLines: FieldValue.increment(lineCount),
    updatedAt: FieldValue.serverTimestamp()
  }, { merge: true });
}

function extractMessagesFromMapping(mapping, maxMessages = Number.POSITIVE_INFINITY) {
  if (!mapping || typeof mapping !== "object") return [];
  const messageLimit = Number.isFinite(maxMessages) ? maxMessages : Number.POSITIVE_INFINITY;

  // Build children arrays from parent references
  // ChatGPT exports may use children:false for leaf nodes instead of children:[]
  for (const [nodeId, node] of Object.entries(mapping)) {
    if (!Array.isArray(node.children)) node.children = [];
    if (node.parent && mapping[node.parent]) {
      const parent = mapping[node.parent];
      if (!Array.isArray(parent.children)) parent.children = [];
      if (!parent.children.includes(nodeId)) parent.children.push(nodeId);
    }
  }

  const entries = Object.entries(mapping);
  const rootEntry = entries.find(([, node]) => node.parent === null);
  if (!rootEntry) return [];

  const messages = [];
  const visited = new Set();
  const stack = [rootEntry[0]];

  while (stack.length > 0 && messages.length < messageLimit) {
    const nodeId = stack.pop();
    if (visited.has(nodeId)) continue;
    visited.add(nodeId);

    const node = mapping[nodeId];
    if (!node) continue;

    if (node.message && node.message.author && node.message.content) {
      const role = node.message.author.role;
      const parts = node.message.content.parts;
      const content = Array.isArray(parts) ? parts.join(" ") : (typeof parts === "string" ? parts : "");
      const timestamp = node.message.create_time;

      if (role && content.trim()) {
        messages.push({ role, content: content.trim(), timestamp });
      }
    }

    if (Array.isArray(node.children)) {
      for (let i = node.children.length - 1; i >= 0; i--) {
        if (!visited.has(node.children[i])) {
          stack.push(node.children[i]);
        }
      }
    }
  }

  return messages;
}

function buildConversationArtifact({
  conv,
  index,
  messages,
  uid,
  projectId,
  sourceId,
  caseId,
  sourceFileName,
  sourceStoragePath,
  usedTranscriptNames = null
}) {
  const title = (conv.title || "Untitled").substring(0, 200);
  const conversationId = conv.id || conv.conversation_id || null;
  const span = getConversationSpan({ conversation: conv, messages });
  const fileName = allocateTranscriptFileName({ title, index, usedNames: usedTranscriptNames });
  const messageTexts = messages.map((m) => `${m.role}: ${m.content}`).join("\n\n");
  const transcriptText = formatTranscript({
    title,
    messages,
    startedAt: span.startedAt,
    endedAt: span.endedAt,
  });
  const charCount = messageTexts.length;
  const preview = truncatePreview(messages.length > 0 ? `User: ${messages[0].content}` : messageTexts, 500);
  const checksumInput = {
    title,
    conversationId,
    messageCount: messages.length,
    messageTexts,
    startedAt: span.startedAt,
    endedAt: span.endedAt,
  };
  const artifact = {
    id: `${sourceId}_conversation_${index}`,
    sourceId,
    uid,
    projectId,
    caseId: caseId || null,
    type: "conversation",
    provider: "chatgpt",
    conversationIndex: index,
    conversationId,
    title,
    displayName: fileName,
    fileName,
    originalFileName: null,
    extension: "txt",
    mimeType: "text/plain; charset=utf-8",
    createdAt: span.startedAt,
    updatedAt: span.endedAt,
    occurredAt: span.startedAt,
    startedAt: span.startedAt,
    endedAt: span.endedAt,
    durationMs: span.durationMs,
    messageCount: messages.length,
    charCount,
    preview,
    extractedContent: messageTexts,
    _recoveredText: transcriptText,
    checksum: checksumArtifact(checksumInput),
    storagePath: null,
    archivePosition: "conversations.json",
    sourceFileName: sourceFileName || null,
    sourceStoragePath: sourceStoragePath || null,
    recovery: {
      status: "pending",
      sourceLabel: `conversation_${String(index + 1).padStart(4, "0")}`,
      outputFileName: fileName,
      renamed: true,
    },
  };
  artifact.evidenceClass = classifyEvidenceClass(artifact).evidenceClass;
  return artifact;
}

async function writeArtifactRecords({ uid, projectId, sourceId, artifacts, jobId = null, containerCollection = "projects", artifactIdFor = null }) {
  const batchSize = 36;
  const artifactsRef = db
    .collection("users")
    .doc(uid)
    .collection(containerCollection)
    .doc(projectId)
    .collection("artifacts");
  const now = FieldValue.serverTimestamp();

  for (let i = 0; i < artifacts.length; i += batchSize) {
    const batch = db.batch();
    const slice = artifacts.slice(i, i + batchSize);
    const prepared = await mapWithConcurrency(slice, 12, async (art) => {
      const artifactId = artifactIdFor ? artifactIdFor(art) : `${sourceId}_conversation_${art.conversationIndex}`;
      const artifact = await externalizeArtifactPayloads({ artifact: { ...art, id: artifactId }, bucket, uid, projectId, artifactId });
      return { artifactId, artifact, activity: buildRecoveryActivityEvent(artifact) };
    });
    const activityEvents = [];
    for (const { artifactId, artifact, activity } of prepared) {
      if (activity) activityEvents.push(activity);
      batch.set(artifactsRef.doc(artifactId), {
        ...artifact,
        importedAt: now,
        updatedAt: now
      }, { merge: true });
    }
    await batch.commit();
    if (jobId && activityEvents.length) {
      await appendIngestionEvents({ jobId, caseId: projectId, source: "worker", sequenceBase: i, events: activityEvents });
    }
  }
}

const MAX_CHAT_MESSAGES = 50000;

function isChatExportPayload(parsed) {
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return false;
  const format = String(parsed.export_format || parsed.format || "");
  if (format === "conversations.v1") {
    return Array.isArray(parsed.conversations);
  }
  if (!Array.isArray(parsed.conversations) || parsed.conversations.length === 0) return false;
  return parsed.conversations.some(
    (conv) => conv && typeof conv === "object" && (Array.isArray(conv.messages) || conv.mapping)
  );
}

function extractMessagesFromConversationsV1(conversation) {
  if (!conversation || typeof conversation !== "object") return [];
  const rawMessages = Array.isArray(conversation.messages) ? conversation.messages : [];
  const messages = [];

  for (const raw of rawMessages) {
    if (!raw || typeof raw !== "object") continue;

    const content = Array.isArray(raw.content)
      ? raw.content
        .map((part) => {
          if (typeof part === "string") return part;
          if (part && typeof part === "object" && typeof part.text === "string") return part.text;
          return "";
        })
        .filter(Boolean)
        .join(" ")
      : (typeof raw.content === "string" ? raw.content : "");

    const role = (typeof raw.role === "string" && raw.role.trim())
      ? raw.role.trim()
      : (raw.author && typeof raw.author.role === "string" && raw.author.role.trim())
        ? raw.author.role.trim()
        : (typeof raw.sender === "string" && raw.sender.trim())
          ? raw.sender.trim()
          : "unknown";

    if (!content.trim()) continue;

    messages.push({
      id: raw.id || raw.message_id || null,
      role,
      content: content.trim(),
      timestamp: raw.timestamp != null
        ? raw.timestamp
        : raw.create_time != null
          ? raw.create_time
          : raw.created_at != null
            ? raw.created_at
            : raw.update_time != null
              ? raw.update_time
              : raw.updated_at != null
                ? raw.updated_at
                : null
    });
  }

  return messages;
}

function extractConversationMessages(conv) {
  if (!conv || typeof conv !== "object") return [];
  if (Array.isArray(conv.messages)) return extractMessagesFromConversationsV1(conv);
  if (conv.mapping) return extractMessagesFromMapping(conv.mapping);
  return [];
}

function buildConversationV1Artifact({
  conv,
  index,
  messages,
  uid,
  projectId,
  sourceId,
  caseId,
  sourceFileName,
  sourceStoragePath,
  usedTranscriptNames = null
}) {
  const title = (conv.title || "Untitled").substring(0, 200);
  const conversationId = conv.id || conv.conversation_id || null;
  const span = getConversationSpan({ conversation: conv, messages });
  const fileName = allocateTranscriptFileName({ title, index, usedNames: usedTranscriptNames });
  const messageTexts = messages.map((m) => `${m.role}: ${m.content}`).join("\n\n");
  const transcriptText = formatTranscript({
    title,
    messages,
    startedAt: span.startedAt,
    endedAt: span.endedAt,
  });

  const artifact = {
    id: `${sourceId}_conversation_${index}`,
    sourceId,
    uid,
    projectId,
    caseId: caseId || null,
    type: "conversation",
    provider: "conversations.v1",
    conversationIndex: index,
    conversationId,
    title,
    displayName: fileName,
    fileName,
    originalFileName: null,
    extension: "txt",
    mimeType: "text/plain; charset=utf-8",
    createdAt: span.startedAt,
    updatedAt: span.endedAt,
    occurredAt: span.startedAt,
    startedAt: span.startedAt,
    endedAt: span.endedAt,
    durationMs: span.durationMs,
    messageCount: messages.length,
    charCount: messageTexts.length,
    preview: truncatePreview(messages.length > 0 ? `User: ${messages[0].content}` : messageTexts, 500),
    extractedContent: messageTexts,
    _recoveredText: transcriptText,
    checksum: checksumArtifact({
      title,
      conversationId,
      messageCount: messages.length,
      messageTexts,
      startedAt: span.startedAt,
      endedAt: span.endedAt,
    }),
    storagePath: null,
    archivePosition: "conversations.v1",
    sourceFileName: sourceFileName || null,
    sourceStoragePath: sourceStoragePath || null,
    recovery: {
      status: "pending",
      sourceLabel: `conversation_${String(index + 1).padStart(4, "0")}`,
      outputFileName: fileName,
      renamed: true,
    },
  };
  artifact.evidenceClass = classifyEvidenceClass(artifact).evidenceClass;
  return artifact;
}

function buildMessageArtifact({
  message,
  messageIndex,
  conversationIndex,
  uid,
  projectId,
  sourceId,
  caseId,
  conversationId,
  sourceFileName,
  sourceStoragePath
}) {
  const date = normalizeTimestamp(message.timestamp);
  const timestamp = date && Number.isFinite(date.getTime()) ? date.toISOString() : null;
  const text = message.content;

  const artifact = {
    id: `${sourceId}_conversation_${conversationIndex}_message_${messageIndex}`,
    sourceId,
    uid,
    projectId,
    caseId: caseId || null,
    type: "message",
    provider: "conversations.v1",
    conversationIndex,
    conversationId: conversationId || null,
    messageId: message.id || null,
    title: `${message.role}: ${truncatePreview(text, 80)}`,
    displayName: `message_${String(messageIndex + 1).padStart(4, "0")}.txt`,
    fileName: `message_${String(messageIndex + 1).padStart(4, "0")}.txt`,
    originalFileName: null,
    extension: "txt",
    mimeType: "text/plain; charset=utf-8",
    createdAt: timestamp,
    updatedAt: timestamp,
    occurredAt: timestamp,
    timestamp,
    role: message.role,
    author: message.role,
    text,
    messageCount: 1,
    charCount: text.length,
    preview: truncatePreview(text, 500),
    extractedContent: text,
    checksum: checksumArtifact({ role: message.role, text, timestamp }),
    storagePath: null,
    archivePosition: "conversations.v1",
    sourceFileName: sourceFileName || null,
    sourceStoragePath: sourceStoragePath || null,
  };
  artifact.evidenceClass = classifyEvidenceClass(artifact).evidenceClass;
  return artifact;
}

async function writeMessageTimelineEvents({ events, uid, projectId, containerCollection = "projects" }) {
  if (!events.length) return;

  const batchSize = 500;
  const timelineRef = db
    .collection("users")
    .doc(uid)
    .collection(containerCollection)
    .doc(projectId)
    .collection("timelineEvents");

  for (let i = 0; i < events.length; i += batchSize) {
    const batch = db.batch();
    const slice = events.slice(i, i + batchSize);
    for (const evt of slice) {
      const doc = {
        sourceId: evt.sourceId,
        artifactId: evt.artifactId,
        conversationId: evt.conversationId,
        messageId: evt.messageId,
        eventType: evt.eventType || "message",
        evidenceType: evt.evidenceType || "message",
        title: evt.title,
        occurredAt: evt.occurredAt,
        timestamp: evt.timestamp,
        year: evt.year,
        month: evt.month,
        day: evt.day,
        timestampMarker: FieldValue.serverTimestamp()
      };
      for (const key of Object.keys(doc)) {
        if (doc[key] === undefined) delete doc[key];
      }
      batch.set(timelineRef.doc(), doc);
    }
    await batch.commit();
  }
}

async function processChatExportFile({
  uid,
  projectId,
  sourceId,
  jobId,
  jobRef,
  sourceData,
  jobData,
  storagePath,
  parsed,
  fileName,
  rawContent,
  containerCollection = "projects"
}) {
  const conversations = Array.isArray(parsed.conversations) ? parsed.conversations : [];
  const format = String(parsed.export_format || parsed.format || "chat_export");
  const usedTranscriptNames = new Set();
  const conversationArtifacts = [];
  const messageArtifacts = [];
  const messageEvents = [];
  const transcriptParts = [];
  const warnings = [];
  let totalMessages = 0;
  let materializedMessages = 0;
  let totalChars = 0;

  const convCount = conversations.length;

  await writeTimelineEvent({ uid, projectId, sourceId, title: "Content Parsed" });

  for (let i = 0; i < convCount; i++) {
    const conv = conversations[i];
    if (!conv || typeof conv !== "object") continue;

    const messages = extractConversationMessages(conv);
    totalMessages += messages.length;

    const conversationArtifact = buildConversationV1Artifact({
      conv,
      index: i,
      messages,
      uid,
      projectId,
      sourceId,
      caseId: sourceData.caseId || null,
      sourceFileName: fileName,
      sourceStoragePath: storagePath,
      usedTranscriptNames
    });
    conversationArtifacts.push(conversationArtifact);
    transcriptParts.push(conversationArtifact._recoveredText || "");
    totalChars += (conversationArtifact._recoveredText || "").length;

    const conversationId = conversationArtifact.conversationId;

    for (let m = 0; m < messages.length; m++) {
      if (materializedMessages >= MAX_CHAT_MESSAGES) {
        warnings.push({
          code: "MESSAGE_CAP_TRUNCATED",
          message: `Chat export exceeded the ${MAX_CHAT_MESSAGES} message materialization cap; remaining messages were not indexed as individual artifacts.`,
          limit: MAX_CHAT_MESSAGES
        });
        break;
      }
      materializedMessages++;

      const message = messages[m];
      const messageArtifact = buildMessageArtifact({
        message,
        messageIndex: m,
        conversationIndex: i,
        uid,
        projectId,
        sourceId,
        caseId: sourceData.caseId || null,
        conversationId,
        sourceFileName: fileName,
        sourceStoragePath: storagePath
      });
      messageArtifacts.push(messageArtifact);

      const date = normalizeTimestamp(message.timestamp);
      if (date && Number.isFinite(date.getTime())) {
        messageEvents.push({
          sourceId,
          artifactId: messageArtifact.id,
          conversationId: conversationId || null,
          messageId: message.id || null,
          eventType: "message",
          evidenceType: "message",
          title: `${message.role}: ${truncatePreview(message.content, 100)}`,
          occurredAt: date,
          timestamp: date.toISOString(),
          year: date.getFullYear(),
          month: String(date.getMonth() + 1).padStart(2, "0"),
          day: String(date.getDate()).padStart(2, "0")
        });
      }
    }
  }

  const transcriptContent = transcriptParts.join("\n---\n\n");
  const wordCount = transcriptContent.split(/\s+/).filter(Boolean).length;
  const lineCount = transcriptContent.split("\n").length;

  if (totalMessages === 0) {
    warnings.push({
      code: "ZERO_MESSAGES",
      message: `Chat export '${normalizeText(fileName || jobId)}' contained ${convCount} conversation(s) but no parseable messages.`,
      conversationCount: convCount,
      messageCount: 0
    });
  }

  await writeSourceArtifact({
    uid,
    projectId,
    sourceId,
    sourceData,
    jobData,
    storagePath,
    extractedContent: rawContent,
    messageCount: totalMessages,
    conversationCount: convCount
  });

  if (conversationArtifacts.length > 0) {
    await writeArtifactRecords({ uid, projectId, sourceId, artifacts: conversationArtifacts, jobId });
  }
  if (messageArtifacts.length > 0) {
    await writeArtifactRecords({
      uid, projectId, sourceId, artifacts: messageArtifacts, jobId,
      artifactIdFor: (art) => art.id
    });
  }

  await rebuildRecoveryInventory({ db, bucket, uid, projectId, sourceId });

  await writeMessageTimelineEvents({ events: messageEvents, uid, projectId });

  await updateChronologyBuckets(transcriptContent, sourceId, uid, projectId);

  await writeTimelineEvent({
    uid,
    projectId,
    sourceId,
    title: `Extraction complete for ${normalizeText(sourceData.fileName || jobId)}`
  });

  await jobRef.set({
    status: warnings.length > 0 ? "complete_with_warnings" : "complete",
    progressPercentage: 100,
    completedAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp(),
    error: { message: null, code: null },
    ...(warnings.length > 0 ? { warnings } : {})
  }, { merge: true });

  const extractionSummary = {
    sourceType: "chat_export",
    format,
    conversationCount: convCount,
    messageCount: totalMessages,
    charCount: totalChars,
    wordCount,
    lineCount,
    ...(warnings.length > 0
      ? { parserWarnings: warnings.map((w) => ({ code: w.code, message: w.message })) }
      : {})
  };

  await db
    .collection("users").doc(uid)
    .collection(containerCollection).doc(projectId)
    .collection("sources").doc(sourceId)
    .update({
      status: "text_extracted",
      textExtractedAt: FieldValue.serverTimestamp(),
      extractionSummary,
      updatedAt: FieldValue.serverTimestamp()
    });

  logger.info("Completed chat export extraction job.", {
    uid, projectId, jobId, sourceId, format,
    conversationCount: convCount, messageCount: totalMessages, warningCount: warnings.length
  });

  return { conversationCount: convCount, messageCount: totalMessages, warnings };
}

async function writeSourceArtifact({ uid, projectId, sourceId, sourceData, jobData, storagePath, extractedContent, messageCount = 0, conversationCount = null, containerCollection = "projects" }) {
  const artifactId = `${sourceId}_source`;
  const fileName = sourceData?.fileName || jobData.fileInfo?.name || jobData.fileName || sourceId;
  const artifact = await externalizeArtifactPayloads({
    artifact: {
      sourceId,
      uid,
      projectId,
      caseId: sourceData?.caseId || null,
      type: "source_document",
      provider: "source_ingestion",
      title: fileName,
      displayName: fileName,
      fileName,
      originalFileName: fileName,
      mimeType: sourceData?.mimeType || jobData.fileInfo?.type || null,
      sizeBytes: Number(sourceData?.size || jobData.fileInfo?.size || 0),
      createdAt: sourceData?.uploadedAt || null,
      messageCount,
      ...(conversationCount != null ? { conversationCount } : {}),
      charCount: extractedContent.length,
      preview: truncatePreview(extractedContent, 500),
      extractedContent,
      sourceFileName: fileName,
      sourceStoragePath: storagePath || sourceData?.storagePath || null,
      storagePath: storagePath || sourceData?.storagePath || null,
      checksum: computeContentChecksum(extractedContent),
      evidenceClass: "document"
    },
    bucket,
    uid,
    projectId,
    artifactId
  });

  await db.collection("users").doc(uid)
    .collection(containerCollection).doc(projectId)
    .collection("artifacts").doc(artifactId)
    .set({
      ...artifact,
      importedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });

  return artifactId;
}

async function processArchiveJob({ uid, projectId, sourceId, jobId, jobRef, sourceData, storagePath, jobData, fileSize, containerCollection = "projects" }) {
  if (fileSize > MAX_ARCHIVE_SIZE_BYTES) {
    await jobRef.set({
      status: "failed",
      updatedAt: FieldValue.serverTimestamp(),
      progressPercentage: 10,
      error: {
        code: "archive_too_large",
        message: `Archive too large for processing.`,
        fileSize,
        maxBytes: MAX_ARCHIVE_SIZE_BYTES
      }
    }, { merge: true });
    return;
  }

  let tempFilePath = null;

  try {
    const tempDir = os.tmpdir();
    const tempFileName = `sherlock_${jobId}_${Date.now()}.zip`;
    tempFilePath = path.join(tempDir, tempFileName);

    const file = bucket.file(storagePath);
    const [storageMeta] = await file.getMetadata().catch(() => [null]);

    await file.download({ destination: tempFilePath });

    await appendIngestionEvent({
      jobId, stage: "STORAGE", message: "Downloaded from protected storage",
      detail: `${(fileSize / 1024 / 1024).toFixed(1)} MB`,
      progress: 0.2, source: "worker", caseId: projectId
    });

    await jobRef.set({ progressPercentage: 20, updatedAt: FieldValue.serverTimestamp() }, { merge: true });

    const directory = await unzipper.Open.file(tempFilePath);

    await appendIngestionEvent({
      jobId, stage: "VERIFY", message: "Archive opened for inspection",
      detail: `${directory.files.length} entries`,
      progress: 0.3, source: "worker", caseId: projectId
    });

    await jobRef.set({ progressPercentage: 30, updatedAt: FieldValue.serverTimestamp() }, { merge: true });

    const baseName = "conversations.json";
    const splitPattern = /^conversations-\d+\.json$/;
    const entryName = (f) => f.path.endsWith("/" + baseName) ? baseName : (f.path.endsWith("/" + f.path.split("/").pop()) ? f.path.split("/").pop() : f.path);

    let entry = directory.files.find((f) => f.path === baseName || f.path.endsWith("/" + baseName));
    let conversations;

    if (entry) {
      if (entry.uncompressedSize > MAX_CONVERSATIONS_ENTRY_BYTES) {
        throw Object.assign(
          new Error(`conversations.json too large (${entry.uncompressedSize} bytes, max ${MAX_CONVERSATIONS_ENTRY_BYTES})`),
          { code: "conversations_too_large" }
        );
      }

      const chunks = [];
      await new Promise((resolve, reject) => {
        entry.stream()
          .on("data", (chunk) => chunks.push(chunk))
          .on("error", reject)
          .on("end", resolve);
      });

      const conversationsJson = Buffer.concat(chunks).toString("utf-8");
      conversations = JSON.parse(conversationsJson);
    } else {
      const splitEntries = directory.files
        .filter((f) => splitPattern.test(f.path.split("/").pop()))
        .sort((a, b) => a.path.localeCompare(b.path));

      if (splitEntries.length === 0) {
        const paths = directory.files.slice(0, 20).map((f) => f.path).join(", ");
        logger.warn("Archive contents (first 20 entries):", { paths });
        throw Object.assign(new Error("Archive does not contain conversations.json or conversations-*.json"), { code: "archive_missing_conversations" });
      }

      for (const se of splitEntries) {
        if (se.uncompressedSize > MAX_CONVERSATIONS_ENTRY_BYTES) {
          throw Object.assign(
            new Error(`${se.path.split("/").pop()} too large (${se.uncompressedSize} bytes, max ${MAX_CONVERSATIONS_ENTRY_BYTES})`),
            { code: "conversations_too_large" }
          );
        }
      }

      conversations = [];
      for (const se of splitEntries) {
        const chunks = [];
        await new Promise((resolve, reject) => {
          se.stream()
            .on("data", (chunk) => chunks.push(chunk))
            .on("error", reject)
            .on("end", resolve);
        });
        const json = Buffer.concat(chunks).toString("utf-8");
        const parsed = JSON.parse(json);
        if (Array.isArray(parsed)) {
          conversations.push(...parsed);
        }
      }
    }

    const convCountFound = Array.isArray(conversations) ? conversations.length : 0;

    await appendIngestionEvent({
      jobId, stage: "EXTRACT", message: "Archive expanded",
      detail: `${directory.files.length} files, ${convCountFound} conversations`,
      progress: 0.4, source: "worker", caseId: projectId
    });

    await jobRef.set({ progressPercentage: 40, updatedAt: FieldValue.serverTimestamp() }, { merge: true });

    if (!Array.isArray(conversations)) {
      throw Object.assign(new Error("conversations data is not an array"), { code: "conversations_invalid_format" });
    }

    await jobRef.set({ progressPercentage: 50, updatedAt: FieldValue.serverTimestamp() }, { merge: true });

    const allEvents = [];
    const contentParts = [];
    const artifacts = [];
    const usedTranscriptNames = new Set();
    let totalChars = 0;
    const convCount = conversations.length;
    const progressInterval = Math.max(1, Math.floor(convCount / 4));
    let nextProgressStep = 0;
    const progressSteps = [60, 70, 80, 90];
    let minCreateTime = null;
    let maxCreateTime = null;

    for (let i = 0; i < convCount; i++) {
      const conv = conversations[i];
      if (!conv || typeof conv !== "object") continue;

      const title = (conv.title || "Untitled").substring(0, 200);
      const createTimestamp = conv.create_time;
      if (createTimestamp != null) {
        if (minCreateTime == null || createTimestamp < minCreateTime) minCreateTime = createTimestamp;
        if (maxCreateTime == null || createTimestamp > maxCreateTime) maxCreateTime = createTimestamp;
      }

      const messages = extractMessagesFromMapping(conv.mapping);
      const artifact = buildConversationArtifact({
        conv, index: i, messages,
        uid, projectId, sourceId,
        caseId: sourceData.caseId || null,
        sourceFileName: sourceData.fileName || jobData.fileInfo?.name || null,
        sourceStoragePath: storagePath,
        usedTranscriptNames
      });
      artifacts.push(artifact);

      contentParts.push(artifact._recoveredText || "");
      totalChars += (artifact._recoveredText || "").length;

      const occurredAt = artifact.startedAt ? new Date(artifact.startedAt) : new Date();
      const endedAt = artifact.endedAt ? new Date(artifact.endedAt) : occurredAt;
      allEvents.push({
        title: `Chat: ${title}`,
        occurredAt,
        startedAt: occurredAt,
        endedAt,
        durationMs: artifact.durationMs,
        artifactId: artifact.id,
        eventType: "conversation",
        sourceId
      });

      const progressCheck = Math.floor(i / progressInterval);
      if (progressCheck > nextProgressStep && nextProgressStep < progressSteps.length) {
        await appendIngestionEvent({
          jobId, stage: "PARSE", message: `Processing conversations`,
          detail: `${Math.min((i + 1), convCount)} of ${convCount}`,
          progress: 0.5 + (progressSteps[nextProgressStep] - 50) / 100 * 0.4,
          source: "worker", caseId: projectId
        });
        await jobRef.set({
          progressPercentage: progressSteps[nextProgressStep],
          updatedAt: FieldValue.serverTimestamp()
        }, { merge: true });
        nextProgressStep++;
      }
    }

    const extractedContent = contentParts.join("\n---\n\n");

    await writeTimelineEvent({
      uid, projectId, sourceId,
      title: `Archive extracted: ${convCount} conversations`
    });

    const batchSize = 500;
    const timelineRef = db
      .collection("users")
      .doc(uid)
      .collection("projects")
      .doc(projectId)
      .collection("timelineEvents");

    for (let i = 0; i < allEvents.length; i += batchSize) {
      const batch = db.batch();
      const batchEvents = allEvents.slice(i, i + batchSize);
      for (const evt of batchEvents) {
        const ref = timelineRef.doc();
        batch.set(ref, {
          sourceId: evt.sourceId,
          artifactId: evt.artifactId,
          eventType: evt.eventType,
          title: evt.title,
          occurredAt: evt.occurredAt,
          startedAt: evt.startedAt,
          endedAt: evt.endedAt,
          durationMs: evt.durationMs,
          timestampMarker: FieldValue.serverTimestamp()
        });
      }
      await batch.commit();
    }

    await updateChronologyBuckets(extractedContent, sourceId, uid, projectId);

    if (artifacts.length > 0) {
      await appendIngestionEvent({
        jobId, stage: "CANONICAL", message: "Conversation artifacts created",
        detail: `${artifacts.length} artifacts`,
        progress: 0.7, source: "worker", caseId: projectId, fileCount: artifacts.length
      });
      await writeArtifactRecords({ uid, projectId, sourceId, artifacts, jobId });
    }

    // --- Mixed file artifact discovery ---
    const mixedFiles = discoverAllFiles({ directory, excludeBaseNames: ["conversations.json", "conversation_asset_file_names.json", "export_manifest.json"] });
    let mixedArtifacts = [];
    const mixedRecoveryWarnings = [];
    let assetMapping = null;
    let manifestFileMap = null;

    try {
      const assetMapEntry = directory.files.find(
        (f) => f.path === "conversation_asset_file_names.json" || f.path.endsWith("/conversation_asset_file_names.json")
      );
      if (assetMapEntry) {
        const assetMapBuf = await assetMapEntry.buffer();
        assetMapping = JSON.parse(assetMapBuf.toString("utf-8"));
      }
    } catch (e) {
      logger.warn("Could not parse conversation_asset_file_names.json", { error: e.message });
    }

    // Parse export_manifest.json for file MIME metadata
    try {
      const manifestEntry = directory.files.find(
        (f) => f.path === "export_manifest.json" || f.path.endsWith("/export_manifest.json")
      );
      if (manifestEntry) {
        const manifestBuf = await manifestEntry.buffer();
        const manifest = JSON.parse(manifestBuf.toString("utf-8"));
        // Build lookup: filename → MIME type
        if (manifest.files && Array.isArray(manifest.files)) {
          manifestFileMap = {};
          for (const f of manifest.files) {
            if (f.name || f.id) {
              manifestFileMap[f.name || f.id] = f.mime_type || f.mimeType || f.mime || null;
            }
          }
        }
      }
    } catch (e) {
      logger.warn("Could not parse export_manifest.json", { error: e.message });
    }

    const convIdToArtifactId = {};
    for (const art of artifacts) {
      if (art.conversationId) {
        convIdToArtifactId[art.conversationId] = art.id;
      }
    }

    for (const fileInfo of mixedFiles) {
      if (fileInfo.excluded) continue;

      let fileBuffer = null;
      if (fileInfo.entry && typeof fileInfo.entry.buffer === "function") {
        try {
          fileBuffer = await fileInfo.entry.buffer();
        } catch (e) {
          logger.warn("Could not read entry buffer for " + fileInfo.path, { error: e.message });
          mixedRecoveryWarnings.push({
            stage: "WARNING",
            message: "File recovery deferred",
            detail: fileInfo.path || fileInfo.fileName || "Unknown archive entry",
            fileName: fileInfo.fileName || null,
            metadata: {
              eventKind: "recovery_warning",
              sourceLabel: fileInfo.fileName || fileInfo.path || "Unknown archive entry",
              reason: "archive_entry_read_failed"
            }
          });
        }
      } else {
        mixedRecoveryWarnings.push({
          stage: "WARNING",
          message: "File recovery deferred",
          detail: fileInfo.path || fileInfo.fileName || "Unknown archive entry",
          fileName: fileInfo.fileName || null,
          metadata: {
            eventKind: "recovery_warning",
            sourceLabel: fileInfo.fileName || fileInfo.path || "Unknown archive entry",
            reason: "archive_entry_unavailable"
          }
        });
      }

      // ── Binary signature detection ──
      let detection = null;
      if (fileBuffer) {
        // Check manifest first (highest confidence)
        const manifestMime = manifestFileMap ? manifestFileMap[fileInfo.fileName] || manifestFileMap[fileInfo.path] : null;
        detection = identifyFile(fileBuffer, {
          extension: fileInfo.extension,
          mimeType: fileInfo.mimeType,
          mimeHint: manifestMime,
        });
      }

      // Override fileInfo with signature detection if confidence > filename fallback
      if (detection && detection.confidence > 0.3) {
        fileInfo.type = detection.detectedType;
        fileInfo.extension = detection.extension || fileInfo.extension;
        fileInfo.mimeType = detection.mimeType || fileInfo.mimeType;
        fileInfo.detector = detection.detector;
        fileInfo.detectionConfidence = detection.confidence;
      }

      const checksum = fileBuffer ? computeContentChecksum(fileBuffer) : computeContentChecksum(fileInfo.path);
      let preview = null;

      if (fileBuffer) {
        try {
          preview = await extractPreview({
            fileName: fileInfo.fileName,
            extension: fileInfo.extension,
            mimeType: fileInfo.mimeType,
            type: fileInfo.type,
            buffer: fileBuffer,
            metaHint: fileInfo.path,
          });
        } catch (e) {
          logger.warn("Preview extraction failed for " + fileInfo.path, { error: e.message });
          preview = { preview: "(preview unavailable)", charCount: 0, metadata: {} };
        }
      }

      const artifactId = generateFileArtifactId({ sourceId, relativePath: fileInfo.path, checksum });
      const fileArtifact = buildFileArtifact({
        fileInfo: { ...fileInfo, id: artifactId, type: fileInfo.type },
        preview,
        checksum,
        sourceId,
        caseId: sourceData.caseId || null,
        sourceFileName: sourceData.fileName || null,
        sourceStoragePath: storagePath || null,
        originalFileName: fileInfo.fileName,
      });

      // Try to link as attachment to a conversation
      let recoveredArtifact = fileArtifact;
      if (assetMapping && fileInfo.type !== "unknown") {
        const fileNameOnly = path.basename(fileInfo.path);
        for (const [convId, assets] of Object.entries(assetMapping)) {
          if (Array.isArray(assets) && (assets.includes(fileNameOnly) || assets.includes(fileInfo.path))) {
            const parentId = convIdToArtifactId[convId];
            if (parentId) {
              const assetId = generateAssetArtifactId({ sourceId, conversationIndex: convId, assetName: fileInfo.path });
              recoveredArtifact = buildAssetArtifact({
                assetInfo: { ...fileInfo, id: assetId, type: fileInfo.type, conversationId: convId },
                conversationArtifactId: parentId,
                preview,
                checksum,
                sourceId,
                caseId: sourceData.caseId || null,
                sourceFileName: sourceData.fileName || null,
                sourceStoragePath: storagePath || null,
                originalFileName: fileInfo.fileName,
              });
              break;
            }
          }
        }
      }

      if (fileBuffer) recoveredArtifact._recoveredBuffer = fileBuffer;
      mixedArtifacts.push(recoveredArtifact);
    }

    if (mixedArtifacts.length > 0) {
      await appendIngestionEvent({
        jobId, stage: "CANONICAL", message: "Mixed file artifacts created",
        detail: `${mixedArtifacts.length} artifacts`,
        progress: 0.8, source: "worker", caseId: projectId
      });
      await writeMixedArtifacts({ db, uid, projectId, sourceId, artifacts: mixedArtifacts, bucket, jobId });
    }
    if (mixedRecoveryWarnings.length > 0) {
      await appendIngestionEvents({
        jobId,
        caseId: projectId,
        source: "worker",
        sequenceBase: 2000000,
        events: mixedRecoveryWarnings
      });
    }

    // An archive with no conversation or mixed-file artifacts still needs one
    // canonical evidence record. Avoid an aggregate source artifact otherwise,
    // because it would duplicate the content already represented by child artifacts.
    if (artifacts.length === 0 && mixedArtifacts.length === 0) {
      await writeSourceArtifact({
        uid,
        projectId,
        sourceId,
        sourceData,
        jobData,
        storagePath,
        extractedContent
      });
    }

    await appendIngestionEvent({
      jobId, stage: "STORE", message: "Writing investigation data",
      detail: `${artifacts.length + mixedArtifacts.length} artifacts, ${allEvents.length} timeline events`,
      progress: 0.9, source: "worker", caseId: projectId
    });

    await rebuildRecoveryInventory({ db, bucket, uid, projectId, sourceId });

    const totalArtifacts = artifacts.length + mixedArtifacts.length;

    await appendIngestionEvent({
      jobId, stage: "COMPLETE", message: "Ingestion complete",
      detail: `${convCount} conversations, ${totalArtifacts} artifacts`,
      progress: 1.0, source: "worker", caseId: projectId
    });

    await writeTimelineEvent({
      uid, projectId, sourceId,
      title: `Archive processed: ${convCount} conversations from ${normalizeText(sourceData.fileName || jobId)}`
    });

    await jobRef.set({
      status: "complete",
      progressPercentage: 100,
      completedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp(),
      error: { message: null, code: null }
    }, { merge: true });

    await db
      .collection("users").doc(uid)
      .collection("projects").doc(projectId)
      .collection("sources").doc(sourceId)
      .update({
        status: "text_extracted",
        textExtractedAt: FieldValue.serverTimestamp(),
        extractionSummary: {
          conversationCount: convCount,
          sourceType: "archive"
        },
        updatedAt: FieldValue.serverTimestamp()
      });

    logger.info("Completed archive extraction job.", { uid, projectId, jobId, sourceId, conversationCount: convCount });

  } catch (error) {
    const errorCode = error.code || "archive_worker_failed";
    const errorMessage = error.message || "Archive worker failed";

    await appendIngestionEvent({
      jobId, stage: "ERROR", message: "Ingestion failed",
      detail: errorMessage, severity: "error",
      source: "worker", caseId: projectId, errorCode
    });

    await jobRef.set({
      status: "failed",
      updatedAt: FieldValue.serverTimestamp(),
      error: { message: errorMessage, code: errorCode }
    }, { merge: true });

    await db
      .collection("users").doc(uid)
      .collection("projects").doc(projectId)
      .collection("sources").doc(sourceId)
      .update({
        status: "extraction_failed",
        extractionError: { code: errorCode, message: errorMessage },
        updatedAt: FieldValue.serverTimestamp()
      }).catch(() => {});

    logger.error("Archive worker failed.", { uid, projectId, jobId, sourceId, error: errorMessage, code: errorCode });
  } finally {
    if (tempFilePath) {
      try { fs.unlinkSync(tempFilePath); } catch (e) { /* ignore cleanup errors */ }
    }
  }
}

module.exports.stableStringify = stableStringify;
module.exports.checksumArtifact = checksumArtifact;
module.exports.truncatePreview = truncatePreview;
module.exports.extractMessagesFromMapping = extractMessagesFromMapping;
module.exports.buildConversationArtifact = buildConversationArtifact;
module.exports.writeArtifactRecords = writeArtifactRecords;
module.exports.writeSourceArtifact = writeSourceArtifact;
module.exports.isChatExportPayload = isChatExportPayload;
module.exports.extractMessagesFromConversationsV1 = extractMessagesFromConversationsV1;
module.exports.extractConversationMessages = extractConversationMessages;
module.exports.buildConversationV1Artifact = buildConversationV1Artifact;
module.exports.buildMessageArtifact = buildMessageArtifact;
module.exports.processChatExportFile = processChatExportFile;

exports.processJobScan = onDocumentWritten({
  document: "jobs/{jobId}",
  memory: "2GiB",
  timeoutSeconds: 540
}, async (event) => {
  const data = event.data?.after?.data();
  if (!data || String(data.status || "").toLowerCase() !== "queued") {
    return;
  }

  const { jobId } = event.params;
  const uid = data.uid;
  const projectId = data.projectId;
  const jobRef = db.collection("jobs").doc(jobId);
  const sourceId = data.sourceId || null;

  if (!uid || !projectId) {
    await jobRef.set({
      status: "failed",
      updatedAt: FieldValue.serverTimestamp(),
      error: {
        message: "Job document is missing uid or projectId",
        code: "missing_owner_fields"
      }
    }, { merge: true });
    return;
  }

  if (!sourceId) {
    await jobRef.set({
      status: "failed",
      updatedAt: FieldValue.serverTimestamp(),
      error: {
        message: "Job has no sourceId reference",
        code: "missing_source_id"
      }
    }, { merge: true });
    return;
  }

  const sourceSnap = await db
    .collection("users")
    .doc(uid)
    .collection("projects")
    .doc(projectId)
    .collection("sources")
    .doc(sourceId)
    .get();

  if (!sourceSnap.exists) {
    await jobRef.set({
      status: "failed",
      updatedAt: FieldValue.serverTimestamp(),
      error: {
        message: `Source document ${sourceId} not found`,
        code: "source_not_found"
      }
    }, { merge: true });
    return;
  }

  const sourceData = sourceSnap.data();
  const storagePath = sourceData.storagePath;

  if (!storagePath) {
    await jobRef.set({
      status: "failed",
      updatedAt: FieldValue.serverTimestamp(),
      error: {
        message: "Source document has no storagePath",
        code: "missing_storage_path"
      }
    }, { merge: true });
    return;
  }

  await jobRef.set({
    status: "processing",
    progressPercentage: 10,
    startedAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp(),
    error: {
      message: null,
      code: null
    }
  }, { merge: true });

  try {
    await appendIngestionEvent({
      jobId, stage: "RECEIVED", message: "Evidence package received",
      detail: sourceData.fileName || data.fileInfo?.name || "",
      source: "worker", caseId: projectId
    });

    await writeTimelineEvent({
      uid,
      projectId,
      sourceId,
      title: "File Received"
    });

    const fileSize = Number(data.fileInfo?.size || sourceData.fileSize || sourceData.size || 0);
    const mime = (sourceData.mimeType || data.fileInfo?.mimeType || "").toLowerCase();
    const fileName = sourceData.fileName || data.fileInfo?.name || "";

    const isArchiveMime = ARCHIVE_MIME_PREFIXES.some((p) => mime.startsWith(p));
    const hasZipExtension = fileName.toLowerCase().endsWith(".zip");
    const isArchive = isArchiveMime || (hasZipExtension && !mime.startsWith("text/"));

    if (isArchive) {
      await processArchiveJob({
        uid, projectId, sourceId, jobId, jobRef, sourceData, storagePath,
        jobData: data, fileSize
      });
      return;
    }

    const MAX_MEMORY_SAFE_BYTES = 100 * 1024 * 1024;
    if (fileSize > MAX_MEMORY_SAFE_BYTES) {
      await jobRef.set({
        status: "failed",
        updatedAt: FieldValue.serverTimestamp(),
        progressPercentage: 10,
        error: {
          code: "file_too_large",
          message: "File too large for current in-memory processing. Archive extraction is not yet available in this worker path.",
          fileSize,
          maxBytes: MAX_MEMORY_SAFE_BYTES
        }
      }, { merge: true });
      return;
    }

    const SUPPORTED_PREFIXES = ["text/", "application/json", "application/xml", "application/x-ndjson", "text/csv"];
    const isSupported = SUPPORTED_PREFIXES.some((p) => mime.startsWith(p));
    if (!isSupported && mime) {
      await jobRef.set({
        status: "failed",
        updatedAt: FieldValue.serverTimestamp(),
        progressPercentage: 10,
        error: {
          code: "unsupported_file_type",
          message: "ZIP/archive ingestion requires the archive worker path and is not supported by the current in-memory text scanner.",
          mimeType: mime
        }
      }, { merge: true });
      return;
    }

    const expectedSize = data.fileInfo?.size;
    const { buffer } = await downloadFileFromStorage(storagePath, expectedSize);

    await jobRef.set({
      progressPercentage: 50,
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });

    const rawContent = buffer.toString("utf-8");
    let parsedJson = null;
    try {
      parsedJson = JSON.parse(rawContent);
    } catch (e) {
      parsedJson = null;
    }

    if (isChatExportPayload(parsedJson)) {
      await processChatExportFile({
        uid,
        projectId,
        sourceId,
        jobId,
        jobRef,
        sourceData,
        jobData: data,
        storagePath,
        parsed: parsedJson,
        fileName,
        rawContent
      });
      return;
    }

    const extractedContent = extractText(buffer, fileName);

    await writeTimelineEvent({
      uid,
      projectId,
      sourceId,
      title: "Content Parsed"
    });

    await writeSourceArtifact({
      uid,
      projectId,
      sourceId,
      sourceData,
      jobData: data,
      storagePath,
      extractedContent
    });

    await rebuildRecoveryInventory({ db, bucket, uid, projectId, sourceId });

    await extractTimelineEvents(extractedContent, sourceId, uid, projectId);

    await updateChronologyBuckets(extractedContent, sourceId, uid, projectId);

    await writeTimelineEvent({
      uid,
      projectId,
      sourceId,
      title: `Extraction complete for ${normalizeText(sourceData.fileName || jobId)}`
    });

    const wc = extractedContent.split(/\s+/).filter(Boolean).length;
    const lc = extractedContent.split("\n").length;

    await jobRef.set({
      status: "complete",
      progressPercentage: 100,
      completedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp(),
      error: {
        message: null,
        code: null
      }
    }, { merge: true });

    await db
      .collection("users").doc(uid)
      .collection("projects").doc(projectId)
      .collection("sources").doc(sourceId)
      .update({
        status: "text_extracted",
        textExtractedAt: FieldValue.serverTimestamp(),
        extractionSummary: {
          charCount: extractedContent.length,
          wordCount: wc,
          lineCount: lc,
          sourceType: "text"
        },
        updatedAt: FieldValue.serverTimestamp()
      });

    logger.info("Completed extraction job.", { uid, projectId, jobId, sourceId, charCount: extractedContent.length, wordCount: wc });
  } catch (error) {
    await jobRef.set({
      status: "failed",
      updatedAt: FieldValue.serverTimestamp(),
      error: {
        message: error.message || "Worker failed",
        code: error.code || "worker_failed"
      }
    }, { merge: true });

    await db
      .collection("users").doc(uid)
      .collection("projects").doc(projectId)
      .collection("sources").doc(sourceId)
      .update({
        status: "extraction_failed",
        extractionError: { code: error.code || "worker_failed", message: error.message || "Worker failed" },
        updatedAt: FieldValue.serverTimestamp()
      }).catch(() => {});

    logger.error("Job worker failed.", { uid, projectId, jobId, sourceId, error: error.message });
  }
});
