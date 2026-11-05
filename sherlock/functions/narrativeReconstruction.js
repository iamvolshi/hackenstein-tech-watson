const crypto = require("crypto");
const { FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const { writeBatchesBySize, MAX_BATCH_BYTES } = require("./firestoreBatch");

const RECONSTRUCTION_VERSION = 1;
const MAX_STORED_TRANSCRIPT_MESSAGES = 250;
const MAX_STORED_MESSAGE_CHARS = 2000;
const MAX_STORED_TRANSCRIPT_TEXT_CHARS = 120000;
const CONFIDENCE_STATES = Object.freeze({
  CONFIRMED: "confirmed",
  INFERRED: "inferred",
  UNRESOLVED: "unresolved"
});

const EVENT_PATTERNS = Object.freeze([
  ["project_start", /\b(start(?:ed|ing)?|kick(?:ed)? off|began|created|founded|initial concept)\b/i],
  ["architectural_decision", /\b(decision|decided|approved|chose|selected|architecture|design decision)\b/i],
  ["implementation", /\b(implemented|built|coded|integrated|deployed|migrated|refactored)\b/i],
  ["breakthrough", /\b(breakthrough|solved|finally works|unblocked|major discovery|got it working)\b/i],
  ["setback", /\b(setback|failed|failure|regression|broke|broken|lost|corrupt(?:ed|ion)?)\b/i],
  ["blocker", /\b(blocked|blocker|stuck|cannot proceed|can't proceed|waiting on)\b/i],
  ["recovery", /\b(recovered|restored|recovery|retrieved|salvaged|fixed|resolved)\b/i],
  ["release", /\b(released|launched|shipped|published|production|go-live|deployed)\b/i],
  ["completion", /\b(completed|complete|finished|done|finalized|closed)\b/i],
  ["milestone", /\b(milestone|turning point|phase \d+|checkpoint|major step)\b/i]
]);

const STOPWORDS = new Set([
  "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in",
  "is", "it", "of", "on", "or", "that", "the", "this", "to", "was", "we",
  "with", "you", "your", "chat", "conversation", "project", "work", "working"
]);

function stableHash(value, length = 24) {
  return crypto.createHash("sha256").update(String(value)).digest("hex").slice(0, length);
}

function toMs(value) {
  if (!value) return null;
  if (typeof value.toMillis === "function") return value.toMillis();
  if (typeof value.seconds === "number") return (value.seconds * 1000) + Math.floor((value.nanoseconds || 0) / 1e6);
  if (value instanceof Date) return value.getTime();
  if (typeof value === "number") return value > 1e12 ? value : value * 1000;
  const parsed = Date.parse(String(value));
  return Number.isFinite(parsed) ? parsed : null;
}

function evidenceTimestamp(data = {}) {
  const raw = data.rawMetadata || {};
  const candidates = [
    [raw.messageTimestamp, 1], [raw.createdAt, 1], [data.occurredAt, 1],
    [data.createdAt, 2], [data.updatedAt, 2], [data.importedAt, 3], [data.processedAt, 3]
  ];
  for (const [value, authority] of candidates) {
    const timestampMs = toMs(value);
    if (timestampMs !== null) return { timestampMs, authority };
  }
  return { timestampMs: null, authority: null };
}

function textTokens(value) {
  return [...new Set(String(value || "").toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .split(/\s+/)
    .filter((token) => token.length >= 3 && !STOPWORDS.has(token)))];
}

function parseTranscriptMessages(content, fallbackTimestamp) {
  const text = String(content || "").trim();
  if (!text) return [];
  const marker = /^(user|assistant|system|tool|developer|human|ai|[A-Z][\w .'-]{0,40}):\s*(.*)$/i;
  const messages = [];
  let active = null;
  for (const rawLine of text.split(/\r?\n/)) {
    const line = rawLine.trim();
    const match = line.match(marker);
    if (match) {
      if (active?.content) messages.push(active);
      active = { participant: match[1], role: match[1].toLowerCase(), content: match[2].trim() };
    } else if (line && active) {
      active.content = `${active.content}\n${line}`.trim();
    } else if (line) {
      active = { participant: "Unknown", role: "unknown", content: line };
    }
  }
  if (active?.content) messages.push(active);
  return messages.map((message, index) => ({
    messageId: `msg_${String(index + 1).padStart(5, "0")}`,
    index,
    ...message,
    timestamp: fallbackTimestamp,
    timestampState: fallbackTimestamp ? CONFIDENCE_STATES.INFERRED : CONFIDENCE_STATES.UNRESOLVED,
    attachmentIds: []
  }));
}

function normalizeTranscript(record) {
  const data = record.data || {};
  if (data.type !== "conversation") return null;
  const timing = evidenceTimestamp(data);
  const timestamp = timing.timestampMs ? new Date(timing.timestampMs).toISOString() : null;
  const content = data.extractedContent || data.searchableContent || data.contentPreview || data.preview || "";
  const parsedMessages = parseTranscriptMessages(content, timestamp);
  const messages = parsedMessages.slice(0, MAX_STORED_TRANSCRIPT_MESSAGES).map((message) => ({
    ...message,
    content: message.content.slice(0, MAX_STORED_MESSAGE_CHARS)
  }));
  const participantSet = new Set(messages.map((message) => message.participant).filter(Boolean));
  const attachmentIds = [...new Set([
    ...(data.attachmentIds || []),
    ...(data.childArtifactIds || [])
  ].filter(Boolean))];
  return {
    transcriptId: `tr_${stableHash(`${data.sourceId || ""}:${data.conversationId || record.id}`)}`,
    schemaVersion: RECONSTRUCTION_VERSION,
    conversationId: data.conversationId || record.id,
    artifactId: record.id,
    evidenceIds: [record.id],
    sourceId: data.sourceId || null,
    sourceReferences: [{
      sourceId: data.sourceId || null,
      artifactId: record.id,
      checksum: data.checksum || null,
      conversationIndex: data.conversationIndex ?? null
    }],
    title: data.title || data.displayName || "Untitled conversation",
    provider: data.provider || null,
    startedAt: timestamp,
    endedAt: toMs(data.updatedAt) ? new Date(toMs(data.updatedAt)).toISOString() : timestamp,
    timestampAuthority: timing.authority,
    participants: [...participantSet],
    attachmentIds,
    messageCount: parsedMessages.length || Number(data.messageCount) || 0,
    storedMessageCount: messages.length,
    truncated: parsedMessages.length > messages.length || String(content).length > MAX_STORED_TRANSCRIPT_TEXT_CHARS,
    messages,
    text: String(content).slice(0, MAX_STORED_TRANSCRIPT_TEXT_CHARS),
    confidenceState: timing.authority && timing.authority <= 2
      ? CONFIDENCE_STATES.CONFIRMED
      : timing.timestampMs ? CONFIDENCE_STATES.INFERRED : CONFIDENCE_STATES.UNRESOLVED
  };
}

function projectCandidate(transcript) {
  const combined = `${transcript.title}\n${transcript.text.slice(0, 4000)}`;
  const explicit = combined.match(/\bproject\s+([A-Z][A-Za-z0-9_-]*(?:\s+[A-Z][A-Za-z0-9_-]*){0,2})/);
  const titleTokens = textTokens(transcript.title).slice(0, 3);
  const name = explicit?.[1]?.trim() || titleTokens.join(" ") || "Unresolved project";
  return { name, aliases: [name, transcript.title].filter(Boolean), tokens: textTokens(name) };
}

function overlapScore(left, right) {
  const a = new Set(left);
  const b = new Set(right);
  if (!a.size || !b.size) return 0;
  const intersection = [...a].filter((value) => b.has(value)).length;
  return intersection / Math.min(a.size, b.size);
}

function resolveProjects(transcripts) {
  const clusters = [];
  for (const transcript of transcripts) {
    const candidate = projectCandidate(transcript);
    let cluster = clusters.find((item) => overlapScore(item.tokens, candidate.tokens) >= 0.5);
    if (!cluster) {
      cluster = { name: candidate.name, tokens: candidate.tokens, aliases: [], transcripts: [] };
      clusters.push(cluster);
    }
    cluster.aliases.push(...candidate.aliases);
    cluster.transcripts.push(transcript);
  }
  return clusters.map((cluster) => {
    const conversationIds = cluster.transcripts.map((item) => item.conversationId);
    const evidenceIds = [...new Set(cluster.transcripts.flatMap((item) => item.evidenceIds))];
    const sourceIds = [...new Set(cluster.transcripts.map((item) => item.sourceId).filter(Boolean))];
    const dates = cluster.transcripts.map((item) => toMs(item.startedAt)).filter(Number.isFinite).sort((a, b) => a - b);
    const projectIdentityId = `proj_${stableHash([...cluster.tokens].sort().join(":") || conversationIds.sort().join(":"))}`;
    return {
      projectIdentityId,
      schemaVersion: RECONSTRUCTION_VERSION,
      displayName: cluster.name,
      aliases: [...new Set(cluster.aliases)].slice(0, 20),
      conversationIds,
      transcriptIds: cluster.transcripts.map((item) => item.transcriptId),
      evidenceIds,
      sourceIds,
      firstSeenAt: dates.length ? new Date(dates[0]).toISOString() : null,
      lastSeenAt: dates.length ? new Date(dates[dates.length - 1]).toISOString() : null,
      confidenceState: cluster.tokens.length ? CONFIDENCE_STATES.INFERRED : CONFIDENCE_STATES.UNRESOLVED,
      confidence: cluster.tokens.length ? Math.min(0.9, 0.55 + (cluster.transcripts.length * 0.08)) : 0.25
    };
  });
}

function sentenceCandidates(text) {
  return String(text || "").split(/(?<=[.!?])\s+|\n+/).map((value) => value.trim()).filter(Boolean);
}

function detectNarrativeEvents(transcripts, projects) {
  const projectByTranscript = new Map();
  for (const project of projects) {
    for (const transcriptId of project.transcriptIds) projectByTranscript.set(transcriptId, project);
  }
  const events = [];
  for (const transcript of transcripts) {
    const project = projectByTranscript.get(transcript.transcriptId);
    const seenTypes = new Set();
    for (const sentence of sentenceCandidates(transcript.text)) {
      for (const [eventType, pattern] of EVENT_PATTERNS) {
        if (seenTypes.has(eventType) || !pattern.test(sentence)) continue;
        seenTypes.add(eventType);
        const confidenceState = transcript.timestampAuthority && transcript.timestampAuthority <= 2
          ? CONFIDENCE_STATES.CONFIRMED
          : transcript.startedAt ? CONFIDENCE_STATES.INFERRED : CONFIDENCE_STATES.UNRESOLVED;
        const eventId = `nre_${stableHash(`${project?.projectIdentityId || "unresolved"}:${eventType}:${transcript.transcriptId}:${sentence}`)}`;
        events.push({
          eventId,
          schemaVersion: RECONSTRUCTION_VERSION,
          projectIdentityId: project?.projectIdentityId || null,
          project: project?.displayName || "Unresolved project",
          eventType,
          title: `${eventType.replace(/_/g, " ")} — ${project?.displayName || transcript.title}`,
          summary: sentence.slice(0, 500),
          occurredAt: transcript.startedAt,
          confidenceState,
          confidence: confidenceState === CONFIDENCE_STATES.CONFIRMED ? 0.9
            : confidenceState === CONFIDENCE_STATES.INFERRED ? 0.65 : 0.25,
          supportingEvidenceIds: [...transcript.evidenceIds],
          supportingConversationIds: [transcript.conversationId],
          supportingTranscriptIds: [transcript.transcriptId],
          supportingArtifactIds: [...new Set([transcript.artifactId, ...transcript.attachmentIds].filter(Boolean))],
          sourceIds: transcript.sourceId ? [transcript.sourceId] : [],
          traceability: transcript.sourceReferences
        });
      }
    }
  }
  return events.sort((a, b) => (toMs(a.occurredAt) || Number.MAX_SAFE_INTEGER) - (toMs(b.occurredAt) || Number.MAX_SAFE_INTEGER));
}

function generateProjectArcs(projects, events) {
  return projects.map((project) => {
    const projectEvents = events.filter((event) => event.projectIdentityId === project.projectIdentityId);
    const confirmed = projectEvents.filter((event) => event.confidenceState === CONFIDENCE_STATES.CONFIRMED);
    const turningPoints = projectEvents.filter((event) => ["architectural_decision", "breakthrough", "setback", "recovery", "release"].includes(event.eventType));
    const opening = projectEvents[0];
    const latest = projectEvents[projectEvents.length - 1];
    const narrative = projectEvents.length
      ? `${project.displayName} first appears ${opening?.occurredAt ? `on ${opening.occurredAt.slice(0, 10)}` : "at an unresolved date"}. `
        + `${projectEvents.length} evidence-backed event${projectEvents.length === 1 ? "" : "s"} trace its development, including ${turningPoints.length} major turning point${turningPoints.length === 1 ? "" : "s"}. `
        + `The latest supported direction is: ${latest.summary}`
      : `${project.displayName} is identifiable in the recovered conversations, but the evidence does not yet support a dated project arc.`;
    return {
      projectIdentityId: project.projectIdentityId,
      displayName: project.displayName,
      narrative,
      eventIds: projectEvents.map((event) => event.eventId),
      turningPointEventIds: turningPoints.map((event) => event.eventId),
      evidenceIds: [...new Set(projectEvents.flatMap((event) => event.supportingEvidenceIds))],
      confidenceState: projectEvents.length === 0 ? CONFIDENCE_STATES.UNRESOLVED
        : confirmed.length >= Math.ceil(projectEvents.length / 2) ? CONFIDENCE_STATES.CONFIRMED : CONFIDENCE_STATES.INFERRED,
      currentDirection: latest?.summary || null,
      firstEventAt: opening?.occurredAt || project.firstSeenAt,
      lastEventAt: latest?.occurredAt || project.lastSeenAt
    };
  });
}

function generateJourneySummary(projects, events, arcs) {
  const dated = events.filter((event) => toMs(event.occurredAt) !== null);
  const first = dated[0];
  const last = dated[dated.length - 1];
  const eventTypes = Object.fromEntries(EVENT_PATTERNS.map(([type]) => [type, events.filter((event) => event.eventType === type).length]));
  return {
    schemaVersion: RECONSTRUCTION_VERSION,
    title: "Overall project journey",
    summary: projects.length
      ? `The archive contains ${projects.length} identified project${projects.length === 1 ? "" : "s"} and ${events.length} evidence-backed narrative event${events.length === 1 ? "" : "s"}. `
        + `${first && last ? `The supported history spans ${first.occurredAt.slice(0, 10)} through ${last.occurredAt.slice(0, 10)}.` : "Some chronology remains unresolved."}`
      : "The recovered evidence does not yet support a stable project history.",
    projectIdentityIds: projects.map((project) => project.projectIdentityId),
    projectArcIds: arcs.map((arc) => arc.projectIdentityId),
    eventIds: events.map((event) => event.eventId),
    evidenceIds: [...new Set(events.flatMap((event) => event.supportingEvidenceIds))],
    eventTypeTotals: eventTypes,
    firstSupportedAt: first?.occurredAt || null,
    lastSupportedAt: last?.occurredAt || null,
    confidenceState: events.length ? CONFIDENCE_STATES.INFERRED : CONFIDENCE_STATES.UNRESOLVED
  };
}

function buildNarrativeReconstruction(records) {
  const transcripts = records.map(normalizeTranscript).filter(Boolean);
  const projects = resolveProjects(transcripts);
  const events = detectNarrativeEvents(transcripts, projects);
  const arcs = generateProjectArcs(projects, events);
  const journey = generateJourneySummary(projects, events, arcs);
  return { schemaVersion: RECONSTRUCTION_VERSION, transcripts, projects, events, arcs, journey };
}

async function replaceCollection(db, collectionRef, documents, idField) {
  const existing = await collectionRef.get();
  const desired = new Set(documents.map((document) => document[idField]));
  const operations = [];
  for (const snapshot of existing.docs) {
    if (!desired.has(snapshot.id)) operations.push({ type: "delete", ref: snapshot.ref });
  }
  for (const document of documents) {
    operations.push({
      type: "set",
      ref: collectionRef.doc(document[idField]),
      data: { ...document, updatedAt: FieldValue.serverTimestamp() },
      options: { merge: false }
    });
  }
  return writeBatchesBySize(db, operations);
}

async function persistNarrativeReconstruction({ db, projectBase, reconstruction }) {
  const batchStats = {
    transcripts: await replaceCollection(db, projectBase.collection("transcripts"), reconstruction.transcripts, "transcriptId"),
    reconstructedProjects: await replaceCollection(db, projectBase.collection("reconstructedProjects"), reconstruction.projects, "projectIdentityId"),
    narrativeEvents: await replaceCollection(db, projectBase.collection("narrativeEvents"), reconstruction.events, "eventId"),
    projectArcs: await replaceCollection(db, projectBase.collection("projectArcs"), reconstruction.arcs, "projectIdentityId")
  };

  const timelineCollection = projectBase.collection("timelineEvents");
  const existingTimeline = await timelineCollection.get();
  const desiredNarrativeEventIds = new Set(reconstruction.events.map((event) => event.eventId));
  const timelineOperations = existingTimeline.docs
    .filter((snapshot) => snapshot.data()?.narrativeEventId && !desiredNarrativeEventIds.has(snapshot.id))
    .map((snapshot) => ({ type: "delete", ref: snapshot.ref }));
  for (const event of reconstruction.events) {
    timelineOperations.push({
      type: "set",
      ref: timelineCollection.doc(event.eventId),
      data: {
        title: event.title,
        detail: event.summary,
        occurredAt: event.occurredAt,
        eventType: event.eventType,
        project: event.project,
        projectIdentityId: event.projectIdentityId,
        confidence: event.confidence,
        confidenceState: event.confidenceState,
        evidenceIds: event.supportingEvidenceIds,
        conversationIds: event.supportingConversationIds,
        artifactIds: event.supportingArtifactIds,
        sourceIds: event.sourceIds,
        narrativeEventId: event.eventId,
        updatedAt: FieldValue.serverTimestamp()
      },
      options: { merge: true }
    });
  }
  batchStats.timelineEvents = await writeBatchesBySize(db, timelineOperations);
  await projectBase.collection("state").doc("narrativeJourney").set({
    ...reconstruction.journey,
    transcriptCount: reconstruction.transcripts.length,
    projectCount: reconstruction.projects.length,
    eventCount: reconstruction.events.length,
    arcCount: reconstruction.arcs.length,
    updatedAt: FieldValue.serverTimestamp()
  }, { merge: false });

  const largestBatchBytes = Math.max(
    0,
    ...Object.values(batchStats).map((stats) => stats.largestBatchBytes)
  );
  const batchCount = Object.values(batchStats).reduce((sum, stats) => sum + stats.batchCount, 0);
  logger.info("CHRONOS_RECONSTRUCTION_BATCH_STATS", {
    sourceId: reconstruction.transcripts[0]?.sourceId || null,
    batchCount,
    largestBatchBytes,
    maxBatchBytes: MAX_BATCH_BYTES,
    collections: Object.fromEntries(
      Object.entries(batchStats).map(([name, stats]) => [name, {
        batchCount: stats.batchCount,
        largestBatchBytes: stats.largestBatchBytes,
        largestDocBytes: stats.largestDocBytes
      }])
    )
  });
  return reconstruction;
}

module.exports = {
  RECONSTRUCTION_VERSION,
  MAX_STORED_TRANSCRIPT_MESSAGES,
  MAX_STORED_MESSAGE_CHARS,
  MAX_STORED_TRANSCRIPT_TEXT_CHARS,
  CONFIDENCE_STATES,
  EVENT_PATTERNS,
  parseTranscriptMessages,
  normalizeTranscript,
  resolveProjects,
  detectNarrativeEvents,
  generateProjectArcs,
  generateJourneySummary,
  buildNarrativeReconstruction,
  persistNarrativeReconstruction
};
