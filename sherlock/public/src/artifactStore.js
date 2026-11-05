import {
  collection,
  query,
  where,
  onSnapshot
} from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";

export const EVIDENCE_CLASSES = ["primary", "secondary", "system"];

/* ─── Helpers ─── */

function normalizeTimestamp(value) {
  if (value === null || value === undefined) return null;
  let date = null;
  if (value && typeof value.toDate === "function") {
    try { date = value.toDate(); } catch { return null; }
  } else if (value instanceof Date) {
    date = value;
  } else if (typeof value === "string") {
    const parsed = Date.parse(value);
    if (Number.isFinite(parsed)) date = new Date(parsed);
  } else if (typeof value === "number" && Number.isFinite(value)) {
    const ms = Math.abs(value) < 10_000_000_000 ? value * 1000 : value;
    date = new Date(ms);
  }
  if (!date || !Number.isFinite(date.getTime())) return null;
  return date.toISOString();
}

function readDocumentData(doc) {
  if (!doc) return { id: null, data: {} };
  if (typeof doc.data === "function") {
    return { id: doc.id ?? null, data: doc.data() || {} };
  }
  if (Object.prototype.hasOwnProperty.call(doc, "data") && doc.data && typeof doc.data === "object" && !Array.isArray(doc.data)) {
    return { id: doc.id ?? null, data: doc.data };
  }
  return { id: doc.id ?? null, data: doc };
}

/* ─── Client-side evidence class inference for pre-migration artifacts ─── */

const SYSTEM_BASE_NAMES = new Set([
  "export_manifest.json",
  "conversation_asset_file_names.json",
  "conversation_asset_file_names (1).json",
  ".ds_store",
  "thumbs.db",
  ".gitkeep",
  ".gitignore",
  ".directory",
  "desktop.ini",
  ".localized",
]);

function inferEvidenceClass(artifact) {
  const type = (artifact.type || "").toLowerCase();
  const fileName = artifact.fileName || artifact.name || "";
  const baseName = fileName.toLowerCase();
  const ext = (artifact.extension || "").toLowerCase();
  const archivePos = artifact.archivePosition || "";
  const relationType = artifact.relationType;
  const provider = artifact.provider || "";

  // System: known internal file names
  if (SYSTEM_BASE_NAMES.has(baseName)) return "system";
  if (archivePos.startsWith("__macosx/") || baseName.startsWith("._")) return "system";
  if (ext === "dat") return "system";
  if (type === "system" || provider === "system") return "system";

  // Secondary: linked/related artifacts
  if (relationType) return "secondary";

  // Secondary: supporting media types
  if (type === "archive" || type === "audio" || type === "video") return "secondary";

  // Primary: conversation
  if (type === "conversation") return "primary";

  // Primary: user-content types
  if (["image", "pdf", "document", "markdown", "text", "code", "html", "xml", "yaml", "json", "csv"].includes(type)) return "primary";

  // Primary: user providers
  if (provider === "chatgpt" || provider === "file_upload" || provider === "file_discovery") return "primary";

  // Primary: has substantial content
  if (artifact.charCount > 100 || artifact.messageCount > 0) return "primary";

  // Secondary: has some data
  if (artifact.charCount > 0 || artifact.sizeBytes > 0) return "secondary";

  return "system";
}

