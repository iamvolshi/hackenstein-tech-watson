const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

const STRATEGY_PHASES = Object.freeze([
  "queued", "running", "synthesizing", "generating_questions",
  "investigating", "refining", "completed"
]);

async function recordStrategy(investigationId) {
  const investigation = await db()
    .collection("investigations")
    .doc(investigationId)
    .get()
    .then((d) => d.exists ? d.data() : null);
  if (!investigation) return null;

  const [assignmentsSn, findingsSn, synthesisSn] = await Promise.all([
    db().collection("investigations").doc(investigationId).collection("assignments").get(),
    db().collection("investigations").doc(investigationId).collection("findings").get(),
    db().collection("investigations").doc(investigationId).collection("synthesis").doc("latest").get()
  ]);

  const assignments = assignmentsSn.docs.map((d) => d.data());
  const findings = findingsSn.docs.map((d) => d.data());
  const synthesis = synthesisSn.exists ? synthesisSn.data() : null;

  // Build the investigation path: ordered phases and assignment types
  const phaseHistory = [];
  if (investigation.progressivePhase) {
    const phaseIndex = STRATEGY_PHASES.indexOf(investigation.progressivePhase);
    for (let i = 0; i <= phaseIndex; i++) {
      phaseHistory.push(STRATEGY_PHASES[i]);
    }
  }

  // Determine the assignment type sequence
  const assignmentTypes = assignments.map((a) => a.type || a.agent || "unknown");
  const uniqueTypes = [...new Set(assignmentTypes)];

  // Measure strategy effectiveness
  const totalFindings = findings.length;
  const avgConfidence = findings.length > 0
    ? findings.reduce((s, f) => s + (Number(f.confidence) || 0), 0) / findings.length
    : null;

  const strategy = {
    investigationId,
    phaseHistory,
    assignmentTypeSequence: assignmentTypes,
    uniqueTypes,
    typeCount: uniqueTypes.length,
    totalAssignments: assignments.length,
    totalPhasesTraversed: phaseHistory.length,
    findingsProduced: totalFindings,
    averageFindingConfidence: avgConfidence,
    synthesisConfidence: synthesis?.confidence || null,
    contradictionCount: (synthesis?.contradictions || []).length,
    reportQuality: synthesis?.evidenceQuality || null,
    completedAt: FieldValue.serverTimestamp()
  };

  await db()
    .collection("investigations").doc(investigationId)
    .collection("intelligence").doc("strategy")
    .set(strategy, { merge: true });

  // Also archive to global strategy collection for cross-investigation analysis
  await db()
    .collection("investigationStrategies")
    .doc(investigationId)
    .set(strategy);

  logger.info("STRATEGY_RECORDED", {
    investigationId,
    phases: phaseHistory.length,
    types: uniqueTypes.length
  });

  return strategy;
}

async function compareStrategies(userId) {
  const strategiesSn = await db()
    .collection("investigationStrategies")
    .orderBy("completedAt", "desc")
    .limit(50)
    .get();

  const strategies = strategiesSn.docs.map((d) => d.data());
  if (strategies.length === 0) return { strategyCount: 0, patterns: [] };

  // Analyze patterns: group by unique type sequences
  const patternGroups = {};
  for (const s of strategies) {
    const key = (s.uniqueTypes || []).sort().join("→");
    if (!patternGroups[key]) patternGroups[key] = [];
    patternGroups[key].push(s);
  }

  const patterns = Object.entries(patternGroups).map(([key, group]) => ({
    typeSequence: key.split("→"),
    occurrenceCount: group.length,
    averageFindings: group.reduce((s, g) => s + (g.findingsProduced || 0), 0) / group.length,
    averageConfidence: group.reduce((s, g) => s + (g.averageFindingConfidence || 0), 0) / group.length,
    averageAssignments: group.reduce((s, g) => s + (g.totalAssignments || 0), 0) / group.length,
    averageContradictions: group.reduce((s, g) => s + (g.contradictionCount || 0), 0) / group.length
  })).sort((a, b) => b.averageConfidence - a.averageConfidence);

  return {
    strategyCount: strategies.length,
    patterns,
    recommendedStrategy: patterns.length > 0 ? {
      typeSequence: patterns[0].typeSequence,
      reason: `Highest average confidence (${(patterns[0].averageConfidence * 100).toFixed(0)}%) across ${patterns[0].occurrenceCount} investigations`
    } : null
  };
}

async function getInvestigationStrategy(investigationId) {
  const doc = await db()
    .collection("investigations").doc(investigationId)
    .collection("intelligence").doc("strategy").get();
  return doc.exists ? doc.data() : null;
}

module.exports = {
  recordStrategy,
  compareStrategies,
  getInvestigationStrategy,
  STRATEGY_PHASES
};
