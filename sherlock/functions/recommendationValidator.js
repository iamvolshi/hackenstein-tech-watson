const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

const VALID_RECOMMENDATION_TYPES = Object.freeze([
  "strengthen_claim",
  "weaken_claim",
  "split_claim",
  "merge_claims",
  "retire_claim",
  "investigate_contradiction",
  "gather_evidence",
  "create_follow_up_question"
]);

function db() {
  return getFirestore();
}

async function validateRecommendation(investigationId, claimId, recommendation) {
  if (!recommendation || !recommendation.type) {
    return { valid: false, errors: ["Recommendation type is required"], warnings: [] };
  }

  if (!VALID_RECOMMENDATION_TYPES.includes(recommendation.type)) {
    return {
      valid: false,
      errors: [`Invalid recommendation type: "${recommendation.type}". Valid: ${VALID_RECOMMENDATION_TYPES.join(", ")}`],
      warnings: []
    };
  }

  const errors = [];
  const warnings = [];

  const ce = require("./claimEngine");
  const claim = await ce.getClaim(investigationId, claimId);
  if (!claim) {
    return { valid: false, errors: ["Claim not found"], warnings: [] };
  }

  // Type-specific validation
  switch (recommendation.type) {
    case "strengthen_claim": {
      if (recommendation.newConfidence != null) {
        const nc = Number(recommendation.newConfidence);
        if (nc <= (claim.confidence || 0)) {
          errors.push("Strengthen must increase confidence");
        }
        if (nc > 0.98) {
          warnings.push("Confidence above 0.98 requires extraordinary evidence");
        }
        if (!recommendation.evidenceRationale) {
          warnings.push("No evidence rationale provided for confidence increase");
        }
      }
      break;
    }

    case "weaken_claim": {
      if (recommendation.newConfidence != null) {
        const nc = Number(recommendation.newConfidence);
        if (nc >= (claim.confidence || 0)) {
          errors.push("Weaken must decrease confidence");
        }
        if (nc < 0.05) {
          warnings.push("Confidence below 0.05 — consider retiring instead");
        }
      }
      break;
    }

    case "split_claim": {
      if (!recommendation.splitStatements || recommendation.splitStatements.length < 2) {
        errors.push("Split requires at least 2 resulting statements");
      }
      break;
    }

    case "merge_claims": {
      if (!recommendation.targetClaimIds || recommendation.targetClaimIds.length < 1) {
        errors.push("Merge requires at least 1 target claim ID");
      }
      break;
    }

    case "retire_claim": {
      if (!recommendation.retireRationale) {
        warnings.push("No rationale provided for retirement");
      }
      break;
    }

    case "investigate_contradiction": {
      if (!recommendation.contradictionClaimId) {
        errors.push("Contradiction investigation requires a target claim ID");
      }
      break;
    }

    case "gather_evidence": {
      if (!recommendation.evidenceDescription) {
        warnings.push("No description of what evidence to gather");
      }
      break;
    }

    case "create_follow_up_question": {
      if (!recommendation.question) {
        errors.push("Follow-up question is required");
      }
      break;
    }
  }

  // Cross-claim validation for merge targets
  if (recommendation.targetClaimIds && recommendation.targetClaimIds.length > 0) {
    for (const tid of recommendation.targetClaimIds) {
      const targetClaim = await ce.getClaim(investigationId, tid);
      if (!targetClaim) {
        errors.push(`Target claim not found: ${tid}`);
      }
    }
  }

  return {
    valid: errors.length === 0,
    errors,
    warnings,
    claimId,
    recommendationType: recommendation.type,
    originalConfidence: claim.confidence,
    originalStatus: claim.status
  };
}

