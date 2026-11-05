const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

const GAP_TYPES = Object.freeze([
  "unknown_identity",
  "missing_date",
  "incomplete_timeline",
  "unsupported_relationship",
  "conflicting_evidence",
  "unverified_claim",
  "weak_conclusion",
  "missing_context",
  "unresolved_question"
]);

function db() {
  return getFirestore();
}

function generateGapId(investigationId, type, description) {
  const crypto = require("crypto");
  const hash = crypto.createHash("sha256").update(`${type}:${description.toLowerCase().trim()}`).digest("hex").slice(0, 16);
  return `gap_${hash}`;
}

async function detectGapsFromFindings(investigationId) {
  const findingsSnap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("findings")
    .get();
  const findings = findingsSnap.docs.map((d) => ({ id: d.id, ...d.data() }));

  const gaps = [];

  for (const f of findings) {
    // Gap: Low confidence findings
    if (f.confidence != null && Number(f.confidence) < 0.4) {
      gaps.push({
        type: "weak_conclusion",
        sourceFindingId: f.id,
        description: `Low-confidence finding: "${(f.summary || "").slice(0, 150)}" has confidence ${f.confidence}`,
        severity: Number(f.confidence) < 0.2 ? "high" : "medium"
      });
    }

    // Gap: Contradictions
    if (f.contradictions && f.contradictions.length > 0) {
      for (const c of f.contradictions) {
        gaps.push({
          type: "conflicting_evidence",
          sourceFindingId: f.id,
          description: `Contradiction detected: ${typeof c === "string" ? c : c.description || "Conflicting evidence"}`,
          severity: "high"
        });
      }
    }

    // Gap: Unresolved relationships
    if (f.relationships && f.relationships.length > 0) {
      for (const r of f.relationships) {
        if (typeof r === "string" && r.toLowerCase().includes("unresolved")) {
          gaps.push({
            type: "unsupported_relationship",
            sourceFindingId: f.id,
            description: `Unresolved relationship: ${r}`,
            severity: "medium"
          });
        }
      }
    }

    // Gap: Missing temporal context
    if (!f.timestamp && !f.createdAt) {
      gaps.push({
        type: "missing_date",
        sourceFindingId: f.id,
        description: `Finding "${(f.summary || "").slice(0, 100)}" lacks temporal context`,
        severity: "low"
      });
    }
  }

  return gaps;
}

async function detectGapsFromTimeline(investigationId) {
  const eventsSnap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("timelineEvents")
    .limit(1)
    .get();

  if (eventsSnap.empty) {
    return [{
      type: "incomplete_timeline",
      sourceFindingId: null,
      description: "No timeline events have been reconstructed from the evidence",
      severity: "high"
    }];
  }

  return [];
}

async function detectGapsFromQuestions(investigationId) {
  const questionsSnap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("questions")
    .where("status", "==", "unanswered")
    .get();

  const gaps = [];
  for (const doc of questionsSnap.docs) {
    const q = doc.data();
    gaps.push({
      type: "unresolved_question",
      sourceFindingId: null,
      questionId: q.questionId || doc.id,
      description: `Unanswered question: "${(q.question || "").slice(0, 200)}"`,
      severity: q.priority === "critical" || q.priority === "high" ? "high" : "medium"
    });
  }

  return gaps;
}

async function detectAllGaps(investigationId) {
  const [findingsGaps, timelineGaps, questionGaps] = await Promise.all([
    detectGapsFromFindings(investigationId),
    detectGapsFromTimeline(investigationId),
    detectGapsFromQuestions(investigationId)
  ]);

  const allGaps = [...findingsGaps, ...timelineGaps, ...questionGaps];

  // Deduplicate
  const seen = new Set();
  const uniqueGaps = [];
  for (const gap of allGaps) {
    const key = `${gap.type}:${gap.description}`;
    if (!seen.has(key)) {
      seen.add(key);
      uniqueGaps.push(gap);
    }
  }

  // Store gaps
  const gapRef = db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("informationGaps");

  const gapDocs = {};
  for (const gap of uniqueGaps) {
    const gapId = generateGapId(investigationId, gap.type, gap.description);
    gapDocs[gapId] = {
      ...gap,
      gapId,
      detectedAt: FieldValue.serverTimestamp()
    };
  }

  await gapRef.set({
    gaps: gapDocs,
    gapCount: uniqueGaps.length,
    updatedAt: FieldValue.serverTimestamp()
  }, { merge: true });

  logger.info("GAPS_DETECTED", { investigationId, gapCount: uniqueGaps.length });

  return uniqueGaps;
}

async function getInformationGaps(investigationId) {
  const doc = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("informationGaps")
    .get();
  if (!doc.exists) return [];
  const data = doc.data();
  return Object.values(data.gaps || {});
}

async function getGapSummary(investigationId) {
  const gaps = await getInformationGaps(investigationId);
  return {
    total: gaps.length,
    bySeverity: {
      high: gaps.filter((g) => g.severity === "high").length,
      medium: gaps.filter((g) => g.severity === "medium").length,
      low: gaps.filter((g) => g.severity === "low").length
    },
    byType: gaps.reduce((acc, g) => {
      acc[g.type] = (acc[g.type] || 0) + 1;
      return acc;
    }, {})
  };
}

module.exports = {
  GAP_TYPES,
  detectGapsFromFindings,
  detectGapsFromTimeline,
  detectGapsFromQuestions,
  detectAllGaps,
  getInformationGaps,
  getGapSummary
};
