const { FieldPath } = require("firebase-admin/firestore");
const { RECOVERY_TYPES, normalizedComparisonText } = require("./ingestion/recoveryModel");
const { reconstructRecoveryArtifact } = require("./artifactReconstruction");

const QUERY_VERSION = 1;
const DEFAULT_PAGE_SIZE = 25;
const MAX_PAGE_SIZE = 50;
const MAX_SCAN_PER_PAGE = 500;
const ORIGINS = ["user_created", "assistant_generated", "copied_source", "mixed", "unknown"];
const SORTS = {
  newest: { field: "sortEstimatedDate", direction: "desc" },
  oldest: { field: "sortEstimatedDate", direction: "asc" },
  title: { field: "sortTitle", direction: "asc" },
  category: { field: "sortCategory", direction: "asc" },
  confidence: { field: "sortConfidence", direction: "desc" },
  recovered: { field: "recoveryId", direction: "desc" }
};

function encodeCursor(value) {
  return Buffer.from(JSON.stringify(value), "utf8").toString("base64url");
}

function decodeCursor(value) {
  if (!value) return null;
  try {
    const parsed = JSON.parse(Buffer.from(String(value), "base64url").toString("utf8"));
    if (!parsed || parsed.v !== QUERY_VERSION || typeof parsed.value !== "string") throw new Error("invalid");
    return parsed;
  } catch {
    throw Object.assign(new Error("Invalid inventory cursor."), { code: "INVALID_CURSOR" });
  }
}

function normalizeSearch(value) {
  return normalizedComparisonText(String(value || "").slice(0, 200));
}

function validateInventoryQuery(input = {}) {
  const pageSize = input.pageSize == null ? DEFAULT_PAGE_SIZE : Number(input.pageSize);
  if (!Number.isInteger(pageSize) || pageSize < 1 || pageSize > MAX_PAGE_SIZE) {
    throw Object.assign(new Error(`pageSize must be between 1 and ${MAX_PAGE_SIZE}.`), { code: "INVALID_PAGE_SIZE" });
  }
  const category = input.category || null;
  if (category && !RECOVERY_TYPES.includes(category)) throw Object.assign(new Error("Unsupported category."), { code: "INVALID_CATEGORY" });
  const origin = input.origin || null;
  if (origin && !ORIGINS.includes(origin)) throw Object.assign(new Error("Unsupported origin."), { code: "INVALID_ORIGIN" });
  const duplicate = input.duplicate || "all";
  if (!["all", "exact", "unique"].includes(duplicate)) throw Object.assign(new Error("Unsupported duplicate filter."), { code: "INVALID_DUPLICATE" });
  const revision = input.revision || "all";
  if (!["all", "grouped", "ungrouped"].includes(revision)) throw Object.assign(new Error("Unsupported revision filter."), { code: "INVALID_REVISION" });
  const confidence = input.confidence || "all";
  if (!["all", "high", "medium", "low"].includes(confidence)) throw Object.assign(new Error("Unsupported confidence filter."), { code: "INVALID_CONFIDENCE" });
  const sort = input.sort || "newest";
  if (!SORTS[sort]) throw Object.assign(new Error("Unsupported inventory sort."), { code: "INVALID_SORT" });
  return {
    category,
    projectLabel: String(input.projectLabel || "").slice(0, 120),
    origin,
    duplicate,
    revision,
    confidence,
    unclassified: input.unclassified === true,
    search: normalizeSearch(input.search),
    sort,
    pageSize,
    cursor: decodeCursor(input.cursor)
  };
}

function confidenceLabel(value) {
  const score = Number(value || 0);
  if (score >= 0.75) return "high";
  if (score >= 0.5) return "medium";
  return "low";
}

function matchesFilters(item, filters) {
  if (filters.category && item.artifactType !== filters.category) return false;
  if (filters.unclassified && item.artifactType !== "unclassified") return false;
  if (filters.origin && item.origin !== filters.origin) return false;
  if (filters.duplicate === "exact" && !item.exactDuplicateOf) return false;
  if (filters.duplicate === "unique" && item.exactDuplicateOf) return false;
  if (filters.revision === "grouped" && !item.revisionGroupId) return false;
  if (filters.revision === "ungrouped" && item.revisionGroupId) return false;
  if (filters.confidence !== "all" && confidenceLabel(item.confidence) !== filters.confidence) return false;
  if (filters.projectLabel && !normalizedComparisonText(item.projectLabel || item.projectId).includes(normalizedComparisonText(filters.projectLabel))) return false;
  if (filters.search) {
    const haystack = normalizedComparisonText([
      item.title, item.artifactType, item.projectLabel, item.projectId, item.origin,
      item.sourceConversationTitle, item.contentPreview, ...(item.classification?.signals || [])
    ].filter(Boolean).join(" "));
    if (!filters.search.split(" ").every((term) => haystack.includes(term))) return false;
  }
  return true;
}

