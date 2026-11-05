/* ============================================
   SHERLOCK — Report Construction Model
   Autonomous Report Assembly with Agent Decisions
   ============================================ */

import { normalizeSpecialistId, specialistIdentity } from "./specialistIdentity.js";
import { buildInvestigationGraph, resetGraphState } from "./investigationGraph.js";
import { createGraphService } from "./investigationGraphService.js";
import { createTraceCache, buildConclusionTrace, buildFindingTrace, buildContradictionTrace, buildRecommendationTrace } from "./reasoningTraceModel.js";

/**
 * Section definition with agent assignment and evaluation criteria
 */
export const REPORT_SECTIONS = Object.freeze([
  {
    id: "summary",
    title: "Executive Summary",
    icon: "fa-solid fa-file-lines",
    responsibleAgent: "theco",
    description: "High-level narrative of investigation findings and conclusion",
    evaluationCriteria: "synthesis.summary available with sufficient confidence",
    visualization: false,
    weight: 10
  },
  {
    id: "findings",
    title: "Key Findings",
    icon: "fa-solid fa-magnifying-glass",
    responsibleAgent: "watson",
    description: "Structured findings with evidence support and confidence ratings",
    evaluationCriteria: "synthesis.keyFindings or structuredFindings with supporting evidence",
    visualization: false,
    weight: 9
  },
  {
    id: "relationships",
    title: "Relationship Network",
    icon: "fa-solid fa-sitemap",
    responsibleAgent: "evidence_association_specialist",
    description: "Entity relationships and communication patterns",
    evaluationCriteria: "Multiple linked entities with interaction evidence",
    visualization: true,
    visualizationType: "relationshipGraph",
    weight: 8
  },
  {
    id: "timeline",
    title: "Timeline Summary",
    icon: "fa-solid fa-timeline",
    responsibleAgent: "evidence_association_specialist",
    description: "Chronological sequence of key events and milestones",
    evaluationCriteria: "Events spanning sufficient time range with temporal density",
    visualization: true,
    visualizationType: "timelineGraph",
    weight: 7
  },
  {
    id: "evidenceDistribution",
    title: "Evidence Distribution",
    icon: "fa-solid fa-chart-pie",
    responsibleAgent: "smith",
    description: "Artifact composition and source quality analysis",
    evaluationCriteria: "Sufficient evidence diversity across types and sources",
    visualization: true,
    visualizationType: "evidenceDistributionChart",
    weight: 6
  },
  {
    id: "contradictions",
    title: "Contradiction Analysis",
    icon: "fa-solid fa-scale-unbalanced",
    responsibleAgent: "reasoning_specialist",
    description: "Conflicting evidence and alternative hypothesis evaluation",
    evaluationCriteria: "Structured contradictions or disputed claims present",
    visualization: false,
    weight: 5
  },
  {
    id: "recommendations",
    title: "Recommendations",
    icon: "fa-solid fa-list-check",
    responsibleAgent: "theco",
    description: "Actionable next steps based on investigation outcomes",
    evaluationCriteria: "synthesis.recommendations with clear basis",
    visualization: false,
    weight: 4
  },
  {
    id: "confidence",
    title: "Confidence & Evidence Quality",
    icon: "fa-solid fa-shield-halved",
    responsibleAgent: "sherlock",
    description: "Overall confidence assessment with evidence quality breakdown",
    evaluationCriteria: "synthesis.confidence or evidenceQuality available",
    visualization: false,
    weight: 3
  },
  {
    id: "conclusion",
    title: "Grounded Conclusion",
    icon: "fa-solid fa-award",
    responsibleAgent: "sherlock",
    description: "Final investigative conclusion with supporting rationale",
    evaluationCriteria: "synthesis.conclusion with structured trace available",
    visualization: false,
    weight: 2
  }
]);

/**
 * Decision states for agent evaluation
 */
export const DECISION_STATES = Object.freeze({
  PENDING: { key: "PENDING", label: "Waiting for evaluation", icon: "fa-solid fa-clock" },
  EVALUATING: { key: "EVALUATING", label: "Evaluating evidence", icon: "fa-solid fa-magnifying-glass" },
  DECIDED_INCLUDE: { key: "DECIDED_INCLUDE", label: "Include in report", icon: "fa-solid fa-check" },
  DECIDED_EXCLUDE: { key: "DECIDED_EXCLUDE", label: "Exclude from report", icon: "fa-solid fa-xmark" },
  GENERATING: { key: "GENERATING", label: "Generating section", icon: "fa-solid fa-pen-to-square" },
  COMPLETE: { key: "COMPLETE", label: "Section complete", icon: "fa-solid fa-file-circle-check" }
});