async function executeValidatedRecommendation(investigationId, claimId, recommendation, validation) {
  if (!validation.valid) {
    logger.warn("RECOMMENDATION_REJECTED", { investigationId, claimId, errors: validation.errors });
    return { executed: false, errors: validation.errors };
  }

  const ce = require("./claimEngine");
  const updates = {};

  switch (recommendation.type) {
    case "strengthen_claim":
    case "weaken_claim": {
      if (recommendation.newConfidence != null) {
        updates.confidence = Number(recommendation.newConfidence);
      }
      if (recommendation.newStatus) {
        updates.status = recommendation.newStatus;
      }
      break;
    }

    case "retire_claim": {
      updates.retired = true;
      updates.status = "retired";
      updates.retireRationale = recommendation.retireRationale || null;
      break;
    }

    case "split_claim": {
      // Create new claims for each split statement
      const newClaims = [];
      for (const stmt of (recommendation.splitStatements || [])) {
        const nc = await ce.createClaim({
          investigationId,
          statement: stmt,
          confidence: (claim.confidence || 0.5) * 0.9,
          findings: claim.findings || [],
          evidenceIds: claim.evidenceIds || [],
          questions: claim.questions || [],
          specialists: claim.specialists || [],
          domain: claim.domain,
          metadata: { ...(claim.metadata || {}), splitFrom: claimId }
        });
        newClaims.push(nc);

        // Record relationship
        await ce.relateClaims(investigationId, nc.claimId, claimId, "derived_from");
      }
      updates.retired = true;
      updates.status = "split";
      updates.splitInto = newClaims.map((nc) => nc.claimId);
      break;
    }

    case "merge_claims": {
      // Merge targets into this claim
      const allEvidence = new Set(claim.evidenceIds || []);
      const allFindings = new Set(claim.findings || []);
      const allSpecialists = new Set(claim.specialists || []);
      const allQuestions = new Set(claim.questions || []);

      for (const tid of (recommendation.targetClaimIds || [])) {
        const tc = await ce.getClaim(investigationId, tid);
        if (!tc) continue;
        for (const eid of (tc.evidenceIds || [])) allEvidence.add(eid);
        for (const fid of (tc.findings || [])) allFindings.add(fid);
        for (const s of (tc.specialists || [])) allSpecialists.add(s);
        for (const q of (tc.questions || [])) allQuestions.add(q);

        await ce.updateClaim(investigationId, tid, { retired: true, status: "merged", mergeInto: claimId });
        await ce.relateClaims(investigationId, tid, claimId, "merged_into");
      }

      updates.evidenceIds = [...allEvidence];
      updates.findings = [...allFindings];
      updates.specialists = [...allSpecialists];
      updates.questions = [...allQuestions];

      if (recommendation.newConfidence != null) {
        updates.confidence = Number(recommendation.newConfidence);
      }
      if (recommendation.mergedStatement) {
        updates.statement = recommendation.mergedStatement;
      }
      break;
    }

    case "investigate_contradiction": {
      await ce.relateClaims(investigationId, claimId, recommendation.contradictionClaimId, "contradicts");
      break;
    }

    case "gather_evidence":
    case "create_follow_up_question": {
      // These are advisory — record the recommendation but make no claim changes
      // The investigation engine will pick up the follow-up question
      break;
    }
  }

  // Apply updates if any
  if (Object.keys(updates).length > 0) {
    const updated = await ce.updateClaim(investigationId, claimId, updates);
    logger.info("RECOMMENDATION_EXECUTED", {
      investigationId,
      claimId,
      type: recommendation.type,
      updates: Object.keys(updates)
    });
    return { executed: true, updatedClaim: updated };
  }

  return { executed: true, updatedClaim: null };
}

async function getRecommendationHistory(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("recommendationHistory")
    .collection("entries")
    .orderBy("createdAt", "desc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function recordRecommendation(investigationId, claimId, recommendation, validation, executionResult) {
  const ref = db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("recommendationHistory")
    .collection("entries")
    .doc();

  const entry = {
    entryId: ref.id,
    claimId,
    recommendation,
    validation,
    executionResult,
    createdAt: FieldValue.serverTimestamp()
  };

  await ref.set(entry);
  return entry;
}

module.exports = {
  validateRecommendation,
  executeValidatedRecommendation,
  getRecommendationHistory,
  recordRecommendation,
  VALID_RECOMMENDATION_TYPES
};
