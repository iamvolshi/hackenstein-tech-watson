export const SUGGESTION_DEFINITIONS = [
    {
        id: "summarize-investigation",
        label: "Summarize this investigation",
        prompt: "Summarize this investigation, including key findings, evidence quality, and overall conclusion.",
        contextTypes: ["investigation", "results"],
        condition: (context) => !!(context.investigation?.id),
    },
    {
        id: "explain-confidence",
        label: "Explain confidence",
        prompt: "Explain how the investigation confidence was calculated and what it means.",
        contextTypes: ["results"],
        condition: (context) => {
            const synth = context.data?.synthesis;
            return !!(synth && (synth.confidence != null || synth.evidenceQuality));
        },
    },
    {
        id: "show-contradictions",
        label: "Show contradictory evidence",
        prompt: "What contradictory evidence was found during the investigation?",
        contextTypes: ["investigation", "results"],
        condition: (context) => {
            const synth = context.data?.synthesis;
            const contradictions = synth?.contradictions || synth?.structuredContradictions || [];
            return contradictions.length > 0;
        },
    },
    {
        id: "legal-review",
        label: "Summarize for legal review",
        prompt: "Create a legal review summary of the investigation, focusing on admissible evidence, chain of custody, and conclusive findings.",
        contextTypes: ["results"],
        condition: (context) => {
            const synth = context.data?.synthesis;
            return !!(synth?.summary || synth?.conclusion);
        },
    },
    {
        id: "next-steps",
        label: "What are recommended next steps?",
        prompt: "Based on the investigation results, what are the recommended next actions?",
        contextTypes: ["results"],
        condition: (context) => {
            const recs = context.data?.synthesis?.recommendations || [];
            return recs.length > 0;
        },
    },
    {
        id: "missing-evidence",
        label: "Find missing evidence",
        prompt: "What evidence appears to be missing or insufficient to reach a confident conclusion?",
        contextTypes: ["investigation", "results"],
        condition: (context) => {
            const synth = context.data?.synthesis;
            return !!(synth && synth.confidence != null && synth.confidence < 0.7);
        },
    },
    {
        id: "evidence-status",
        label: "What evidence has been reviewed?",
        prompt: "Show me the status of all evidence in this investigation, including what has been accepted, disputed, or excluded.",
        contextTypes: ["investigation"],
        condition: (context) => {
            const ev = context.data?.evidence;
            return !!(ev && ev.length > 0);
        },
    },
    {
        id: "timeline-events",
        label: "What happened and when?",
        prompt: "Summarize the timeline of key events in this investigation.",
        contextTypes: ["investigation"],
        condition: (context) => {
            const tasks = context.data?.tasks || [];
            const findings = context.data?.findings || [];
            return tasks.length > 0 || findings.length > 0;
        },
    },
    {
        id: "agent-roles",
        label: "What did each specialist find?",
        prompt: "Break down what each investigation specialist discovered and contributed.",
        contextTypes: ["investigation", "results"],
        condition: (context) => {
            const decisions = context.data?.decisions || [];
            const assignments = context.data?.assignments || [];
            return decisions.length > 0 || assignments.length > 0;
        },
    },
    {
        id: "how-to-evidence",
        label: "How do I add more evidence?",
        prompt: "What types of evidence can I upload and how do I add more to this case?",
        contextTypes: ["case"],
        condition: () => true,
    },
    {
        id: "case-progress",
        label: "What is the current case status?",
        prompt: "Summarize the current status of this case, including what has been done and what remains.",
        contextTypes: ["case"],
        condition: (context) => !!(context.investigation?.id),
    },
    {
        id: "start-investigation",
        label: "Start an investigation",
        prompt: "Start a new investigation based on the evidence in this case.",
        contextTypes: ["case"],
        condition: (context) => {
            const ev = context.data?.evidence;
            return !!(ev && ev.length > 0);
        },
    },
];

export function computeContextType(workspace, tab) {
    if (workspace === "case" || workspace === "ingestion") return "case";
    if (workspace === "investigation") return "investigation";
    if (workspace === "results" || workspace === "report" || workspace === "reports" || workspace === "export" || workspace === "exports") return "results";
    if (workspace === "evidence" || workspace === "timeline") return "investigation";
    return "universal";
}

export function generateSuggestions(context = {}) {
    const contextType = computeContextType(context.workspace, context.tab);
    return SUGGESTION_DEFINITIONS
        .filter((s) => {
            if (!s.contextTypes.includes(contextType) && !s.contextTypes.includes("universal")) return false;
            try { return s.condition(context); } catch { return false; }
        })
        .map((s) => ({
            id: s.id,
            label: s.label,
            prompt: s.prompt,
            contextType,
            enabled: true,
        }));
}