/**
 * Agent evaluation criteria by specialist
 */
const AGENT_EVALUATORS = {
  smith: evaluateLestradeDecision,
  evidence_association_specialist: evaluateWigginsDecision,
  watson: evaluateMycroftDecision,
  theco: evaluateMycroftDecision,
  reasoning_specialist: evaluateReasoningDecision,
  timeline_specialist: evaluateTimelineDecision,
  claim_specialist: evaluateClaimDecision,
  sherlock: evaluateSherlockDecision
};

/**
 * Evaluate Lestrade's decision for evidence-related sections
 */
function evaluateLestradeDecision(synthesis, data, section) {
  const evidence = Array.isArray(data?.evidence) ? data.evidence : [];
  const evidenceTypes = new Set(evidence.map(e => e.type).filter(Boolean));
  const sourceCount = new Set(evidence.map(e => e.sourceId).filter(Boolean)).size;
  
  if (section.id === "evidenceDistribution") {
    const hasDiversity = evidenceTypes.size >= 3 && sourceCount >= 2;
    return {
      include: hasDiversity,
      reason: hasDiversity 
        ? `Evidence spans ${evidenceTypes.size} types from ${sourceCount} sources. Distribution analysis provides investigative context.`
        : `Evidence lacks diversity (${evidenceTypes.size} types, ${sourceCount} sources). Distribution chart would exaggerate significance.`,
      confidence: hasDiversity ? "High" : "Moderate",
      evidenceCount: evidence.length
    };
  }
  
  return { include: false, reason: "Not Lestrade's responsibility", confidence: "N/A" };
}

/**
 * Evaluate Wiggins' decision for relationship/timeline sections
 */
function evaluateWigginsDecision(synthesis, data, section) {
  const findings = Array.isArray(data?.findings) ? data.findings : [];
  const claims = Array.isArray(data?.claims) ? data.claims : [];
  const evidence = Array.isArray(data?.evidence) ? data.evidence : [];
  
  // Count linked entities
  const entityRefs = new Set();
  for (const f of findings) {
    if (f.entities) { for (const entity of f.entities) entityRefs.add(entity); }
    if (f.participants) { for (const p of f.participants) entityRefs.add(p); }
  }
  for (const c of claims) {
    if (c.entities) { for (const entity of c.entities) entityRefs.add(entity); }
  }
  
  if (section.id === "relationships") {
    const hasComplexRelationships = entityRefs.size >= 3 && findings.length >= 1;
    return {
      include: hasComplexRelationships,
      reason: hasComplexRelationships
        ? `Detected ${entityRefs.size} linked entities across ${findings.length} findings. Relationship network communicates interactions more effectively than prose.`
        : `Insufficient entity complexity (${entityRefs.size} entities). Narrative summary preferred over graph.`,
      confidence: hasComplexRelationships ? "High" : "Moderate",
      entityCount: entityRefs.size
    };
  }
  
  if (section.id === "timeline") {
    const events = Array.isArray(data?.tasks) ? data.tasks : [];
    const timeSpan = events.length > 1 ? calculateTimeSpan(events) : 0;
    const hasTemporalDepth = events.length >= 2 && timeSpan > 86400000; // > 1 day
    return {
      include: hasTemporalDepth,
      reason: hasTemporalDepth
        ? `Events span ${msToHumanDuration(timeSpan)} with ${events.length} milestones. Visualization provides higher information density than narrative.`
        : `Events span only ${msToHumanDuration(timeSpan)} with ${events.length} milestones. Timeline graph would reduce readability.`,
      confidence: hasTemporalDepth ? "High" : "Moderate",
      eventCount: events.length,
      timeSpan
    };
  }
  
  return { include: false, reason: "Not Wiggins' responsibility", confidence: "N/A" };
}

/**
 * Evaluate Mycroft's decision for summary/recommendations/organization
 */
