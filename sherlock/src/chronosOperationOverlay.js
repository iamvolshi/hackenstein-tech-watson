const COMPLETE_HOLD_MS = 650;

const DEFAULT_STEPS = [
    "Removing evidence",
    "Removing investigations",
    "Removing specialist telemetry",
    "Removing Chronos summaries",
    "Resetting Case"
];

const RESET_STAGE_TO_INDEX = {
    removing_evidence: 0,
    removing_investigations: 1,
    removing_specialist_telemetry: 2,
    removing_chronos_summaries: 3,
    resetting_mission_control: 4
};
const STALE_WORKER_MS = 20000;

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function prefersReducedMotion() {
    return window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
}

function timestampToMs(value) {
    if (!value) return 0;
    if (typeof value.toMillis === "function") return value.toMillis();
    if (typeof value.seconds === "number") return (value.seconds * 1000) + Math.floor((value.nanoseconds || 0) / 1e6);
    if (value instanceof Date) return value.getTime();
    if (typeof value === "number") return value;
    return Date.parse(value) || 0;
}

function formatDuration(ms) {
    const totalSeconds = Math.max(0, Math.floor(Number(ms || 0) / 1000));
    const minutes = Math.floor(totalSeconds / 60);
    const seconds = totalSeconds % 60;
    return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

function count(value) {
    return Number(value || 0).toLocaleString();
}

function buildRoot() {
    const root = el("div", "chronos-import chronos-operation hidden");
    root.id = "chronos-operation-overlay";
    root.setAttribute("role", "dialog");
    root.setAttribute("aria-modal", "true");
    root.setAttribute("aria-labelledby", "chronos-operation-title");
    root.innerHTML = `
      <div class="chronos-import-backdrop"></div>
      <section class="chronos-import-chamber">
        <header class="chronos-import-header">
          <div><span class="chronos-import-eyebrow"><i></i> CHRONOS RECOVERY CHAMBER</span><h1 id="chronos-operation-title">Workspace Reset</h1></div>
          <div class="chronos-operation-controls" aria-label="Workspace reset navigation">
            <button type="button" class="chronos-operation-back" data-action="back"><i class="fa-solid fa-arrow-left"></i> Back</button>
            <button type="button" class="chronos-operation-cancel" data-action="cancel"><i class="fa-solid fa-xmark"></i> Cancel</button>
          </div>
        </header>
        <div class="chronos-import-stagebar"></div>
        <div class="chronos-import-body">
          <div class="chronos-watch-zone">
            <div class="chronos-watch" aria-hidden="true">
              <div class="chronos-watch-bow"></div><div class="chronos-watch-crown"></div>
              <div class="chronos-watch-case"><div class="chronos-watch-dial"><div class="chronos-watch-marks"></div><span class="chronos-hand hour"></span><span class="chronos-hand minute"></span><span class="chronos-hand second"></span><b></b></div></div>
              <div class="chronos-watch-arc"></div>
            </div>
            <div class="chronos-stage-copy"><span class="chronos-stage-label">RESET PREPARED</span><p>Chronos is standing by to dismantle the workspace.</p></div>
          </div>
          <div class="chronos-tree-zone">
            <div class="chronos-zone-heading"><span>CHRONOS FILE SYSTEM</span><b>WORKSPACE RESET</b></div>
            <div class="chronos-source-card"><i class="fa-solid fa-box-archive"></i><div><span>OPERATION</span><strong>Workspace Reset</strong></div></div>
            <div class="chronos-tree" aria-live="polite"></div>
          </div>
          <div class="chronos-events-zone">
            <div class="chronos-zone-heading"><span>OPERATION LOG</span><b>LIVE</b></div><div class="chronos-events" aria-live="polite"></div>
          </div>
        </div>
        <footer class="chronos-import-footer">
          <div class="chronos-import-progress"><span></span></div><div class="chronos-import-summary">Waiting for operation boundary...</div>
          <div class="chronos-import-actions"><span class="chronos-operation-timer">Elapsed 00:00</span></div>
        </footer>
      </section>`;
    document.body.appendChild(root);
    return root;
}

export function initChronosOperationOverlay() {
    const root = document.getElementById("chronos-operation-overlay") || buildRoot();
    const title = root.querySelector("#chronos-operation-title");
    const eyebrow = root.querySelector(".chronos-import-eyebrow");
    const stagebar = root.querySelector(".chronos-import-stagebar");
    const stageLabel = root.querySelector(".chronos-stage-label");
    const stageCopy = root.querySelector(".chronos-stage-copy p");
    const sourceLabel = root.querySelector(".chronos-source-card strong");
    const tree = root.querySelector(".chronos-tree");
    const events = root.querySelector(".chronos-events");
    const summary = root.querySelector(".chronos-import-summary");
    const progressBar = root.querySelector(".chronos-import-progress span");
    const timerLabel = root.querySelector(".chronos-operation-timer");
    const backButton = root.querySelector('[data-action="back"]');
    const cancelButton = root.querySelector('[data-action="cancel"]');

    let steps = [...DEFAULT_STEPS];
    let activeIndex = 0;
    let hiddenTimer = null;
    let operationStartMs = 0;
    let completedElapsedMs = null;
    let latestStatus = null;
    let timerInterval = null;

    function setVisible(show) {
        root.classList.toggle("hidden", !show);
        document.body.classList.toggle("chronos-import-open", show);
    }

    function closeOperation() {
        window.clearTimeout(hiddenTimer);
        window.clearInterval(timerInterval);
        hiddenTimer = null;
        timerInterval = null;
        setVisible(false);
    }

    backButton?.addEventListener("click", closeOperation);
    cancelButton?.addEventListener("click", closeOperation);
    root.querySelector(".chronos-import-backdrop")?.addEventListener("click", closeOperation);
    root.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            event.preventDefault();
            closeOperation();
        }
    });

    function progressFor(index, completed = false) {
        if (!steps.length) return 100;
        const raw = ((index + (completed ? 1 : 0.35)) / steps.length) * 100;
        return Math.max(8, Math.min(100, raw));
    }

    function detailForStatus(status = {}) {
        const parts = [];
        if (Number(status.stageDeletedDocs || 0) > 0) {
            parts.push(`${count(status.stageDeletedDocs)} stage document(s) removed`);
        }
        if (Number(status.stageDeletedStorageFiles || 0) > 0) {
            parts.push(`${count(status.stageDeletedStorageFiles)} stage file(s) removed`);
        }
        if (!parts.length && Number(status.deletedDocs || 0) > 0) {
            parts.push(`Workspace records removed: ${count(status.deletedDocs)}`);
        }
        if (Number(status.deletedStorageFiles || 0) > 0) {
            parts.push(`Storage files removed: ${count(status.deletedStorageFiles)}`);
        }
        return status.detail || parts.join(" / ") || "Reset in progress";
    }

    function lastUpdateText(status = latestStatus) {
        const updatedAt = timestampToMs(status?.updatedAt);
        if (!updatedAt) return "";
        const seconds = Math.max(0, Math.floor((Date.now() - updatedAt) / 1000));
        if (seconds >= STALE_WORKER_MS / 1000) return "Still waiting for the reset worker...";
        return `Last update: ${seconds} second${seconds === 1 ? "" : "s"} ago`;
    }

    function getElapsedMs(status = latestStatus) {
        if (completedElapsedMs != null) return completedElapsedMs;
        const startMs = timestampToMs(status?.startedAt) || operationStartMs || Date.now();
        const endMs = timestampToMs(status?.completedAt) || Date.now();
        return Math.max(0, endMs - startMs);
    }

    function updateTimer() {
        const complete = root.dataset.stage === "complete";
        const prefix = complete ? "Workspace cleared in" : "Elapsed";
        timerLabel.textContent = `${prefix} ${formatDuration(getElapsedMs())}`;
        if (latestStatus?.status === "running") {
            const staleText = lastUpdateText();
            if (staleText && staleText.startsWith("Still waiting")) {
                summary.textContent = staleText;
            }
        }
    }

    function logEvent(key, label, detail, tone = "cyan") {
        let row = events.querySelector(`[data-event-key="${key}"]`);
        if (!row) {
            row = el("div", `chronos-event tone-${tone}`);
            row.dataset.eventKey = key;
            const copy = el("div");
            copy.append(el("strong", "", label), el("span", "", detail));
            row.append(el("i"), copy);
            events.prepend(row);
        } else {
            row.querySelector("span").textContent = detail;
        }
        while (events.children.length > 8) events.lastElementChild.remove();
    }

    function renderSteps() {
        tree.innerHTML = "";
        stagebar.innerHTML = "";
        steps.forEach((step, index) => {
            const complete = index < activeIndex || root.dataset.stage === "complete";
            const active = index === activeIndex && root.dataset.stage !== "complete" && root.dataset.stage !== "failed";
            const stageId = Object.keys(RESET_STAGE_TO_INDEX).find((key) => RESET_STAGE_TO_INDEX[key] === index);
            const stageCounts = latestStatus?.stageCounts?.[stageId] || {};
            const detail = stageCounts.deletedStorageFiles
                ? `${count(stageCounts.deletedDocs)} docs / ${count(stageCounts.deletedStorageFiles)} files`
                : stageCounts.deletedDocs
                    ? `${count(stageCounts.deletedDocs)} docs`
                    : "";
            const row = el("div", `chronos-tree-row ${complete ? "is-found" : ""} ${active ? "is-active" : ""}`.trim());
            row.dataset.treeKey = `step-${index}`;
            row.append(
                el("i", `fa-solid ${complete ? "fa-check" : active ? "fa-arrows-rotate" : "fa-circle"}`),
                el("span", "", `${step}${active ? "..." : ""}${detail ? ` — ${detail}` : ""}`),
                el("b", "", complete ? "DONE" : active ? "ACTIVE" : "PENDING")
            );
            tree.appendChild(row);
            stagebar.append(el("span", complete || active ? "is-active" : "", step.split(" ")[0]));
        });
    }

    function setActiveStep(index) {
        activeIndex = Math.max(0, Math.min(index, steps.length - 1));
        root.dataset.stage = "processing";
        const step = steps[activeIndex] || "Processing";
        stageLabel.textContent = step.toUpperCase();
        stageCopy.textContent = `${step}...`;
        summary.textContent = `${step}...`;
        progressBar.style.width = `${progressFor(activeIndex)}%`;
        renderSteps();
        logEvent(`active-${activeIndex}`, step, "Operation boundary reached");
        updateTimer();
    }

    function completeThrough(index) {
        activeIndex = Math.max(activeIndex, Math.min(index + 1, steps.length - 1));
        progressBar.style.width = `${progressFor(index, true)}%`;
        for (let i = 0; i <= index && i < steps.length; i++) {
            logEvent(`complete-${i}`, steps[i], "Complete", "emerald");
        }
        renderSteps();
    }

    function updateFromStatus(status = {}) {
        latestStatus = status;
        if (status.status === "failed") {
            fail(`Reset failed: ${status.error || "Workspace reset failed."}`);
            return;
        }
        if (status.status === "complete") {
            root.dataset.stage = "complete";
            activeIndex = steps.length;
            completedElapsedMs = getElapsedMs(status);
            stageLabel.textContent = "WORKSPACE CLEARED";
            stageCopy.textContent = "Backend reset complete. Verifying empty workspace.";
            summary.textContent = "Backend reset complete. Verifying empty workspace.";
            progressBar.style.width = "100%";
            renderSteps();
            updateTimer();
            logEvent("backend-complete", "Backend reset complete", detailForStatus(status), "emerald");
            return;
        }

        const nextIndex = RESET_STAGE_TO_INDEX[status.stage] ?? 0;
        activeIndex = Math.max(0, Math.min(nextIndex, steps.length - 1));
        root.dataset.stage = "processing";
        const label = status.stageLabel || steps[activeIndex] || "Reset in progress";
        const detail = detailForStatus(status);
        stageLabel.textContent = label.toUpperCase();
        stageCopy.textContent = detail;
        summary.textContent = `${detail}${lastUpdateText(status) ? ` / ${lastUpdateText(status)}` : ""}`;
        progressBar.style.width = `${progressFor(activeIndex, false)}%`;
        renderSteps();
        logEvent(`stage-${status.stage || activeIndex}`, label, detail, "cyan");
        updateTimer();
    }

    function start(options = {}) {
        window.clearTimeout(hiddenTimer);
        steps = Array.isArray(options.steps) && options.steps.length ? options.steps : [...DEFAULT_STEPS];
        activeIndex = 0;
        root.dataset.stage = "processing";
        eyebrow.lastChild.textContent = ` ${options.title || "CHRONOS RECOVERY CHAMBER"}`;
        title.textContent = options.operation || "Workspace Reset";
        sourceLabel.textContent = options.operation || "Workspace Reset";
        events.innerHTML = "";
        progressBar.style.width = "8%";
        root.dataset.watchDirection = options.watchDirection || (String(options.operation || "").toLowerCase().includes("reset") ? "reverse" : "forward");
        operationStartMs = Date.now();
        completedElapsedMs = null;
        latestStatus = {
            status: "running",
            startedAt: operationStartMs,
            updatedAt: operationStartMs
        };
        window.clearInterval(timerInterval);
        timerInterval = window.setInterval(updateTimer, 1000);
        setVisible(true);
        renderSteps();
        setActiveStep(0);
    }

    async function complete(message = "Workspace successfully cleared.") {
        root.dataset.stage = "complete";
        activeIndex = steps.length;
        stageLabel.textContent = "WORKSPACE CLEARED";
        stageCopy.textContent = message;
        summary.textContent = message;
        progressBar.style.width = "100%";
        for (let i = 0; i < steps.length; i++) {
            logEvent(`complete-${i}`, steps[i], "Complete", "emerald");
        }
        logEvent("complete", "Case successfully cleared", "My Cases is ready", "emerald");
        renderSteps();
        completedElapsedMs = getElapsedMs();
        updateTimer();
        await new Promise((resolve) => {
            hiddenTimer = window.setTimeout(resolve, prefersReducedMotion() ? 0 : COMPLETE_HOLD_MS);
        });
        window.clearInterval(timerInterval);
        setVisible(false);
    }

    function fail(message = "Workspace reset failed.") {
        root.dataset.stage = "failed";
        stageLabel.textContent = "RESET FAILED";
        stageCopy.textContent = message;
        summary.textContent = message;
        logEvent("failed", "Workspace reset failed", message, "rose");
        renderSteps();
        updateTimer();
    }

    return { start, setActiveStep, completeThrough, updateFromStatus, complete, fail };
}