export function normalizeArtifact(doc) {
  const { id, data } = readDocumentData(doc);

  const artifact = {
    id,
    sourceId: data.sourceId ?? null,
    caseId: data.caseId ?? null,
    type: data.type ?? "conversation",
    provider: data.provider ?? null,
    conversationIndex: Number.isFinite(data.conversationIndex) ? data.conversationIndex : null,
    conversationId: data.conversationId ?? null,
    title: typeof data.title === "string" && data.title.trim() ? data.title : "Untitled",
    createdAt: normalizeTimestamp(data.createdAt),
    updatedAt: normalizeTimestamp(data.updatedAt),
    messageCount: Number.isFinite(data.messageCount) ? data.messageCount : 0,
    charCount: Number.isFinite(data.charCount) ? data.charCount : 0,
    preview: typeof data.preview === "string" ? data.preview : "",
    checksum: data.checksum ?? null,
    archivePosition: data.archivePosition ?? null,
    sourceFileName: data.sourceFileName ?? null,
    sourceStoragePath: data.sourceStoragePath ?? null,
    importedAt: normalizeTimestamp(data.importedAt),
    fileName: data.fileName ?? null,
    extension: data.extension ?? null,
    mimeType: data.mimeType ?? null,
    sizeBytes: Number.isFinite(data.sizeBytes) ? data.sizeBytes : null,
    parentArtifactId: data.parentArtifactId ?? null,
    relationType: data.relationType ?? null,
    metadata: data.metadata ?? null,
    storagePath: data.storagePath ?? null,
    evidenceClass: data.evidenceClass ?? inferEvidenceClass(data),
    displayName: data.displayName ?? null,
    originalFileName: data.originalFileName ?? null,
  };

  return artifact;
}

export function computeArtifactTotals(artifacts = []) {
  return artifacts.reduce(
    (totals, a) => {
      totals.artifacts += 1;
      totals.conversations += a.type === "conversation" ? 1 : 0;
      totals.messages += Number.isFinite(a.messageCount) ? a.messageCount : 0;
      totals.characters += Number.isFinite(a.charCount) ? a.charCount : 0;
      totals.files += (a.type !== "conversation" && a.type !== "unknown") ? 1 : 0;
      const ec = a.evidenceClass || "primary";
      totals[ec] = (totals[ec] || 0) + 1;
      return totals;
    },
    { artifacts: 0, conversations: 0, messages: 0, characters: 0, files: 0, primary: 0, secondary: 0, system: 0 }
  );
}

export function filterByEvidenceClass(artifacts, classes) {
  if (!classes || classes.length === 0 || classes.length === 3) return artifacts;
  const set = new Set(classes.map((c) => c.toLowerCase()));
  return artifacts.filter((a) => set.has(a.evidenceClass || "primary"));
}

/* ─── Deduplicate conversations by stable identity ─── */

function stableConversationKey(artifact) {
  if (artifact.conversationId && artifact.sourceId) return `src:${artifact.sourceId}:conv:${artifact.conversationId}`;
  if (artifact.conversationId) return `conv:${artifact.conversationId}`;
  if (artifact.sourceId && artifact.conversationIndex != null) return `src:${artifact.sourceId}:idx:${artifact.conversationIndex}`;
  if (artifact.id) return `id:${artifact.id}`;
  return null;
}

export function deduplicateArtifacts(artifacts) {
  const seen = new Map();
  const result = [];
  const duplicateGroups = [];

  for (const a of artifacts) {
    const isConversation = a.type === "conversation";
    if (!isConversation) {
      result.push(a);
      continue;
    }

    const key = stableConversationKey(a);
    if (!key) {
      result.push(a);
      continue;
    }

    if (seen.has(key)) {
      const existing = seen.get(key);
      const existingScore = (existing.messageCount || 0) + (existing.charCount || 0) + (existing.checksum ? 1 : 0);
      const currentScore = (a.messageCount || 0) + (a.charCount || 0) + (a.checksum ? 1 : 0);
      if (currentScore > existingScore) {
        seen.set(key, a);
      }
      // Track duplicate groups for diagnostics
      let group = duplicateGroups.find((g) => g.key === key);
      if (!group) {
        group = { key, artifacts: [existing] };
        duplicateGroups.push(group);
      }
      if (!group.artifacts.find((x) => x.id === a.id)) {
        group.artifacts.push(a);
      }
      continue;
    }

    seen.set(key, a);
    result.push(a);
  }

  return result;
}