function evaluateMycroftDecision(synthesis, data, section) {
  if (section.id === "summary") {
    const hasSummary = synthesis?.summary && synthesis.summary.length > 100;
    const hasFindings = Array.isArray(synthesis?.keyFindings) && synthesis.keyFindings.length >= 2;
    return {
      include: hasSummary && hasFindings,
      reason: hasSummary && hasFindings
        ? "High-confidence findings available with substantive summary. Executive summary justified."
        : "Summary lacks substance or findings insufficient for executive overview.",
      confidence: hasSummary && hasFindings ? "High" : "Low"
    };
  }
  
  if (section.id === "findings") {
    const hasItems = Array.isArray(synthesis?.keyFindings) && synthesis.keyFindings.length >= 2;
    const hasStructured = Array.isArray(synthesis?.structuredFindings) && synthesis.structuredFindings.length >= 1;
    return {
      include: hasItems && hasStructured,
      reason: hasItems && hasStructured
        ? `${synthesis.keyFindings.length} findings with structured evidence support. Key findings section warranted.`
        : `Insufficient findings (${Array.isArray(synthesis?.keyFindings) ? synthesis.keyFindings.length : 0}) for dedicated section.`,
      confidence: hasItems && hasStructured ? "High" : "Moderate",
      count: Array.isArray(synthesis?.keyFindings) ? synthesis.keyFindings.length : 0
    };
  }
  
  if (section.id === "recommendations") {
    const recs = Array.isArray(synthesis?.recommendations) ? synthesis.recommendations : [];
    const hasBasis = recs.some(r => r.basis);
    return {
      include: recs.length >= 2 && hasBasis,
      reason: recs.length >= 2 && hasBasis
        ? `${recs.length} recommendations with documented basis. Actionable next steps warranted.`
        : `Only ${recs.length} recommendation(s) without clear basis. Recommendations premature.`,
      confidence: recs.length >= 2 && hasBasis ? "High" : "Low"
    };
  }
  
  return { include: false, reason: "Not Mycroft's responsibility", confidence: "N/A" };
}

/**
 * Evaluate Reasoning Specialist's decision for contradictions
 */
function evaluateReasoningDecision(synthesis, data, section) {
  if (section.id === "contradictions") {
    const contradictions = Array.isArray(synthesis?.contradictions) ? synthesis.contradictions : [];
    const structuredContradictions = Array.isArray(synthesis?.structuredContradictions) ? synthesis.structuredContradictions : [];
    const total = contradictions.length + structuredContradictions.length;
    const unresolved = structuredContradictions.filter(c => c.status === "unresolved").length;
    
    return {
      include: total >= 1,
      reason: total >= 1
        ? `${total} contradiction(s) detected (${unresolved} unresolved). Contradiction analysis essential for investigative integrity.`
        : "No contradictions detected. Section excluded to avoid false balance.",
      confidence: total >= 1 ? "High" : "High",
      count: total,
      unresolved
    };
  }
  
  return { include: false, reason: "Not Reasoning Specialist's responsibility", confidence: "N/A" };
}

/**
 * Evaluate Timeline Specialist's decision
 */
function evaluateTimelineDecision(synthesis, data, section) {
  // Already handled by Wiggins for timeline section
  return { include: false, reason: "Delegated to Wiggins for timeline evaluation", confidence: "N/A" };
}

/**
 * Evaluate Claim Specialist's decision
 */
function evaluateClaimDecision(synthesis, data, section) {
  // Claims are integrated into findings
  return { include: false, reason: "Integrated into Key Findings by Mycroft", confidence: "N/A" };
}

/**
 * Evaluate Sherlock's decision for confidence/conclusion
 */
function evaluateSherlockDecision(synthesis, data, section) {
  if (section.id === "confidence") {
    const hasConfidence = synthesis?.confidence != null;
    const hasQuality = synthesis?.evidenceQuality;
    return {
      include: hasConfidence || hasQuality,
      reason: hasConfidence || hasQuality
        ? `Confidence assessment available (${synthesis.confidence || "quality-based"}). Evidence quality transparency required.`
        : "No confidence data available. Cannot generate assessment.",
      confidence: hasConfidence || hasQuality ? "High" : "N/A"
    };
  }
  
  if (section.id === "conclusion") {
    const hasConclusion = synthesis?.conclusion && synthesis.conclusion.length > 50;
    const hasTrace = true; // trace availability checked separately
    return {
      include: hasConclusion && hasTrace,
      reason: hasConclusion && hasTrace
        ? "Grounded conclusion with reasoning trace available. Final conclusion is the investigative product."
        : "Conclusion missing or insufficiently supported. Cannot present as grounded finding.",
      confidence: hasConclusion && hasTrace ? "High" : "Low"
    };
  }
  
  return { include: false, reason: "Not Sherlock's responsibility", confidence: "N/A" };
}

/**
 * Calculate time span of events
 */
function calculateTimeSpan(events) {
  let min = Infinity, max = -Infinity;
  for (const e of events) {
    const ts = e.completedAt || e.updatedAt || e.createdAt;
    if (ts) {
      const ms = ts.toMillis ? ts.toMillis() : new Date(ts).getTime();
      if (ms < min) min = ms;
      if (ms > max) max = ms;
    }
  }
  return max > min ? max - min : 0;
}