function listProjection(item, overlay = null) {
  return {
    recoveryId: item.recoveryId,
    title: overlay?.displayTitle || item.title,
    canonicalTitle: item.title,
    artifactType: overlay?.chosenCategory || item.artifactType,
    canonicalArtifactType: item.artifactType,
    projectId: item.projectId,
    projectLabel: overlay?.projectLabel || item.projectLabel || null,
    estimatedCreatedAt: item.estimatedCreatedAt || null,
    origin: item.origin,
    confidence: item.confidence,
    confidenceLabel: confidenceLabel(item.confidence),
    sourceArtifactId: item.sourceArtifactId,
    sourceConversationId: item.sourceConversationId,
    sourceConversationTitle: item.sourceConversationTitle,
    sourceMessageRange: item.sourceMessageRange,
    exactDuplicateOf: item.exactDuplicateOf,
    duplicateGroupId: item.duplicateGroupId,
    revisionGroupId: item.revisionGroupId,
    revisionIndex: item.revisionIndex,
    reviewed: overlay?.reviewStatus === "reviewed",
    hidden: overlay?.hidden === true,
    hasOverlay: Boolean(overlay),
    warningCount: Array.isArray(item.warnings) ? item.warnings.length : 0
  };
}

async function queryRecoveryInventory({ db, uid, projectId, input }) {
  const filters = validateInventoryQuery(input);
  const { cursor: _cursor, ...appliedFilters } = filters;
  const sort = SORTS[filters.sort];
  const collection = db.collection("users").doc(uid).collection("projects").doc(projectId).collection("recoveryArtifacts");
  const [summary, recoveryJob] = await Promise.all([
    collection.parent.collection("state").doc("artifactRecoveryInventory").get(),
    collection.parent.collection("recoveryJobs").doc("artifactRecoveryBackfill").get()
  ]);
  if (recoveryJob.exists && ["running", "queued"].includes(recoveryJob.data().status)) {
    return {
      items: [],
      nextCursor: null,
      hasMore: false,
      appliedFilters,
      totalEstimateOrSummary: summary.exists ? summary.data() : null,
      queryVersion: QUERY_VERSION,
      scanCount: 0,
      inventoryUpdating: true
    };
  }
  let query = sort.field === "recoveryId"
    ? collection.orderBy(FieldPath.documentId(), sort.direction)
    : collection.orderBy(sort.field, sort.direction);
  if (filters.cursor) query = query.startAfter(filters.cursor.value);
  query = query.limit(MAX_SCAN_PER_PAGE + 1);
  const snapshot = await query.get();
  const scanned = snapshot.docs.slice(0, MAX_SCAN_PER_PAGE);
  const matched = scanned.filter((document) => matchesFilters({ recoveryId: document.id, ...document.data() }, filters)).slice(0, filters.pageSize);
  const overlays = new Map();
  for (const document of matched) {
    const overlay = await collection.parent.collection("recoveryArtifactEdits").doc(document.id).get();
    if (overlay.exists) overlays.set(document.id, overlay.data());
  }
  const lastScanned = scanned[scanned.length - 1];
  const cursorDocument = matched.length >= filters.pageSize ? matched[matched.length - 1] : lastScanned;
  const cursorValue = cursorDocument
    ? String(sort.field === "recoveryId" ? cursorDocument.id : cursorDocument.data()[sort.field] || "")
    : null;
  const hasMore = Boolean(cursorValue && (matched.length >= filters.pageSize || snapshot.size > MAX_SCAN_PER_PAGE));
  return {
    items: matched.map((document) => listProjection({ recoveryId: document.id, ...document.data() }, overlays.get(document.id))),
    nextCursor: hasMore ? encodeCursor({ v: QUERY_VERSION, value: cursorValue }) : null,
    hasMore,
    appliedFilters,
    totalEstimateOrSummary: summary.exists ? summary.data() : null,
    queryVersion: QUERY_VERSION,
    scanCount: scanned.length,
    inventoryUpdating: false
  };
}

async function getRecoveryArtifact({ db, bucket, uid, projectId, recoveryId, includeSource = false }) {
  if (!/^recovery_[a-f0-9]{24}$/.test(String(recoveryId || ""))) throw Object.assign(new Error("Invalid recovery artifact ID."), { code: "INVALID_RECOVERY_ID" });
  const project = db.collection("users").doc(uid).collection("projects").doc(projectId);
  const reconstruction = await reconstructRecoveryArtifact({ project, bucket, recoveryId, includeSource });
  const item = reconstruction.canonical;
  return {
    ...listProjection(item, reconstruction.overlay),
    canonical: item,
    contentPreview: reconstruction.content.slice(0, 4000),
    reconstructionVersion: reconstruction.schemaVersion,
    classification: item.classification || null,
    warnings: reconstruction.warnings,
    source: reconstruction.source
  };
}

module.exports = {
  QUERY_VERSION, DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, MAX_SCAN_PER_PAGE, ORIGINS, SORTS,
  encodeCursor, decodeCursor, normalizeSearch, validateInventoryQuery, confidenceLabel,
  matchesFilters, listProjection, queryRecoveryInventory, getRecoveryArtifact
};
