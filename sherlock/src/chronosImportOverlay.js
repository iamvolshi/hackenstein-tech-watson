import {
    INGESTION_STAGES,
    TERMINAL_STATES,
    deriveIngestionOperations,
    selectRestorableOperation
} from "./ingestionProgress.js";
import { getFunctions, httpsCallable } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-functions.js";
import { createIngestionActivityTerminal } from "./ingestionActivityTerminal.js";

const STAGE_COPY = Object.freeze({
    RECEIVING_EVIDENCE: ["Evidence Received", "Transferring evidence into protected storage."],
    STORING_SOURCE: ["Source Stored", "The source package and indexing job are recorded for this case."],
    EXTRACTING_CONTENT: ["Content Extracted", "The Indexer is recovering readable text, structure, and attachments."],
    CREATING_ARTIFACTS: ["Canonical Artifacts", "The Indexer is turning recovered material into canonical evidence artifacts."],
    BUILDING_CHRONOS: ["Temporal Analysis", "The Indexer is ordering recovered evidence into temporal context."],
    COMPLETE: ["Case Ready", "All indexed evidence is ready for investigation."],
    COMPLETE_WITH_WARNINGS: ["Case Ready With Warnings", "Indexing completed, but some recovered material needs review."],
    CHRONOS_FAILED: ["Temporal Analysis Warning", "Timeline construction did not complete. Evidence remains searchable."],
    CHRONOS_TIMED_OUT: ["Temporal Analysis Warning", "Timeline construction stopped responding. Evidence remains searchable."],
    CHRONOS_CANCELLED: ["Temporal Analysis Cancelled", "Timeline construction was cancelled. Evidence remains searchable."],
    FAILED: ["Indexing Failed", "The source could not complete indexing. Please try again."]
});

const STAGE_NAMES = Object.freeze({
    RECEIVING_EVIDENCE: "Evidence Received",
    STORING_SOURCE: "Source Stored",
    EXTRACTING_CONTENT: "Content Extracted",
    CREATING_ARTIFACTS: "Canonical Artifacts",
    BUILDING_CHRONOS: "Temporal Analysis",
    COMPLETE: "Case Ready"
});