/**
 * Format duration to human readable
 */
function msToHumanDuration(ms) {
  if (ms < 60000) return "< 1 minute";
  const hours = Math.floor(ms / 3600000);
  const days = Math.floor(hours / 24);
  if (days > 0) return `${days}d ${hours % 24}h`;
  if (hours > 0) return `${hours}h`;
  return "< 1 hour";
}

/**
 * Main evaluation function - runs all agent evaluations
 */
export function evaluateReportSections(synthesis, data) {
  const decisions = [];
  
  for (const section of REPORT_SECTIONS) {
    const agentId = section.responsibleAgent;
    const evaluator = AGENT_EVALUATORS[agentId];
    const identity = specialistIdentity(agentId);
    
    if (!evaluator) {
      decisions.push({
        sectionId: section.id,
        agentId,
        agentName: identity.displayName,
        agentRole: identity.roleTitle,
        agentColor: identity.color,
        agentIcon: identity.icon,
        state: DECISION_STATES.DECIDED_EXCLUDE,
        reason: "No evaluator defined",
        confidence: "N/A",
        evidenceCount: 0
      });
      continue;
    }
    
    const evaluation = evaluator(synthesis, data, section);
    
    decisions.push({
      sectionId: section.id,
      sectionTitle: section.title,
      sectionIcon: section.icon,
      agentId,
      agentName: identity.displayName,
      agentRole: identity.roleTitle,
      agentColor: identity.color,
      agentIcon: identity.icon,
      state: evaluation.include ? DECISION_STATES.DECIDED_INCLUDE : DECISION_STATES.DECIDED_EXCLUDE,
      reason: evaluation.reason,
      confidence: evaluation.confidence,
      evidenceCount: evaluation.evidenceCount || evaluation.count || evaluation.entityCount || evaluation.eventCount || 0,
      visualization: evaluation.include && section.visualization ? section.visualizationType : null,
      visualizationReason: evaluation.include && section.visualization ? evaluation.reason : null,
      entityCount: evaluation.entityCount || 0,
      timeSpan: evaluation.timeSpan || 0,
      eventCount: evaluation.eventCount || 0,
      metadata: {
        timeSpan: evaluation.timeSpan,
        entityCount: evaluation.entityCount,
        eventCount: evaluation.eventCount,
        unresolved: evaluation.unresolved,
        count: evaluation.count
      }
    });
  }
  
  return decisions;
}

/**
 * Build section content based on agent decisions
 */
export function buildReportSections(synthesis, data, decisions, graphService) {
  const sections = [];
  const traceCache = createTraceCache(synthesis, []);
  
  for (const decision of decisions) {
    if (decision.state !== DECISION_STATES.DECIDED_INCLUDE) continue;
    
    const section = REPORT_SECTIONS.find(s => s.id === decision.sectionId);
    if (!section) continue;
    
    const content = buildSectionContent(section, synthesis, data, decision, graphService, traceCache);
    if (content) {
      sections.push({
        ...section,
        content,
        decision,
        provenance: buildProvenance(decision, section)
      });
    }
  }
  
  return sections;
}

/**
 * Build individual section content
 */
function buildSectionContent(section, synthesis, data, decision, graphService, traceCache) {
  switch (section.id) {
    case "summary":
      return {
        type: "narrative",
        text: synthesis?.summary || null,
        conclusion: synthesis?.conclusion || null
      };
      
    case "findings":
      return {
        type: "findings",
        items: buildStructuredFindings(synthesis, data, traceCache),
        traceAvailable: traceCache && traceCache.hasStructuredFindings()
      };
      
    case "relationships":
      return {
        type: "visualization",
        visualizationType: "relationshipGraph",
        graphService,
        traceAvailable: false
      };
      
    case "timeline":
      return {
        type: "visualization",
        visualizationType: "timelineGraph",
        graphService,
        traceAvailable: false
      };
      
    case "evidenceDistribution":
      return {
        type: "visualization",
        visualizationType: "evidenceDistributionChart",
        data: buildEvidenceDistributionData(data),
        traceAvailable: false
      };
      
    case "contradictions":
      return {
        type: "contradictions",
        items: buildStructuredContradictions(synthesis, traceCache),
        traceAvailable: traceCache && traceCache.hasStructuredContradictions()
      };
      
    case "recommendations":
      return {
        type: "recommendations",
        items: Array.isArray(synthesis?.recommendations) ? synthesis.recommendations.map((r, i) => ({
          id: `rec-${i}`,
          statement: typeof r === "string" ? r : r?.statement || String(r),
          basis: r?.basis || null
        })) : [],
        traceAvailable: traceCache && traceCache.hasStructuredRecommendations()
      };
      
    case "confidence":
      return {
        type: "confidence",
        confidence: synthesis?.confidence,
        evidenceQuality: synthesis?.evidenceQuality,
        traceAvailable: false
      };
      
    case "conclusion":
      return {
        type: "conclusion",
        text: synthesis?.conclusion || null,
        traceAvailable: traceCache && traceCache.hasConclusionTrace()
      };
      
    default:
      return null;
  }
}

