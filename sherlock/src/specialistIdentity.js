export const EVIDENCE_ASSOCIATION_SPECIALIST_ID = "evidence_association_specialist";

const LEGACY_ALIASES = new Set([
    EVIDENCE_ASSOCIATION_SPECIALIST_ID,
    "47",
    "agent 47",
    "agent47",
    "agent_47",
    "forty_seven",
    "wiggins"
]);

const SPECIALIST_ID_ALIASES = Object.freeze({
    smith: "smith",
    "agent smith": "smith",
    lestrade: "smith",
    theco: "theco",
    mycroft: "theco",
    watson: "watson",
    "dr. watson": "watson",
    sherlock: "sherlock",
    reasoning: "reasoning_specialist",
    reasoning_specialist: "reasoning_specialist",
    timeline: "timeline_specialist",
    timeline_specialist: "timeline_specialist",
    chronos: "chronos",
    claims: "claim_specialist",
    claim_specialist: "claim_specialist"
});

export const SPECIALIST_IDENTITIES = Object.freeze({
    smith: Object.freeze({
        agentId: "smith",
        displayName: "Lestrade",
        roleTitle: "Evidence Integrity Specialist",
        description: "Verifies evidence integrity, provenance, source quality, and contradictions.",
        icon: "fa-solid fa-shield-halved",
        color: "#5ee6a8",
        colorDim: "rgba(94, 230, 168, 0.15)",
        avatarLetter: "L"
    }),
    [EVIDENCE_ASSOCIATION_SPECIALIST_ID]: Object.freeze({
        agentId: EVIDENCE_ASSOCIATION_SPECIALIST_ID,
        displayName: "Wiggins",
        roleTitle: "Evidence Association Specialist",
        description: "Identifies related evidence structures, source groupings, and connections between artifacts.",
        icon: "fa-solid fa-sitemap",
        color: "#d8b85a",
        colorDim: "rgba(216, 184, 90, 0.15)",
        avatarLetter: "W"
    }),
    watson: Object.freeze({
        agentId: "watson",
        displayName: "Mycroft",
        roleTitle: "Investigation Coordinator",
        description: "Coordinates the investigation plan, specialist assignments, and progression toward synthesis.",
        icon: "fa-solid fa-compass",
        color: "#55d6e8",
        colorDim: "rgba(85, 214, 232, 0.15)",
        avatarLetter: "M"
    }),
    theco: Object.freeze({
        agentId: "theco",
        displayName: "Mycroft",
        roleTitle: "Investigation Coordinator",
        description: "Coordinates the investigation plan, specialist assignments, and progression toward synthesis.",
        icon: "fa-solid fa-compass",
        color: "#55d6e8",
        colorDim: "rgba(85, 214, 232, 0.15)",
        avatarLetter: "M"
    }),
    reasoning_specialist: Object.freeze({
        agentId: "reasoning_specialist",
        displayName: "Moriarty & Adler",
        roleTitle: "Reasoning & Challenge Engine",
        description: "Challenges claims, discovers assumptions, tests alternative hypotheses, and stress-tests logic.",
        icon: "fa-solid fa-brain",
        color: "#c084fc",
        colorDim: "rgba(192, 132, 252, 0.15)",
        avatarLetter: "R"
    }),
    timeline_specialist: Object.freeze({
        agentId: "timeline_specialist",
        displayName: "Chronos Specialist",
        roleTitle: "Chronological Sequence Analyst",
        description: "Reconstructs temporal sequences, aligns timestamps across sources, and detects timeline gaps.",
        icon: "fa-solid fa-timeline",
        color: "#f2b84b",
        colorDim: "rgba(242, 184, 75, 0.15)",
        avatarLetter: "C"
    }),
    chronos: Object.freeze({
        agentId: "chronos",
        displayName: "Chronos",
        roleTitle: "Temporal Reconstruction Specialist",
        description: "Maps ingested evidence into a reconstructed timeline and surfaces how evidence came into existence.",
        icon: "fa-solid fa-timeline",
        color: "#f2b84b",
        colorDim: "rgba(242, 184, 75, 0.15)",
        avatarLetter: "C"
    }),
    claim_specialist: Object.freeze({
        agentId: "claim_specialist",
        displayName: "Knowledge Specialist",
        roleTitle: "Claim & Knowledge Synthesizer",
        description: "Formulates atomic claims, tracks confirmation status, and maps directional claim graphs.",
        icon: "fa-solid fa-diagram-project",
        color: "#38bdf8",
        colorDim: "rgba(56, 189, 248, 0.15)",
        avatarLetter: "K"
    }),
    sherlock: Object.freeze({
        agentId: "sherlock",
        displayName: "SHERLOCK",
        roleTitle: "Investigative Conclusion",
        description: "Determines what the evidence establishes and presents the grounded investigative conclusion.",
        icon: "fa-solid fa-magnifying-glass",
        color: "#e8eef7",
        colorDim: "rgba(232, 238, 247, 0.15)",
        avatarLetter: "S"
    })
});

export function normalizeSpecialistId(value) {
    const text = String(value || "").trim();
    const lower = text.toLowerCase();
    if (LEGACY_ALIASES.has(lower)) return EVIDENCE_ASSOCIATION_SPECIALIST_ID;
    return SPECIALIST_ID_ALIASES[lower] || text;
}

export function specialistIdentity(value) {
    const agentId = normalizeSpecialistId(value);
    return SPECIALIST_IDENTITIES[agentId] || {
        agentId,
        displayName: agentId ? agentId.charAt(0).toUpperCase() + agentId.slice(1) : "Specialist",
        roleTitle: "Specialist",
        description: "Assigned specialist node in SHERLOCK investigation network.",
        icon: "fa-solid fa-user-gear",
        color: "#9aabbf",
        colorDim: "rgba(154, 171, 191, 0.15)",
        avatarLetter: agentId ? agentId.charAt(0).toUpperCase() : "?"
    };
}