const PIPELINE_ROWS = Object.freeze([
    { key: "evidence", icon: "fa-file-shield", label: "Evidence Received", detail: "Source package accepted and scoped to this case." },
    { key: "source", icon: "fa-box-archive", label: "Source Stored", detail: "Original evidence preserved with chain of custody." },
    { key: "content", icon: "fa-align-left", label: "Content Extracted", detail: "Text, message bodies, metadata, and structure recovered." },
    { key: "messages", icon: "fa-comments", label: "Chats Exported", detail: "Conversations and recovered messages prepared for review." },
    { key: "documents", icon: "fa-folder-open", label: "Documents Discovered", detail: "Attachments and embedded files cataloged." },
    { key: "artifacts", icon: "fa-cubes", label: "Canonical Artifacts", detail: "Evidence records created from recovered material." },
    { key: "temporal", icon: "fa-clock-rotate-left", label: "Temporal Events", detail: "Timestamps normalized into chronological context." },
    { key: "chronology", icon: "fa-timeline", label: "Source Chronology", detail: "Recovered events assembled into a case timeline." },
    { key: "search", icon: "fa-magnifying-glass", label: "Search Index", detail: "Indexed material prepared for search and investigation." },
    { key: "export", icon: "fa-file-export", label: "Export Package", detail: "Case evidence and reports prepared for handoff." },
    { key: "ready", icon: "fa-circle-check", label: "Case Ready", detail: "Investigation actions are available." }
]);

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function formatDuration(ms) {
    const totalSeconds = Math.max(0, Math.floor(Number(ms || 0) / 1000));
    const minutes = Math.floor(totalSeconds / 60);
    const seconds = totalSeconds % 60;
    return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

function formatNumber(value) {
    return Math.max(0, Number(value || 0)).toLocaleString();
}

function formatBytes(value) {
    const bytes = Math.max(0, Number(value || 0));
    if (bytes < 1024) return `${bytes} B`;
    const units = ["KB", "MB", "GB"];
    let amount = bytes / 1024;
    let index = 0;
    while (amount >= 1024 && index < units.length - 1) {
        amount /= 1024;
        index += 1;
    }
    return `${amount.toFixed(amount >= 10 ? 0 : 1)} ${units[index]}`;
}

function readDismissed() {
    try {
        return new Set(JSON.parse(sessionStorage.getItem("sherlock.dismissedIngestions") || "[]"));
    } catch {
        return new Set();
    }
}

function saveDismissed(dismissed) {
    try {
        sessionStorage.setItem("sherlock.dismissedIngestions", JSON.stringify([...dismissed].slice(-50)));
    } catch {
        // Session storage is optional; authoritative Firestore recovery still works.
    }
}

function statusFor(stage, operation) {
    const completed = new Set(operation?.completedStages || []);
    const current = operation?.currentStage || "RECEIVING_EVIDENCE";
    const terminal = Boolean(operation?.terminal);
    if (current === "FAILED") return "failed";
    if (current.startsWith("CHRONOS_")) return "warning";
    if (terminal || completed.has(stage) || ["COMPLETE", "COMPLETE_WITH_WARNINGS"].includes(current)) return "complete";
    if (current === stage) return "active";
    return "pending";
}

function stageRailState(stage, operation, resolved) {
    const counts = operation?.counts || {};
    const current = operation?.currentStage || "RECEIVING_EVIDENCE";
    const completed = new Set(operation?.completedStages || []);
    const chronosWarning = String(current).startsWith("CHRONOS_");

    if (resolved?.stateKey === "ready") {
        return "pending";
    }
    if (resolved?.stateKey === "received") {
        return stage === "RECEIVING_EVIDENCE" ? "active" : "pending";
    }

    if (current === "FAILED") {
        if (stage === "COMPLETE") return "pending";
        if (completed.has(stage)) return "complete";
        const failedStage = INGESTION_STAGES.find((entry) => entry !== "COMPLETE" && !completed.has(entry));
        return stage === failedStage ? "failed" : "pending";
    }

    const fileName = String(operation?.fileName || "");
    const hasSource = Boolean(operation?.sourceId || (fileName && !/^no evidence selected$/i.test(fileName)));
    const hasMessages =
        Number(counts.messages || 0) > 0 ||
        Number(counts.conversations || 0) > 0;
    const hasArtifacts = Number(counts.artifacts || 0) > 0;
    const hasTimeline = Number(counts.timelineEvents || 0) > 0;

    if (stage === "RECEIVING_EVIDENCE") {
        return hasSource || completed.has(stage) || current !== "RECEIVING_EVIDENCE"
            ? "complete"
            : "active";
    }
    if (stage === "STORING_SOURCE") {
        return hasSource || completed.has(stage) ? "complete" : "pending";
    }
    if (stage === "EXTRACTING_CONTENT") {
        return hasMessages || hasArtifacts || completed.has(stage)
            ? "complete"
            : current === stage
                ? "active"
                : "pending";
    }
    if (stage === "CREATING_ARTIFACTS") {
        return hasArtifacts || completed.has(stage)
            ? "complete"
            : current === stage
                ? "active"
                : "pending";
    }
    if (stage === "BUILDING_CHRONOS") {
        if (chronosWarning) return "warning";
        return hasTimeline || completed.has(stage)
            ? "complete"
            : current === stage
                ? "active"
                : "pending";
    }
    if (stage === "COMPLETE") {
        return ["COMPLETE", "COMPLETE_WITH_WARNINGS"].includes(current) ? "complete" : "pending";
    }
    return "pending";
}

function derivePipelineStatus(row, operation, resolved) {
    const counts = operation?.counts || {};
    const current = operation?.currentStage || "RECEIVING_EVIDENCE";
    const completed = new Set(operation?.completedStages || []);
    const terminal = Boolean(operation?.terminal);
    const complete = terminal || ["COMPLETE", "COMPLETE_WITH_WARNINGS"].includes(current);
    const stored = completed.has("STORING_SOURCE") || current !== "RECEIVING_EVIDENCE";
    const extracted = completed.has("EXTRACTING_CONTENT") || ["CREATING_ARTIFACTS", "BUILDING_CHRONOS", "COMPLETE", "COMPLETE_WITH_WARNINGS"].includes(current);
    const artifacts = Number(counts.artifacts || 0);
    const messages = Number(counts.messages || 0);
    const conversations = Number(counts.conversations || 0);
    const temporalEvents = Number(counts.timelineEvents || 0);

    if (resolved?.stateKey === "ready") {
        return { state: "pending", value: "Waiting" };
    }
    if (resolved?.stateKey === "received" && row.key === "evidence") {
        return { state: "active", value: resolved.sourceLabel || "Evidence received" };
    }

    switch (row.key) {
        case "evidence":
            return { state: stored ? "complete" : statusFor("RECEIVING_EVIDENCE", operation), value: operation?.fileName || "Waiting" };
        case "source":
            return { state: stored ? "complete" : "pending", value: stored ? "Stored" : "Pending" };
        case "content":
            return { state: extracted ? "complete" : statusFor("EXTRACTING_CONTENT", operation), value: extracted ? "Extracted" : "Pending" };
        case "messages":
            return { state: messages > 0 || conversations > 0 ? "complete" : extracted ? "active" : "pending", value: messages > 0 ? `${formatNumber(messages)} messages` : conversations > 0 ? `${formatNumber(conversations)} conversations` : extracted ? "Discovering" : "Pending" };
        case "documents":
            return { state: extracted ? "complete" : "pending", value: counts.attachments ? `${formatNumber(counts.attachments)} found` : extracted ? "Cataloged" : "Pending" };
        case "artifacts":
            return { state: artifacts > 0 ? "complete" : statusFor("CREATING_ARTIFACTS", operation), value: artifacts > 0 ? `${formatNumber(artifacts)} created` : "Pending" };
        case "temporal":
            return { state: temporalEvents > 0 ? "complete" : statusFor("BUILDING_CHRONOS", operation), value: temporalEvents > 0 ? `${formatNumber(temporalEvents)} identified` : "Pending" };
        case "chronology":
            return { state: complete ? "complete" : current === "BUILDING_CHRONOS" ? "active" : "pending", value: complete ? "Assembled" : current === "BUILDING_CHRONOS" ? "Building" : "Queued" };
        case "search":
            return { state: artifacts > 0 ? "complete" : "pending", value: artifacts > 0 ? "Ready" : "Queued" };
        case "export":
            return { state: complete ? "complete" : "pending", value: complete ? "Available" : "Queued" };
        case "ready":
            return { state: complete ? "complete" : current === "FAILED" ? "failed" : "pending", value: complete ? "Ready" : "Pending" };
        default:
            return { state: "pending", value: "Pending" };
    }
}

function indexerStyles() {
    return `<style id="indexer-operational-style">
#chronos-import-overlay .chronos-import-chamber {
    width: 100%;
    height: auto;
    min-height: clamp(620px, calc(100dvh - 120px), 900px);
    display: grid;
    grid-template-rows: auto auto 1fr auto;
    gap: 0;
    overflow: hidden;
    border: 1px solid rgba(39, 63, 47, .14);
    border-radius: 18px;
    background: linear-gradient(135deg, rgba(255,255,250,.94), rgba(235,232,216,.9));
    color: #191b18;
    box-shadow: 0 24px 70px rgba(35, 38, 28, .10);
}
#chronos-import-overlay .chronos-import-chamber::before { display: none; }
#chronos-import-overlay .chronos-import-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 1rem;
    padding: 1.5rem 1.65rem 1rem;
    border-bottom: 1px solid rgba(52, 64, 48, .12);
}
.indexer-title-lockup h1 {
    margin: 0;
    color: #111;
    font-family: Georgia, 'Times New Roman', serif;
    font-size: clamp(2.3rem, 5vw, 4.7rem);
    font-weight: 500;
    letter-spacing: -.045em;
    line-height: .92;
}
.indexer-title-lockup p { margin: .55rem 0 0; font-size: .95rem; color: #333831; }
.indexer-header-status { display: flex; align-items: center; gap: .85rem; color: #2d332c; font-size: .8rem; }
.indexer-live-pill { display: inline-flex; align-items: center; gap: .4rem; padding: .35rem .8rem; border: 1px solid rgba(39, 80, 55, .17); border-radius: 999px; background: rgba(255,255,255,.62); }
.indexer-live-dot { width: .45rem; height: .45rem; border-radius: 50%; background: #17683c; box-shadow: 0 0 0 3px rgba(23,104,60,.08); }
.indexer-case-label { padding-left: .85rem; border-left: 1px solid rgba(52, 64, 48, .18); white-space: nowrap; }
#chronos-import-overlay .chronos-operation-list { padding: .35rem 1.5rem; background: rgba(232,232,219,.58); border-bottom: 1px solid rgba(52,64,48,.11); }
#chronos-import-overlay .chronos-operation-list button { background: rgba(255,255,250,.72); border-color: rgba(52,64,48,.12); border-radius: 999px; }
#chronos-import-overlay .chronos-operation-list button span { color: #2c312b; }
#chronos-import-overlay .chronos-import-stagebar {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 0;
    padding: 1.25rem 1.5rem 1.1rem;
    border-bottom: 1px solid rgba(52,64,48,.12);
    background: rgba(255,255,250,.55);
}
#chronos-import-overlay .chronos-import-stagebar span {
    position: relative;
    justify-content: center;
    min-height: 58px;
    padding: 1.85rem .4rem 0;
    border-top: 1px solid rgba(52,64,48,.18);
    color: #77796f;
    font-size: .62rem;
    letter-spacing: .04em;
    text-align: center;
}
#chronos-import-overlay .chronos-import-stagebar span i {
    position: absolute;
    top: -.78rem;
    left: 50%;
    transform: translateX(-50%);
    display: grid;
    place-items: center;
    width: 1.65rem;
    height: 1.65rem;
    border-radius: 50%;
    background: #f6f4ea;
    border: 1px solid rgba(52,64,48,.24);
    font-size: .72rem;
}
#chronos-import-overlay .chronos-import-stagebar span.is-active { color: #0f5a45; font-weight: 700; }
#chronos-import-overlay .chronos-import-stagebar span.is-active i { border-color: #0f5a45; color: #0f5a45; box-shadow: 0 0 0 4px rgba(15,90,69,.08); }
#chronos-import-overlay .chronos-import-stagebar span.is-complete { color: #17683c; background: transparent; }
#chronos-import-overlay .chronos-import-stagebar span.is-complete i { background: #17683c; color: white; border-color: #17683c; }
#chronos-import-overlay .chronos-import-stagebar span.is-warning { color: #8b6119; font-weight: 700; }
#chronos-import-overlay .chronos-import-stagebar span.is-warning i { background: #f6e2b8; color: #8b6119; border-color: #b5752c; box-shadow: 0 0 0 4px rgba(181,117,44,.14); }
#chronos-import-overlay .chronos-import-stagebar span.is-failed { color: #9b2a2a; font-weight: 700; }
#chronos-import-overlay .chronos-import-stagebar span.is-failed i { background: #f3d9d9; color: #9b2a2a; border-color: #a54444; box-shadow: 0 0 0 4px rgba(155,42,42,.12); }
#chronos-import-overlay .chronos-import-body {
    min-height: 0;
    display: grid;
    grid-template-columns: minmax(230px, .78fr) minmax(360px, 1.22fr) minmax(310px, 1fr);
    gap: .85rem;
    padding: .85rem 1.25rem;
}
#chronos-import-overlay .chronos-watch-zone,
#chronos-import-overlay .chronos-tree-zone,
#chronos-import-overlay .chronos-events-zone {
    min-width: 0;
    min-height: 0;
    padding: 1rem;
    border: 1px solid rgba(52,64,48,.12);
    border-radius: 14px;
    background: rgba(255,255,250,.72);
    transform: none;
}
#chronos-import-overlay .chronos-watch-zone { justify-content: flex-start; align-items: stretch; border-right: 1px solid rgba(52,64,48,.12); }
.indexer-current-card { display: grid; gap: .85rem; }
#chronos-import-overlay .chronos-watch { width: 130px; margin: .15rem auto .35rem; filter: drop-shadow(0 8px 18px rgba(120,96,40,.18)); }
#chronos-import-overlay .chronos-watch-case { background: #e9e6d7; box-shadow: inset 0 0 0 4px #b6a575, 0 0 0 1px #7e6a35; }
#chronos-import-overlay .chronos-watch-dial { background: radial-gradient(circle, rgba(20,92,70,.09), transparent 56%), #f7f5eb; box-shadow: inset 0 0 18px rgba(28,30,22,.12); }
#chronos-import-overlay .chronos-hand { background: #1f4736; }
#chronos-import-overlay .chronos-hand.second,
#chronos-import-overlay .chronos-watch-dial b { background: #0f6b52; box-shadow: 0 0 8px rgba(15,107,82,.35); }
#chronos-import-overlay .chronos-stage-copy { width: 100%; margin: 0; padding: 0; border-top: 0; text-align: left; }
#chronos-import-overlay .chronos-stage-label { display: block; color: #0f6b52; font-size: .72rem; letter-spacing: .1em; text-transform: uppercase; }
#chronos-import-overlay .chronos-stage-copy p { margin: .35rem 0 0; color: #3e433b; font-size: .86rem; line-height: 1.45; }
.indexer-source-meta { padding: .75rem; border: 1px solid rgba(52,64,48,.10); border-radius: 10px; background: rgba(232,232,219,.58); }
.indexer-source-meta span { display: block; color: #77796f; font-size: .6rem; letter-spacing: .1em; text-transform: uppercase; }
.indexer-source-meta strong { display: block; margin-top: .25rem; color: #181a17; font-size: .9rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.indexer-source-meta small { display: block; margin-top: .25rem; color: #65695f; }
#chronos-import-overlay .chronos-worker-telemetry { width: 100%; grid-template-columns: 1fr; gap: .55rem; margin-top: 0; padding-top: 0; border-top: 0; }
#chronos-import-overlay .chronos-telemetry-item { border-color: rgba(52,64,48,.10); background: rgba(246,246,235,.8); border-radius: 10px; padding: .7rem .75rem; }
#chronos-import-overlay .chronos-telemetry-label { color: #74786f; font-size: .58rem; }
#chronos-import-overlay .chronos-telemetry-value { color: #171a16; font-size: .9rem; }
#chronos-import-overlay .chronos-zone-heading { color: #333831; border-bottom-color: rgba(52,64,48,.15); font-size: .62rem; }
#chronos-import-overlay .chronos-zone-heading b { color: #0f6b52; }
#chronos-import-overlay .chronos-tree-zone { overflow-y: auto; border-right: 1px solid rgba(52,64,48,.12); }
#chronos-import-overlay .chronos-tree { display: grid; gap: .55rem; }
#chronos-import-overlay .chronos-tree-row { display: grid; grid-template-columns: auto 1fr auto; gap: .7rem; align-items: center; padding: .78rem .85rem; border: 1px solid rgba(52,64,48,.11); border-radius: 10px; background: rgba(232,232,219,.56); animation: none; }
#chronos-import-overlay .chronos-tree-row > i { color: #7b7d74; width: 1rem; text-align: center; }
#chronos-import-overlay .chronos-tree-row.is-complete { border-color: rgba(23,104,60,.18); background: rgba(23,104,60,.055); }
#chronos-import-overlay .chronos-tree-row.is-complete > i { color: #17683c; }
#chronos-import-overlay .chronos-tree-row.is-active { border-color: rgba(181,139,67,.35); background: rgba(241,225,190,.62); }
#chronos-import-overlay .chronos-tree-row.is-active > i { color: #9b6c1b; }
#chronos-import-overlay .chronos-tree-row.is-warning { border-color: rgba(181,139,67,.35); background: rgba(241,225,190,.62); }
#chronos-import-overlay .chronos-tree-row.is-failed { border-color: rgba(155,42,42,.28); background: rgba(155,42,42,.06); }
#chronos-import-overlay .chronos-tree-row-label { color: #22251f; font-size: .78rem; font-weight: 700; }
#chronos-import-overlay .chronos-tree-row-subtitle { color: #65695f; font-size: .66rem; }
.indexer-pipeline-status { color: #0f6b52; font-size: .66rem; font-weight: 800; text-transform: uppercase; letter-spacing: .06em; white-space: nowrap; }
.chronos-tree-row.is-active .indexer-pipeline-status { color: #8b6119; }
.chronos-tree-row.is-pending .indexer-pipeline-status { color: #878b82; }
.chronos-tree-row.is-failed .indexer-pipeline-status { color: #9b2a2a; }
#chronos-import-overlay .chronos-events-zone { overflow: hidden; display: flex; flex-direction: column; }
#chronos-import-overlay .chronos-events { min-height: 0; flex: 1; border-radius: 10px; background: rgba(232,232,219,.62); }
#chronos-import-overlay .ingestion-terminal-root { height: 100%; }
#chronos-import-overlay .chronos-status-cards { margin-top: .85rem; }
#chronos-import-overlay .chronos-status-cards-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .5rem; }
.indexer-metric-card { padding: .7rem .75rem; border: 1px solid rgba(52,64,48,.11); border-radius: 10px; background: rgba(255,255,250,.72); }
.indexer-metric-card span { display: block; color: #74786f; font-size: .55rem; letter-spacing: .1em; text-transform: uppercase; }
.indexer-metric-card strong { display: block; margin-top: .25rem; color: #171a16; font-size: 1rem; line-height: 1; }
.indexer-status-summary { grid-column: 1 / -1; display: flex; align-items: center; justify-content: space-between; gap: 1rem; padding: .8rem .9rem; border: 1px solid rgba(23,104,60,.16); border-radius: 10px; background: rgba(23,104,60,.055); color: #243326; font-size: .78rem; }
.indexer-status-summary b { color: #17683c; }
#chronos-import-overlay .chronos-import-footer { display: flex; align-items: center; gap: 1rem; padding: .85rem 1.25rem; border-top: 1px solid rgba(52,64,48,.12); background: rgba(255,255,250,.68); }
#chronos-import-overlay .chronos-import-summary { color: #3e433b; font-size: .76rem; }
#chronos-import-overlay .chronos-import-actions { margin-left: auto; }
#chronos-import-overlay .chronos-operation-timer { color: #65695f; }
#chronos-import-overlay .chronos-import-actions button { border-radius: 4px; border-color: rgba(52,64,48,.18); color: #2d332c; background: rgba(255,255,250,.78); }
#chronos-import-overlay .chronos-import-actions button.primary { color: white; background: #16849a; border-color: #16849a; }
@media (max-width: 1100px) { #chronos-import-overlay .chronos-import-body { grid-template-columns: 1fr; } #chronos-import-overlay .chronos-status-cards-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>`;
}

function indexerMarkup() {
    return `
      ${indexerStyles()}
      <section class="chronos-import-chamber indexer-chamber" aria-label="Indexer evidence reconstruction">
        <header class="chronos-import-header">
          <div class="indexer-title-lockup">
            <h1>INDEXER</h1>
            <p>Evidence Reconstruction in Progress</p>
          </div>
          <div class="indexer-header-status">
            <span class="indexer-live-pill"><i class="indexer-live-dot"></i> Live</span>
            <span class="indexer-case-label" data-field="caseLabel">Case · Active Case</span>
          </div>
        </header>
        <div class="chronos-operation-list hidden" aria-label="Evidence sources"></div>
        <div class="chronos-import-stagebar" aria-label="Indexing stages"></div>
        <div class="chronos-import-body">
          <div class="chronos-watch-zone indexer-compact">
            <div class="indexer-current-card">
              <div class="indexer-ready-head">
                <div class="indexer-instrument-identity">
                  <strong>INDEXER</strong>
                  <span class="indexer-status-chip"><i class="indexer-ready-dot is-ready"></i><b data-field="statusLabel">READY</b></span>
                </div>
              </div>
              <div class="chronos-stage-copy"><span class="chronos-stage-label" data-field="stageTitle">INDEXER READY</span><p data-field="stageCopy">Add evidence and the Indexer will reconstruct the case from the working set.</p></div>
              <div class="chronos-worker-telemetry">
                <div class="indexer-status-row"><span>Source</span><strong data-field="sourceName">No evidence selected</strong></div>
                <div class="indexer-status-row"><span>State</span><strong data-field="currentOperation">Waiting</strong></div>
                <div class="indexer-status-row"><span>Elapsed</span><strong data-field="elapsed">00:00</strong></div>
                <div class="indexer-status-row"><span>Warnings</span><strong data-field="warnings">0</strong></div>
              </div>
              <div class="indexer-instrument-note">
                <span class="indexer-instrument-note-label">NOTE</span>
                <p data-field="instrumentNote">Add evidence to begin reconstruction.</p>
              </div>
              <div class="indexer-watch-field" aria-hidden="true">
                <div class="indexer-watch">
                  <div class="indexer-watch-case"><div class="indexer-watch-dial"><div class="indexer-watch-marks"></div><span class="indexer-watch-hand"></span><b></b></div></div>
                </div>
              </div>
              <div class="indexer-bottom-dock">
                <div class="chronos-status-cards-grid"></div>
              </div>
            </div>
          </div>
          <div class="chronos-tree-zone">
            <div class="chronos-zone-heading"><span>RECONSTRUCTION PIPELINE</span><b>AUTHORITATIVE</b></div>
            <div class="chronos-tree"></div>
            <div class="indexer-center-summary"></div>
          </div>
          <div class="chronos-events-zone">
            <div class="chronos-zone-heading"><span>OPERATIONAL JOURNAL</span><b>ACTIVITY</b></div>
            <div class="chronos-events"><div class="ingestion-terminal-root"></div></div>
          </div>
        </div>
        <div class="chronos-status-announcer sr-only" role="status" aria-live="polite" aria-atomic="true"></div>
        <footer class="chronos-import-footer">
          <div class="chronos-transfer hidden"><span></span><small></small></div>
          <div class="chronos-import-summary">Waiting for evidence processing to begin.</div>
          <div class="chronos-import-actions"><span class="chronos-operation-timer">Elapsed 00:00</span><button type="button" data-action="return">Open Evidence</button><button type="button" data-action="retry" class="hidden">Build Timeline</button><button type="button" data-action="enter" class="primary hidden">View Summary</button></div>
        </footer>
        <div class="chronos-import-pill hidden" role="status" aria-hidden="true"><span></span><b></b></div>
      </section>`;
}

function buildRoot() {
    const overlay = document.getElementById("chronos-import-overlay");
    const renderTarget = document.getElementById("chronos-persistent-root") || overlay;
    if (!renderTarget) {
        console.error("[INDEXER] Missing mount target");
        return null;
    }
    renderTarget.innerHTML = indexerMarkup();
    return overlay || renderTarget;
}

export function initChronosImportOverlay({ onEnterPocketWatch, onReturnMissionControl, onViewResults } = {}) {
    const root = buildRoot();
    if (!root) return;
    const isPersistent = root.id === "chronos-import-overlay";
    const chamber = root.querySelector(".chronos-import-chamber");
    const pill = root.querySelector(".chronos-import-pill");
    const stageLabel = root.querySelector(".chronos-stage-label");
    const stageCopy = root.querySelector(".chronos-stage-copy p");
    const stagebar = root.querySelector(".chronos-import-stagebar");
    const operationList = root.querySelector(".chronos-operation-list");
    const tree = root.querySelector(".chronos-tree");
    const summary = root.querySelector(".chronos-import-summary");
    const timerLabel = root.querySelector(".chronos-operation-timer");
    const transfer = root.querySelector(".chronos-transfer");
    const announcer = root.querySelector(".chronos-status-announcer");
    const enterButton = root.querySelector('[data-action="enter"]');
    const retryButton = root.querySelector('[data-action="retry"]');
    const workerTelemetry = root.querySelector(".chronos-worker-telemetry");
    const statusCardsGrid = root.querySelector(".chronos-status-cards-grid");
    const centerSummary = root.querySelector(".indexer-center-summary");
    const terminalRoot = root.querySelector(".ingestion-terminal-root");
    const terminal = terminalRoot ? createIngestionActivityTerminal({ root: terminalRoot }) : null;
    const localUploads = new Map();
    const dismissed = readDismissed();
    let latest = {};
    let operations = [];
    let activeOperationId = null;
    let visibleOperationId = null;
    let previousStage = null;
    let previousFocus = null;
    let timerInterval = null;
    let staleRetryInProgress = false;
    const STALLED_LEASE_MS = 5 * 60 * 1000;

    function currentOperation() {
        return operations.find((operation) => operation.operationId === visibleOperationId)
            || operations.find((operation) => operation.operationId === activeOperationId)
            || null;
    }

    function resolveIndexerDisplayState({ currentSource, currentStage, currentOperation, status }) {
        const hasSource = Boolean(currentSource)
            && String(currentSource).trim()
            && String(currentSource).trim() !== "No evidence selected"
            && String(currentSource).trim() !== "Evidence source"
            && String(currentSource).trim() !== "Case waiting";
        const stageKey = String(currentStage || "").toUpperCase();
        const terminal = stageKey === "COMPLETE" || stageKey === "COMPLETE_WITH_WARNINGS";
        const failed = stageKey === "FAILED" || stageKey === "CHRONOS_FAILED" || stageKey === "CHRONOS_TIMED_OUT";
        const receiving = stageKey === "RECEIVING_EVIDENCE";
        const processing = stageKey && !terminal && !failed && !receiving;

        if (status === "stalled") {
            return {
                stateKey: "stalled",
                statusLabel: "NEEDS ATTENTION",
                statusTone: "is-attention",
                stageTitle: "PROCESSING STALLED",
                stageCopy: "The operation has not reported progress. Evidence and events are preserved.",
                sourceLabel: hasSource ? currentSource : "Evidence package received",
                operationLabel: currentOperation || "Waiting",
                footerCopy: "The operation stopped reporting progress. Use retry to recover."
            };
        }
        if (failed) {
            return {
                stateKey: "failed",
                statusLabel: "NEEDS ATTENTION",
                statusTone: "is-attention",
                stageTitle: "INDEXER NEEDS ATTENTION",
                stageCopy: "Indexing stopped. Review the operation log for details.",
                sourceLabel: hasSource ? currentSource : "Evidence package received",
                operationLabel: currentOperation || "Needs attention",
                footerCopy: "Review the operation log for details."
            };
        }
        if (terminal) {
            return {
                stateKey: "complete",
                statusLabel: "COMPLETE",
                statusTone: "is-complete",
                stageTitle: "INDEXING COMPLETE",
                stageCopy: "Evidence is ready for review.",
                sourceLabel: hasSource ? currentSource : "Evidence package received",
                operationLabel: currentOperation || "Case ready",
                footerCopy: "Evidence is ready for review."
            };
        }
        if (!hasSource) {
            return {
                stateKey: "ready",
                statusLabel: "READY",
                statusTone: "is-ready",
                stageTitle: "INDEXER READY",
                stageCopy: "Add evidence and the Indexer will reconstruct the case from the working set.",
                sourceLabel: "No evidence selected",
                operationLabel: "Waiting",
                footerCopy: "Add evidence to begin reconstruction."
            };
        }
        if (receiving) {
            return {
                stateKey: "received",
                statusLabel: "ACTIVE",
                statusTone: "is-active",
                stageTitle: "EVIDENCE RECEIVED",
                stageCopy: "Preparing evidence for indexing.",
                sourceLabel: currentSource,
                operationLabel: currentOperation || "Evidence received",
                footerCopy: "Preparing evidence for indexing."
            };
        }
        return {
            stateKey: "indexing",
            statusLabel: "ACTIVE",
            statusTone: "is-active",
            stageTitle: "INDEXING",
            stageCopy: "Reconstructing the working set.",
            sourceLabel: currentSource,
            operationLabel: currentOperation || "Indexing evidence",
            footerCopy: "Reconstructing the working set."
        };
    }

    function applyResolvedIndexerState(resolved, { caseId } = {}) {
        if (stageLabel) stageLabel.textContent = resolved.stageTitle;
        if (stageCopy) stageCopy.textContent = resolved.stageCopy;
        const sourceNameEl = root.querySelector('[data-field="sourceName"]');
        const sourceCaseEl = root.querySelector('[data-field="sourceCase"]');
        const statusLabelEl = root.querySelector('[data-field="statusLabel"]');
        const statusDot = root.querySelector(".indexer-ready-dot");
        const currentOpEl = workerTelemetry?.querySelector('[data-field="currentOperation"]');
        const instrumentNoteEl = root.querySelector('[data-field="instrumentNote"]');
        if (sourceNameEl) sourceNameEl.textContent = resolved.sourceLabel;
        if (sourceCaseEl) sourceCaseEl.textContent = resolved.stateKey === "ready" ? "Case waiting" : `Case ${caseId || "active case"}`;
        if (statusLabelEl) statusLabelEl.textContent = resolved.statusLabel;
        if (statusDot) {
            statusDot.classList.remove("is-ready", "is-active", "is-complete", "is-attention");
            statusDot.classList.add(resolved.statusTone);
        }
        if (currentOpEl) currentOpEl.textContent = resolved.operationLabel;
        if (instrumentNoteEl) instrumentNoteEl.textContent = resolved.footerCopy;
    }

    function setVisible(show) {
        const operation = currentOperation();
        const shouldShow = isPersistent || show || Boolean(operation);
        root.classList.toggle("hidden", !shouldShow);
        root.classList.toggle("is-expanded", shouldShow);
        root.classList.toggle("is-minimized", false);
        chamber.classList.toggle("hidden", !shouldShow);
        pill.classList.add("hidden");
        root.setAttribute("aria-hidden", shouldShow ? "false" : "true");
    }

    function renderStagebar(operation, resolved) {
        stagebar.innerHTML = "";
        const stages = [...INGESTION_STAGES, "COMPLETE"].filter((stage, index, list) => list.indexOf(stage) === index);
        for (const stage of stages) {
            const label = resolved?.stateKey === "ready" && stage === "RECEIVING_EVIDENCE"
                ? "Waiting for Evidence"
                : STAGE_NAMES[stage] || stage;
            const item = el("span", "", label);
            const state = stageRailState(stage, operation, resolved);
            item.classList.toggle("is-complete", state === "complete");
            item.classList.toggle("is-active", state === "active");
            item.classList.toggle("is-warning", state === "warning");
            item.classList.toggle("is-failed", state === "failed");
            item.classList.toggle("is-pending", state === "pending");
            item.setAttribute("aria-label", `${label}: ${state}`);
            if (state === "complete") item.prepend(el("i", "fa-solid fa-check", ""));
            else if (state === "active") item.prepend(el("i", "fa-solid fa-spinner fa-spin", ""));
            else if (state === "warning") item.prepend(el("i", "fa-solid fa-triangle-exclamation", ""));
            else if (state === "failed") item.prepend(el("i", "fa-solid fa-circle-xmark", ""));
            else item.prepend(el("i", "fa-regular fa-circle", ""));
            stagebar.append(item);
        }
    }

    function renderOperationList() {
        operationList.innerHTML = "";
        const relevant = operations.filter((operation) => !dismissed.has(operation.operationId)).slice(0, 6);
        operationList.classList.toggle("hidden", relevant.length < 2);
        for (const operation of relevant) {
            const button = el("button", operation.operationId === visibleOperationId ? "is-active" : "");
            button.type = "button";
            button.dataset.operationId = operation.operationId;
            button.append(
                el("span", "", operation.fileName || "Evidence source"),
                el("b", "", operation.terminal ? "Ready" : STAGE_NAMES[operation.currentStage] || "Indexing")
            );
            operationList.append(button);
        }
    }

    function renderPipeline(operation, resolved) {
        tree.innerHTML = "";
        for (const rowDef of PIPELINE_ROWS) {
            const status = derivePipelineStatus(rowDef, operation, resolved);
            const row = el("div", `chronos-tree-row indexer-pipeline-row is-${status.state}`);
            const content = el("div", "chronos-tree-row-content");
            let label = rowDef.label;
            let detail = rowDef.detail;
            if (resolved?.stateKey === "ready" && rowDef.key === "evidence") {
                label = "Waiting for evidence";
                detail = "Add evidence to begin reconstruction.";
            }
            content.append(
                el("span", "chronos-tree-row-label", label),
                el("small", "chronos-tree-row-subtitle", detail)
            );
            row.append(
                el("i", `fa-solid ${rowDef.icon}`),
                content,
                el("b", "indexer-pipeline-status", status.value)
            );
            tree.append(row);
        }
    }

    function renderMetrics(operation, resolved) {
        if (!statusCardsGrid) return;
        const counts = operation?.counts || {};
        const messages = Number(counts.messages || 0);
        const conversations = Number(counts.conversations || 0);
        const artifacts = Number(counts.artifacts || 0);
        const temporalEvents = Number(counts.timelineEvents || 0);
        const attachments = Number(counts.attachments || 0);
        const warnings = operation?.warning ? 1 : 0;
        const terminal = ["COMPLETE", "COMPLETE_WITH_WARNINGS"].includes(operation?.currentStage || "");
        const readyState = resolved?.stateKey === "ready";
        const cards = [
            ["Conversations", conversations ? formatNumber(conversations) : "—"],
            ["Messages", messages ? formatNumber(messages) : "—"],
            ["Documents", attachments ? formatNumber(attachments) : readyState ? "—" : "Cataloging"],
            ["Artifacts", artifacts ? formatNumber(artifacts) : "—"],
            ["Temporal Events", temporalEvents ? formatNumber(temporalEvents) : "—"],
            ["Warnings", formatNumber(warnings)],
            ["Elapsed", formatDuration(operation?.elapsedMs)],
            ["Integrity", readyState ? "Waiting" : operation?.currentStage === "FAILED" ? "Failed" : "Maintained"]
        ];
        statusCardsGrid.innerHTML = "";
        for (const [label, value] of cards) {
            const card = el("div", "indexer-metric-card");
            card.append(el("span", "", label), el("strong", "", value));
            statusCardsGrid.append(card);
        }
        const summaryLabel = resolved?.stateKey === "ready"
            ? "READY"
            : resolved?.stateKey === "received"
                ? "EVIDENCE RECEIVED"
                : resolved?.stateKey === "failed"
                    ? "NEEDS ATTENTION"
                    : resolved?.stateKey === "stalled"
                        ? "NEEDS ATTENTION"
                        : terminal ? "CASE READY" : "INDEXING";
        const summaryCopy = resolved?.stateKey === "ready"
            ? "Waiting for evidence. Add evidence to begin reconstruction."
            : resolved?.stateKey === "received"
                ? "Evidence received. Preparing the working set."
                : "Chain of custody maintained. No source files modified.";
        const status = el("div", "indexer-status-summary");
        status.innerHTML = `<span><b>${summaryLabel}</b> · ${summaryCopy}</span><span>${artifacts ? `${formatNumber(artifacts)} artifacts` : "Awaiting artifacts"}</span>`;
        if (centerSummary) centerSummary.replaceChildren(status);
        else statusCardsGrid?.append(status);
    }

    function renderWorkerTelemetry(operation) {
        if (!workerTelemetry) return;
        const elapsedEl = workerTelemetry.querySelector('[data-field="elapsed"]');
        const warningsEl = workerTelemetry.querySelector('[data-field="warnings"]');
        if (elapsedEl) elapsedEl.textContent = formatDuration(operation?.elapsedMs);
        if (warningsEl) warningsEl.textContent = operation?.warning ? "1" : "0";
    }

    function renderLog(operation) {
        if (!terminal) return;
        if (!operation) { terminal.subscribe(null); return; }
        const jobId = operation.operationId || operation.jobId || null;
        terminal.subscribe(jobId);
    }

    function renderIdle() {
        const idleOperation = {
            currentStage: "RECEIVING_EVIDENCE",
            completedStages: [],
            counts: {},
            elapsedMs: 0,
            fileName: "No evidence selected",
            terminal: false
        };
        const resolved = resolveIndexerDisplayState({
            currentSource: "No evidence selected",
            currentStage: "RECEIVING_EVIDENCE",
            currentOperation: null,
            status: null
        });
        applyResolvedIndexerState(resolved);
        root.querySelector('[data-field="caseLabel"]').textContent = "Case · Active Case";
        timerLabel.textContent = "Elapsed 00:00";
        summary.textContent = "Add evidence to begin reconstruction.";
        renderStagebar(idleOperation, resolved);
        renderPipeline(idleOperation, resolved);
        renderMetrics(idleOperation, resolved);
        renderWorkerTelemetry(idleOperation);
        renderLog(null);
        enterButton.classList.add("hidden");
        retryButton.classList.add("hidden");
        setVisible(true);
    }

    function renderOperation(operation) {
        if (!operation) { renderIdle(); return; }
        const [label, copy] = STAGE_COPY[operation.currentStage] || STAGE_COPY.FAILED;
        const stageChanged = previousStage !== operation.currentStage;
        previousStage = operation.currentStage;
        root.dataset.stage = operation.currentStage.toLowerCase();
        const stalled = operation.stalled === true;
        const terminal = ["COMPLETE", "COMPLETE_WITH_WARNINGS"].includes(operation.currentStage);
        const resolved = resolveIndexerDisplayState({
            currentSource: operation.fileName || null,
            currentStage: stalled ? operation.currentStage : operation.currentStage,
            currentOperation: operation.worker?.currentOperation || null,
            status: stalled ? "stalled" : operation.currentStage === "FAILED" ? "failed" : null
        });
        applyResolvedIndexerState(resolved, { caseId: operation.caseId });
        const sourceName = root.querySelector('[data-field="sourceName"]');
        const sourceCase = root.querySelector('[data-field="sourceCase"]');
        const caseLabel = root.querySelector('[data-field="caseLabel"]');
        if (sourceName) sourceName.textContent = resolved.sourceLabel;
        if (sourceCase) sourceCase.textContent = resolved.stateKey === "ready" ? "Case waiting" : `Case ${operation.caseId || "active case"}`;
        if (caseLabel) caseLabel.textContent = `Case · ${operation.caseId || "Active Case"}`;
        timerLabel.textContent = stalled
            ? `Stalled at ${formatDuration(operation.elapsedMs)}`
            : `${operation.terminal ? "Completed in" : "Elapsed"} ${formatDuration(operation.elapsedMs)}`;

        transfer.classList.toggle("hidden", operation.currentStage !== "RECEIVING_EVIDENCE" || !operation.upload);
        if (operation.upload) {
            transfer.querySelector("span").style.width = operation.upload.percentage == null ? "0" : `${operation.upload.percentage}%`;
            transfer.querySelector("small").textContent = `${formatBytes(operation.upload.bytesTransferred)} of ${formatBytes(operation.upload.totalBytes)}${operation.upload.percentage == null ? "" : ` · ${operation.upload.percentage}%`}`;
        }

        renderStagebar(operation, resolved);
        renderOperationList();
        renderPipeline(operation, resolved);
        renderMetrics(operation, resolved);
        renderWorkerTelemetry(operation);
        renderLog(operation);

        if (stalled) {
            summary.textContent = resolved.footerCopy;
        } else if (terminal) {
            summary.textContent = resolved.footerCopy;
        } else if ((operation.currentStage || "").startsWith("CHRONOS_")) {
            summary.textContent = resolved.footerCopy;
        } else if (operation.currentStage === "FAILED") {
            summary.textContent = resolved.footerCopy;
        } else {
            summary.textContent = resolved.footerCopy;
        }

        const showEnter = terminal;
        const showRetry = operation.chronosRetryable && ["CHRONOS_FAILED", "CHRONOS_TIMED_OUT"].includes(operation.currentStage);
        enterButton.classList.toggle("hidden", !showEnter && !stalled);
        enterButton.textContent = stalled ? "Open Evidence" : "View Summary";
        retryButton.classList.toggle("hidden", !showRetry && !stalled);
        retryButton.disabled = staleRetryInProgress;
        retryButton.textContent = stalled ? "Retry Status Check" : "Build Timeline";
        if (stageChanged && announcer) announcer.textContent = `${label}. ${stageCopy.textContent}`;
        setVisible(true);
    }

    function rebuild({ allowRestore = true } = {}) {
        operations = deriveIngestionOperations(latest, [...localUploads.values()]);
        for (const op of operations) {
            if (op.terminal) op.stalled = false;
        }
        if (activeOperationId && !operations.some((operation) => operation.operationId === activeOperationId)) {
            activeOperationId = null;
        }
        if (!visibleOperationId || !operations.some((operation) => operation.operationId === visibleOperationId)) {
            const restored = allowRestore ? selectRestorableOperation(operations, dismissed) : null;
            visibleOperationId = activeOperationId || restored?.operationId || operations[0]?.operationId || null;
        }
        const operation = currentOperation();
        if (!operation) { renderIdle(); return; }
        if (operation.currentStage !== "RECEIVING_EVIDENCE") localUploads.delete(operation.sourceId);
        renderOperation(operation);
    }

    function begin({ fileName, jobId, sourceId, caseId, projectId, totalBytes }) {
        previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
        const startedAt = Date.now();
        localUploads.set(sourceId, {
            fileName,
            jobId,
            sourceId,
            caseId,
            projectId,
            totalBytes: Number(totalBytes || 0),
            bytesTransferred: 0,
            startedAt,
            updatedAt: startedAt
        });
        dismissed.delete(jobId);
        activeOperationId = jobId;
        visibleOperationId = jobId;
        previousStage = null;
        rebuild({ allowRestore: false });
        window.clearInterval(timerInterval);
        timerInterval = window.setInterval(() => {
            const operation = currentOperation();
            if (!operation) return;
            if (operation.terminal) {
                window.clearInterval(timerInterval);
                timerInterval = null;
                return;
            }
            operation.elapsedMs = Math.max(0, Date.now() - operation.startedAt);
            renderWorkerTelemetry(operation);
            timerLabel.textContent = `Elapsed ${formatDuration(operation.elapsedMs)}`;
            if (!operation.stalled && operation.updatedAt > 0 && (Date.now() - operation.updatedAt) > STALLED_LEASE_MS) {
                operation.stalled = true;
                renderOperation(operation);
            }
        }, 1000);
        setVisible(true);
    }

    function updateUpload({ sourceId, bytesTransferred, totalBytes }) {
        const upload = localUploads.get(sourceId);
        if (!upload) return;
        Object.assign(upload, { bytesTransferred, totalBytes, updatedAt: Date.now() });
        rebuild({ allowRestore: false });
    }

    function fail({ sourceId, code = "upload_failed", message }) {
        const upload = localUploads.get(sourceId);
        if (!upload) return;
        latest = {
            ...latest,
            jobs: [...(latest.jobs || []).filter((job) => job.id !== upload.jobId), {
                id: upload.jobId,
                sourceId,
                projectId: upload.projectId,
                fileInfo: { name: upload.fileName },
                status: "failed",
                error: { code, message },
                createdAt: upload.startedAt,
                updatedAt: Date.now()
            }]
        };
        localUploads.delete(sourceId);
        rebuild({ allowRestore: false });
    }

    function record({ stage = "STATUS", message = "", detail = "", timestamp = Date.now() } = {}) {
        terminal?.push({ stage, message, detail, timestamp });
    }

    function hide() {
        if (!isPersistent) root.classList.add("hidden");
    }

    function clearChronosDom() {
        if (stagebar) stagebar.innerHTML = "";
        if (tree) tree.innerHTML = "";
        if (statusCardsGrid) statusCardsGrid.innerHTML = "";
        if (operationList) operationList.innerHTML = "";
        if (summary) summary.textContent = "Waiting for evidence processing to begin.";
    }

    function reset() {
        window.clearInterval(timerInterval);
        timerInterval = null;
        staleRetryInProgress = false;
        localUploads.clear();
        dismissed.clear();
        saveDismissed(dismissed);
        activeOperationId = null;
        visibleOperationId = null;
        previousStage = null;
        latest = {};
        operations = [];
        if (terminal) terminal.subscribe(null);
        if (announcer) announcer.textContent = "";
        root.dataset.stage = "receiving_evidence";
        clearChronosDom();
        renderIdle();
    }

    function closeTo(afterClose) {
        const operation = currentOperation();
        if (operation?.terminal || operation?.stalled) {
            dismissed.add(operation.operationId);
            saveDismissed(dismissed);
        }
        const target = afterClose?.() || previousFocus;
        if (target && typeof target.focus === "function" && document.contains(target)) target.focus({ preventScroll: true });
        previousFocus = null;
    }

    window.addEventListener("sherlock:chronos-state", (event) => {
        latest = event.detail || {};
        rebuild();
    });
    window.addEventListener("sherlock:workspace-reset", () => {
        reset();
    });
    root.querySelector('[data-action="return"]').addEventListener("click", () => {
        closeTo(() => onReturnMissionControl?.());
    });
    enterButton.addEventListener("click", () => {
        const op = currentOperation();
        if (op?.stalled) {
            closeTo(() => onReturnMissionControl?.());
        } else {
            closeTo(() => onViewResults?.() || onEnterPocketWatch?.());
        }
    });
    retryButton.addEventListener("click", async () => {
        const operation = currentOperation();
        if (retryButton.disabled) return;
        if (operation?.stalled) {
            staleRetryInProgress = true;
            retryButton.disabled = true;
            retryButton.textContent = "Rechecking status…";
            setTimeout(() => {
                staleRetryInProgress = false;
                retryButton.disabled = false;
                const current = currentOperation();
                retryButton.textContent = current?.stalled ? "Retry Status Check" : "Build Timeline";
                announcer.textContent = current?.stalled ? "Status unchanged. Processing may still be stalled." : "Status updated.";
                renderOperation(currentOperation());
            }, 3000);
            return;
        }
        if (!operation?.chronosRetryable) return;
        retryButton.disabled = true;
        retryButton.textContent = "Requesting retry…";
        try {
            const retryChronos = httpsCallable(getFunctions(), "retryChronos");
            await retryChronos({
                caseId: operation.caseId,
                projectId: operation.projectId,
                sourceId: operation.sourceId
            });
            retryButton.textContent = "Retry queued";
            announcer.textContent = "Timeline rebuild queued.";
        } catch {
            retryButton.disabled = false;
            retryButton.textContent = "Build Timeline";
            announcer.textContent = "Timeline rebuild is not available for this source.";
        }
    });
    operationList.addEventListener("click", (event) => {
        const button = event.target.closest("[data-operation-id]");
        if (!button) return;
        visibleOperationId = button.dataset.operationId;
        previousStage = null;
        renderOperation(currentOperation());
    });

    renderIdle();

    return { begin, updateUpload, fail, record, hide, reset };
}