/**
 * Build provenance block for section
 */
function buildProvenance(decision, section) {
  return {
    generatedBy: decision.agentName,
    agentRole: decision.agentRole,
    reason: decision.reason,
    confidence: decision.confidence,
    evidenceConsidered: decision.evidenceCount,
    visualization: decision.visualization ? {
      type: decision.visualization,
      reason: decision.visualizationReason
    } : null
  };
}

/**
 * Build structured findings with trace references
 */
function buildStructuredFindings(synthesis, data, traceCache) {
  const structured = Array.isArray(synthesis?.structuredFindings) ? synthesis.structuredFindings : [];
  return structured.map((f, idx) => ({
    id: f.id || `finding-${idx}`,
    statement: f.statement || f,
    confidence: f.confidence != null ? f.confidence : null,
    evidenceCount: Array.isArray(f.supportingEvidence) ? f.supportingEvidence.length : 0,
    conflictingCount: Array.isArray(f.conflictingEvidence) ? f.conflictingEvidence.length : 0,
    sourceSpecialist: f.sourceSpecialist || null,
    traceId: traceCache ? traceCache.getFindingTraceId(f.id) : null
  }));
}

/**
 * Build structured contradictions with trace references
 */
function buildStructuredContradictions(synthesis, traceCache) {
  const structured = Array.isArray(synthesis?.structuredContradictions) ? synthesis.structuredContradictions : [];
  return structured.map((c, idx) => ({
    id: c.id || `contradiction-${idx}`,
    statement: c.statement || c,
    status: c.status || "unresolved",
    confidence: c.confidence != null ? c.confidence : null,
    traceId: traceCache ? traceCache.getContradictionTraceId(c.id) : null
  }));
}

/**
 * Build evidence distribution data for charts
 */
function buildEvidenceDistributionData(data) {
  const evidence = Array.isArray(data?.evidence) ? data.evidence : [];
  const typeCounts = {};
  const sourceCounts = {};
  
  for (const e of evidence) {
    const type = e.type || "unknown";
    typeCounts[type] = (typeCounts[type] || 0) + 1;
    if (e.sourceId) {
      sourceCounts[e.sourceId] = (sourceCounts[e.sourceId] || 0) + 1;
    }
  }
  
  return {
    byType: Object.entries(typeCounts).map(([type, count]) => ({ type, count })),
    bySource: Object.entries(sourceCounts).map(([source, count]) => ({ source, count })),
    total: evidence.length
  };
}

/**
 * Get report construction state summary
 */
export function getConstructionProgress(decisions) {
  const total = decisions.length;
  const evaluated = decisions.filter(d => {
    const key = d.state?.key || d.state;
    return key !== DECISION_STATES.PENDING.key && key !== DECISION_STATES.EVALUATING.key;
  }).length;
  const included = decisions.filter(d => {
    const key = d.state?.key || d.state;
    return key === DECISION_STATES.DECIDED_INCLUDE.key;
  }).length;
  const excluded = decisions.filter(d => {
    const key = d.state?.key || d.state;
    return key === DECISION_STATES.DECIDED_EXCLUDE.key;
  }).length;
  const generating = decisions.filter(d => {
    const key = d.state?.key || d.state;
    return key === DECISION_STATES.GENERATING.key;
  }).length;
  const complete = decisions.filter(d => {
    const key = d.state?.key || d.state;
    return key === DECISION_STATES.COMPLETE.key || key === DECISION_STATES.DECIDED_INCLUDE.key || key === DECISION_STATES.DECIDED_EXCLUDE.key;
  }).length;
  
  return {
    total,
    evaluated,
    included,
    excluded,
    generating,
    complete,
    percentEvaluated: total > 0 ? Math.round((evaluated / total) * 100) : 0,
    percentComplete: total > 0 ? Math.round((complete / total) * 100) : 0,
    isComplete: complete === total && total > 0
  };
}