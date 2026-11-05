/* ============================================
   SHERLOCK — Live Report Construction UI
   Displays autonomous agent decisions and progressive report assembly
   ============================================ */

import { switchToWorkspace, switchToTab } from "./navigation.js";
import { specialistIdentity } from "./specialistIdentity.js";
import { REPORT_SECTIONS, DECISION_STATES, evaluateReportSections, buildReportSections, getConstructionProgress } from "./reportConstructionModel.js";

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) {
        if (Array.isArray(text)) {
            text.forEach(child => {
                if (child instanceof Node) node.append(child);
            });
        } else {
            node.textContent = text;
        }
    }
    return node;
}

function icon(className) {
    const i = document.createElement("i");
    i.className = className;
    return i;
}

function formatDuration(ms) {
    if (!ms) return "";
    const seconds = Math.floor(ms / 1000);
    if (seconds < 60) return `${seconds}s`;
    const minutes = Math.floor(seconds / 60);
    if (minutes < 60) return `${minutes}m`;
    const hours = Math.floor(minutes / 60);
    return `${hours}h ${minutes % 60}m`;
}

export function createReportConstruction({ root }) {
    let currentData = null;
    let currentDecisions = [];
    let currentSections = [];
    let isConstructing = false;
    let constructionStartTime = null;
    let currentStep = 0;
    const totalSteps = REPORT_SECTIONS.length;
    let unsubscribe = null;

    // State for progressive display
    const sectionState = new Map(); // sectionId -> { state, content, decision, startTime, completeTime }

    const container = el("div", "report-construction");
    root.append(container);

    function render() {
        if (!currentData) {
            container.innerHTML = "";
            container.append(renderEmptyState());
            return;
        }

        container.innerHTML = "";
        
        // Header with progress
        container.append(renderHeader());
        
        // Agent decision timeline
        container.append(renderAgentTimeline());
        
        // Report sections being built
        container.append(renderReportSections());
    }

    function renderEmptyState() {
        const state = el("div", "rc-empty-state");
        state.append(
            icon("fa-solid fa-file-circle-plus rc-empty-icon"),
            el("div", "rc-empty-title", "No Investigation Data"),
            el("div", "rc-empty-desc", "Complete an investigation to begin autonomous report construction.")
        );
        return state;
    }

    function renderHeader() {
        const progress = getConstructionProgress(currentDecisions);
        const header = el("div", "rc-header");
        
        const titleRow = el("div", "rc-header-row");
        titleRow.append(
            icon("fa-solid fa-file-lines rc-header-icon"),
            (() => {
                const titles = el("div", "rc-header-titles");
                titles.append(
                    el("div", "rc-header-label", "Investigation Report"),
                    el("div", "rc-header-subtitle", "Autonomous construction in progress")
                );
                return titles;
            })()
        );
        
        const progressRow = el("div", "rc-progress-row");
        const progressBar = el("div", "rc-progress-bar");
        const progressFill = el("div", "rc-progress-fill");
        progressFill.style.width = `${progress.percentComplete}%`;
        progressBar.append(progressFill);
        
        const progressText = el("div", "rc-progress-text");
        if (isConstructing) {
            const elapsed = Date.now() - constructionStartTime;
            progressText.textContent = `Building… ${progress.included}/${progress.total} sections • ${formatDuration(elapsed)}`;
        } else if (progress.isComplete) {
            progressText.textContent = `Complete — ${progress.included} sections generated`;
        } else {
            progressText.textContent = `${progress.evaluated}/${progress.total} evaluated`;
        }
        
        progressRow.append(progressBar, progressText);
        header.append(titleRow, progressRow);
        return header;
    }

    function renderAgentTimeline() {
        const timeline = el("div", "rc-agent-timeline");
        const header = el("div", "rc-timeline-header");
        header.append(
            icon("fa-solid fa-users-cog"),
            el("span", "rc-timeline-title", "Agent Decisions"),
            el("span", "rc-timeline-subtitle", "Each agent evaluates evidence and decides what belongs in the report")
        );
        timeline.append(header);

        const list = el("div", "rc-decision-list");
        
        for (const decision of currentDecisions) {
            const section = REPORT_SECTIONS.find(s => s.id === decision.sectionId);
            if (!section) continue;
            
            list.append(renderDecisionCard(decision, section));
        }
        
        timeline.append(list);
        return timeline;
    }

    function renderDecisionCard(decision, section) {
        const card = el("div", `rc-decision-card rc-decision--${decision.state.key.toLowerCase()}`);
        card.dataset.sectionId = decision.sectionId;
        
        const header = el("div", "rc-decision-header");
        
        // Agent avatar
        const avatar = el("div", "rc-agent-avatar");
        avatar.style.backgroundColor = decision.agentColor || "#888";
        avatar.textContent = decision.agentName?.charAt(0) || "?";
        header.append(avatar);
        
        // Agent info
        const agentInfo = el("div", "rc-agent-info");
        agentInfo.append(
            el("div", "rc-agent-name", decision.agentName),
            el("div", "rc-agent-role", decision.agentRole)
        );
        header.append(agentInfo);
        
        // Status badge
        const stateInfo = DECISION_STATES[decision.state.key] || DECISION_STATES.PENDING;
        const statusBadge = el("div", `rc-decision-status rc-status--${decision.state.key.toLowerCase()}`);
        statusBadge.append(icon(stateInfo.icon), el("span", null, stateInfo.label));
        header.append(statusBadge);
        
        card.append(header);
        
        // Reasoning
        if (decision.reason) {
            const reasoning = el("div", "rc-decision-reasoning");
            reasoning.append(
                el("div", "rc-reasoning-label", "Reasoning"),
                el("div", "rc-reasoning-text", decision.reason)
            );
            if (decision.confidence && decision.confidence !== "N/A") {
                reasoning.append(el("div", "rc-reasoning-confidence", `Confidence: ${decision.confidence}`));
            }
            card.append(reasoning);
        }
        
        // Evidence count
        if (decision.evidenceCount > 0) {
            const evidence = el("div", "rc-decision-evidence");
            evidence.append(
                icon("fa-solid fa-database"),
                el("span", null, `${decision.evidenceCount} evidence item${decision.evidenceCount !== 1 ? "s" : ""} considered`)
            );
            card.append(evidence);
        }
        
        // Visualization preview
        if (decision.visualization) {
            const viz = el("div", "rc-decision-visualization");
            viz.append(
                icon("fa-solid fa-chart-line"),
                el("span", "rc-viz-type", decision.visualization.replace(/([A-Z])/g, " $1").trim()),
                el("span", "rc-viz-reason", decision.visualizationReason || "")
            );
            card.append(viz);
        }
        
        return card;
    }

    function renderReportSections() {
        const sectionsContainer = el("div", "rc-report-sections");
        const header = el("div", "rc-sections-header");
        header.append(
            icon("fa-solid fa-clipboard-list"),
            el("span", null, "Report Sections")
        );
        sectionsContainer.append(header);

        const grid = el("div", "rc-sections-grid");
        
        for (const section of REPORT_SECTIONS) {
            const decision = currentDecisions.find(d => d.sectionId === section.id);
            const state = sectionState.get(section.id) || { state: "pending" };
            
            grid.append(renderSectionCard(section, decision, state));
        }
        
        sectionsContainer.append(grid);
        return sectionsContainer;
    }

    function renderSectionCard(section, decision, state) {
        const card = el("div", `rc-section-card rc-section--${state.state || "pending"}`);
        card.dataset.sectionId = section.id;
        
        const header = el("div", "rc-section-header");
        header.append(
            icon(section.icon),
            el("div", "rc-section-title", section.title)
        );
        
        // Status indicator
        let statusClass = "rc-section-status--pending";
        let statusText = "Waiting…";
        if (state.state === "evaluating") {
            statusClass = "rc-section-status--evaluating";
            statusText = "Evaluating…";
        } else if (state.state === "included") {
            statusClass = "rc-section-status--included";
            statusText = "Included";
        } else if (state.state === "excluded") {
            statusClass = "rc-section-status--excluded";
            statusText = "Excluded";
        } else if (state.state === "generating") {
            statusClass = "rc-section-status--generating";
            statusText = "Generating…";
        } else if (state.state === "complete") {
            statusClass = "rc-section-status--complete";
            statusText = "Complete";
        }
        
        const status = el("div", `rc-section-status ${statusClass}`, statusText);
        header.append(status);
        card.append(header);
        
        // Description
        card.append(el("div", "rc-section-desc", section.description));
        
        // Provenance (shown when included/complete)
        if (decision && (decision.state === DECISION_STATES.DECIDED_INCLUDE || state.state === "complete")) {
            const provenance = el("div", "rc-section-provenance");
            provenance.append(
                el("div", "rc-provenance-label", "Generated by"),
                (() => {
                    const agent = el("div", "rc-provenance-agent");
                    agent.append(
                        icon(decision.agentIcon || "fa-solid fa-user"),
                        el("span", null, decision.agentName)
                    );
                    return agent;
                })(),
                el("div", "rc-provenance-reason", decision.reason)
            );
            if (decision.visualization) {
                provenance.append(
                    (() => {
                        const viz = el("div", "rc-provenance-viz");
                        viz.append(
                            icon("fa-solid fa-chart-bar"),
                            el("span", null, `Visualization: ${decision.visualization}`)
                        );
                        return viz;
                    })()
                );
            }
            card.append(provenance);
        }
        
        // Content preview when complete
        if (state.state === "complete" && state.content) {
            const contentPreview = el("div", "rc-section-content-preview");
            contentPreview.append(renderSectionContentPreview(section, state.content));
            card.append(contentPreview);
        }
        
        return card;
    }

    function renderSectionContentPreview(section, content) {
        const preview = el("div", "rc-content-preview");
        
        switch (content.type) {
            case "narrative":
                if (content.text) {
                    preview.append(
                        el("div", "rc-preview-label", "Executive Summary"),
                        el("p", "rc-preview-text", content.text.substring(0, 300) + (content.text.length > 300 ? "…" : ""))
                    );
                }
                if (content.conclusion) {
                    preview.append(
                        el("div", "rc-preview-label", "Conclusion"),
                        el("p", "rc-preview-text", content.conclusion.substring(0, 300) + (content.conclusion.length > 300 ? "…" : ""))
                    );
                }
                break;
                
            case "findings":
                if (content.items && content.items.length) {
                    preview.append(el("div", "rc-preview-label", `${content.items.length} findings`));
                    const list = el("div", "rc-preview-findings");
                    for (const f of content.items.slice(0, 3)) {
                        list.append(el("div", "rc-preview-finding", f.statement.substring(0, 150)));
                    }
                    if (content.items.length > 3) {
                        list.append(el("div", "rc-preview-more", `+ ${content.items.length - 3} more`));
                    }
                    preview.append(list);
                }
                break;
                
            case "visualization":
                preview.append(
                    el("div", "rc-preview-label", "Interactive Visualization"),
                    (() => {
                        const viz = el("div", "rc-preview-viz");
                        viz.append(
                            icon("fa-solid fa-chart-area"),
                            el("span", null, `${content.visualizationType.replace(/([A-Z])/g, " $1").trim()} ready`)
                        );
                        return viz;
                    })()
                );
                break;
                
            case "contradictions":
                if (content.items && content.items.length) {
                    preview.append(el("div", "rc-preview-label", `${content.items.length} contradiction${content.items.length !== 1 ? "s" : ""}`));
                    const list = el("div", "rc-preview-contradictions");
                    for (const c of content.items.slice(0, 3)) {
                        list.append(el("div", "rc-preview-contradiction", c.statement.substring(0, 150)));
                    }
                    preview.append(list);
                }
                break;
                
            case "recommendations":
                if (content.items && content.items.length) {
                    preview.append(el("div", "rc-preview-label", `${content.items.length} recommendation${content.items.length !== 1 ? "s" : ""}`));
                    const list = el("div", "rc-preview-recommendations");
                    for (const r of content.items.slice(0, 3)) {
                        list.append(el("div", "rc-preview-recommendation", r.statement.substring(0, 150)));
                    }
                    preview.append(list);
                }
                break;
                
            case "confidence":
                preview.append(
                    el("div", "rc-preview-label", "Confidence Assessment"),
                    el("div", "rc-preview-confidence", content.confidence ? `${Math.round(content.confidence * 100)}%` : "Not rated")
                );
                break;
                
            case "conclusion":
                if (content.text) {
                    preview.append(
                        el("div", "rc-preview-label", "Grounded Conclusion"),
                        el("p", "rc-preview-text", content.text.substring(0, 300) + (content.text.length > 300 ? "…" : ""))
                    );
                }
                break;
        }
        
        return preview;
    }

    /**
     * Start the autonomous report construction
     */
    function startConstruction(data) {
        currentData = data;
        isConstructing = true;
        constructionStartTime = Date.now();
        currentStep = 0;
        
        // Reset section states
        sectionState.clear();
        for (const section of REPORT_SECTIONS) {
            sectionState.set(section.id, { state: "pending" });
        }
        
        // Evaluate all sections
        currentDecisions = evaluateReportSections(data?.synthesis || null, data);
        
        // Build sections for those included
        const graphService = buildGraphServiceForReport(data);
        currentSections = buildReportSections(data?.synthesis || null, data, currentDecisions, graphService);
        
        // Update section states for included sections
        for (const section of currentSections) {
            sectionState.set(section.id, { state: "included", content: section.content });
        }
        
        render();
        startProgressiveReveal();
    }

    function buildGraphServiceForReport(data) {
        const synthesis = data?.synthesis;
        if (!synthesis) return null;
        try {
            resetGraphState();
            const graph = buildInvestigationGraph(synthesis, []);
            return createGraphService(graph);
        } catch {
            return null;
        }
    }

    /**
     * Progressive reveal - simulate agents completing work over time
     */
    async function startProgressiveReveal() {
        const includedSections = REPORT_SECTIONS.filter(s => 
            currentDecisions.some(d => d.sectionId === s.id && d.state === DECISION_STATES.DECIDED_INCLUDE)
        );
        
        for (const section of includedSections) {
            if (!isConstructing) break;
            
            currentStep++;
            
            // Set to generating
            sectionState.set(section.id, { state: "generating" });
            render();
            
            // Simulate work time (realistic based on complexity)
            const workTime = calculateWorkTime(section);
            await delay(workTime);
            
            if (!isConstructing) break;
            
            // Mark complete
            const decision = currentDecisions.find(d => d.sectionId === section.id);
            const builtSection = currentSections.find(s => s.id === section.id);
            sectionState.set(section.id, { 
                state: "complete", 
                content: builtSection?.content,
                completeTime: Date.now()
            });
            render();
            
            // Brief pause between sections
            await delay(300);
        }
        
        isConstructing = false;
        render();
    }

    function calculateWorkTime(section) {
        const baseTime = 800;
        const complexity = section.visualization ? 1.5 : 1;
        return Math.floor(baseTime * complexity + Math.random() * 400);
    }

    function delay(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    /**
     * Set data and start construction
     */
    function setData(data) {
        stop();
        if (data) {
            startConstruction(data);
        } else {
            currentData = null;
            currentDecisions = [];
            currentSections = [];
            sectionState.clear();
            isConstructing = false;
            render();
        }
    }

    function stop() {
        isConstructing = false;
        currentData = null;
    }

    function refresh() {
        if (currentData) {
            startConstruction(currentData);
        }
    }

    render();
    return { setData, refresh, stop };
}