export function deduplicateReport(artifacts) {
  const seen = new Map();
  const groups = [];
  for (const a of artifacts) {
    if (a.type !== "conversation") continue;
    const key = stableConversationKey(a);
    if (!key) continue;
    let group = groups.find((g) => g.key === key);
    if (!group) { group = { key, artifacts: [] }; groups.push(group); }
    if (!group.artifacts.find((x) => x.id === a.id)) group.artifacts.push(a);
  }
  return groups.filter((g) => g.artifacts.length > 1).map((g) => ({
    key: g.key,
    count: g.artifacts.length,
    titles: g.artifacts.map((a) => a.title).filter((t, i, a) => a.indexOf(t) === i),
    sources: [...new Set(g.artifacts.map((a) => a.sourceId))],
    ids: g.artifacts.map((a) => a.id),
  }));
}

function compareArtifacts(a, b) {
  const timeA = a.createdAt ? Date.parse(a.createdAt) : Number.POSITIVE_INFINITY;
  const timeB = b.createdAt ? Date.parse(b.createdAt) : Number.POSITIVE_INFINITY;
  if (timeA !== timeB) return timeA - timeB;

  const indexA = Number.isFinite(a.conversationIndex) ? a.conversationIndex : Number.POSITIVE_INFINITY;
  const indexB = Number.isFinite(b.conversationIndex) ? b.conversationIndex : Number.POSITIVE_INFINITY;
  if (indexA !== indexB) return indexA - indexB;

  return String(a.id ?? "").localeCompare(String(b.id ?? ""));
}

export function subscribeToArtifacts({
  db,
  uid,
  projectId,
  sourceId = null,
  caseId = null,
  evidenceClasses = null,
  onChange,
  onError = null
}) {
  if (!db) throw new Error("Missing required 'db' input.");
  if (!uid) throw new Error("Missing required 'uid' input.");
  if (!projectId) throw new Error("Missing required 'projectId' input.");
  if (typeof onChange !== "function") throw new Error("Missing required 'onChange' callback.");

  const hasSourceId = typeof sourceId === "string" && sourceId.trim().length > 0;
  const hasCaseId = typeof caseId === "string" && caseId.trim().length > 0;
  const artifactsRef = collection(db, "users", uid, "projects", projectId, "artifacts");

  let artifactQuery = artifactsRef;
  if (hasSourceId) {
    artifactQuery = query(artifactsRef, where("sourceId", "==", sourceId));
  } else if (hasCaseId) {
    artifactQuery = query(artifactsRef, where("caseId", "==", caseId));
  }

  return onSnapshot(
    artifactQuery,
    (snapshot) => {
      let artifacts = [];
      snapshot.forEach((docSnapshot) => {
        artifacts.push(normalizeArtifact(docSnapshot));
      });

      if (hasSourceId && hasCaseId) {
        artifacts = artifacts.filter((a) => a.caseId === caseId);
      }

      // Dedup logging (first snapshot only)
      if (!window.__sherlockDedupLogged) {
        window.__sherlockDedupLogged = true;
        const beforeDedup = artifacts.length;
        const report = deduplicateReport(artifacts);
        artifacts = deduplicateArtifacts(artifacts);
        console.log(`[Chambers] Artifact dedup: ${beforeDedup} → ${artifacts.length} (${report.length} duplicate groups)`);
        if (report.length > 0) {
          console.table(report.map((g) => ({
            key: g.key,
            dupes: g.count,
            titles: g.titles.join(" | ").slice(0, 100),
            sources: g.sources.join(","),
            ids: g.ids.join(", "),
          })));
        }
      } else {
        artifacts = deduplicateArtifacts(artifacts);
      }

      if (evidenceClasses && evidenceClasses.length > 0 && evidenceClasses.length < 3) {
        const set = new Set(evidenceClasses.map((c) => c.toLowerCase()));
        artifacts = artifacts.filter((a) => set.has(a.evidenceClass || "primary"));
      }

      artifacts.sort(compareArtifacts);
      const totals = computeArtifactTotals(artifacts);
      onChange(artifacts, totals);
    },
    (error) => {
      if (typeof onError === "function") {
        onError(error);
        return;
      }
      console.error("SHERLOCK artifact subscription failed.", error);
    }
  );
}
