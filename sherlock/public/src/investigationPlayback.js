import { buildPlaybackTimeline, resolvePlaybackSpeed, getPlaybackEmptyState } from "./investigationPlaybackModel.js";
import { toMillis } from "./investigationObservatoryModel.js";

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
}

function escapeHtml(str) {
    return String(str || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

const CATEGORY_META = {
    lifecycle: { icon: "fa-solid fa-circle-info", label: "Lifecycle" },
    specialists: { icon: "fa-solid fa-user-secret", label: "Specialist" },
    evidence: { icon: "fa-solid fa-file-lines", label: "Evidence" },
    findings: { icon: "fa-solid fa-magnifying-glass", label: "Finding" },
    questions: { icon: "fa-solid fa-circle-question", label: "Question" },
    llm: { icon: "fa-solid fa-brain", label: "LLM" },
    reports: { icon: "fa-solid fa-file-lines", label: "Report" },
    errors: { icon: "fa-solid fa-triangle-exclamation", label: "Error" }
};

export function createInvestigationPlayback({ root }) {
    const state = {
        events: [],
        currentIndex: -1,
        isPlaying: false,
        speed: 1,
        playInterval: null,
        data: null
    };

    function stop() {
        if (state.playInterval) {
            clearInterval(state.playInterval);
            state.playInterval = null;
        }
        state.isPlaying = false;
    }

    function dispatchStep() {
        const event = state.events[state.currentIndex] || null;
        window.dispatchEvent(new CustomEvent("sherlock:playback-step", {
            detail: {
                index: state.currentIndex,
                total: state.events.length,
                event,
                relatedIds: {
                    evidenceIds: event?.technical?.evidenceIds || [],
                    artifactIds: event?.technical?.artifactIds || [],
                    agent: event?.specialist || null,
                    timestamp: event?.timestamp ? toMillis(event.timestamp) : null
                }
            }
        }));
    }

    function dispatchState() {
        window.dispatchEvent(new CustomEvent("sherlock:playback-state", {
            detail: {
                state: state.isPlaying ? "playing" : (state.currentIndex >= 0 ? "paused" : "stopped"),
                speed: state.speed,
                currentIndex: state.currentIndex,
                totalEvents: state.events.length
            }
        }));
    }

    function jumpTo(index) {
        const clamped = Math.max(0, Math.min(index, state.events.length - 1));
        if (clamped === state.currentIndex && state.events.length > 0) return;
        state.currentIndex = clamped;
        render();
        dispatchStep();
        dispatchState();
    }

    function play() {
        if (state.isPlaying) return;
        if (!state.events.length) return;
        if (state.currentIndex >= state.events.length - 1) {
            state.currentIndex = -1;
        }
        state.isPlaying = true;
        render();
        dispatchState();

        if (state.speed === "instant") {
            state.currentIndex = state.events.length - 1;
            state.isPlaying = false;
            render();
            dispatchStep();
            dispatchState();
            return;
        }

        const intervalMs = resolvePlaybackSpeed(state.speed);
        state.playInterval = setInterval(() => {
            const next = state.currentIndex + 1;
            if (next >= state.events.length) {
                stop();
                render();
                dispatchState();
                return;
            }
            jumpTo(next);
        }, intervalMs);
    }

    function pause() {
        stop();
        render();
        dispatchState();
    }

    function previous() {
        if (state.currentIndex <= 0) return;
        jumpTo(state.currentIndex - 1);
    }

    function next() {
        if (state.currentIndex >= state.events.length - 1) return;
        jumpTo(state.currentIndex + 1);
    }

    function setSpeed(speed) {
        state.speed = speed;
        if (state.isPlaying) {
            stop();
            play();
        }
        renderControls();
    }

    function loadInvestigation(data) {
        stop();
        state.data = data;
        const timeline = buildPlaybackTimeline(data);
        state.events = timeline.events;
        state.currentIndex = -1;
        render();
        return state.events.length;
    }

    function formatTime(event) {
        const ts = event?.timestamp;
        if (!ts) return "";
        const ms = toMillis(ts);
        if (!ms) return "";
        return new Date(ms).toLocaleTimeString();
    }

    function renderControls() {
        const controlsRoot = root.querySelector(".playback-controls");
        if (!controlsRoot) return;
        controlsRoot.replaceChildren();

        const prevBtn = el("button", "playback-btn", "\u23EE");
        prevBtn.title = "Previous";
        prevBtn.disabled = state.currentIndex <= 0;
        prevBtn.addEventListener("click", previous);

        const playBtn = el("button", `playback-btn${state.isPlaying ? " is-playing" : ""}`, state.isPlaying ? "\u275A\u275A" : "\u25B6");
        playBtn.title = state.isPlaying ? "Pause" : "Play";
        playBtn.addEventListener("click", () => state.isPlaying ? pause() : play());

        const nextBtn = el("button", "playback-btn", "\u23ED");
        nextBtn.title = "Next";
        nextBtn.disabled = state.currentIndex >= state.events.length - 1;
        nextBtn.addEventListener("click", next);

        const speeds = [1, 2, 4, "instant"];
        const speedGroup = el("div", "playback-speeds");
        speeds.forEach((s) => {
            const label = s === "instant" ? "Instant" : `${s}\u00D7`;
            const btn = el("button", `playback-speed-btn${state.speed === s ? " is-active" : ""}`, label);
            btn.addEventListener("click", () => setSpeed(s));
            speedGroup.append(btn);
        });

        controlsRoot.append(prevBtn, playBtn, nextBtn, speedGroup);
    }

    function renderEventCard() {
        const existing = root.querySelector(".playback-current");
        if (existing) existing.remove();

        if (state.currentIndex < 0 || state.currentIndex >= state.events.length) return;

        const event = state.events[state.currentIndex];
        const meta = CATEGORY_META[event.category] || CATEGORY_META.lifecycle;
        const time = formatTime(event);

        const card = el("div", "playback-current");
        if (["lifecycle", "reports"].includes(event.category)) card.classList.add("is-milestone");

        const timeEl = el("div", "playback-current-time", time);
        const titleEl = el("h3", "playback-current-title", event.title || "Investigation event");

        const agentEl = el("div", "playback-current-agent");
        if (event.specialist) {
            agentEl.textContent = `Agent: ${event.specialist}`;
        }

        const messageEl = el("div", "playback-current-message", event.message || "");

        card.append(timeEl, titleEl, agentEl, messageEl);

        const metaRow = el("div", "playback-current-meta");
        const catTag = el("span", "playback-meta-tag", `${meta.label}`);
        metaRow.append(catTag);

        if (event.status) {
            const statusTag = el("span", "playback-meta-tag", `Status: ${event.status}`);
            metaRow.append(statusTag);
        }

        const tech = event.technical || {};
        if (tech.evidenceIds?.length) {
            const evTag = el("span", "playback-meta-tag is-evidence", `${tech.evidenceIds.length} evidence`);
            metaRow.append(evTag);
        }
        if (tech.confidence != null) {
            const confPct = Math.round(tech.confidence * 100);
            const confTag = el("span", "playback-meta-tag is-confidence", `${confPct}% confidence`);
            metaRow.append(confTag);
        }
        if (tech.durationMs) {
            const durTag = el("span", "playback-meta-tag", `${(tech.durationMs / 1000).toFixed(1)}s`);
            metaRow.append(durTag);
        }

        if (metaRow.children.length) card.append(metaRow);

        const controlsEl = root.querySelector(".playback-controls");
        if (controlsEl) {
            controlsEl.after(card);
        } else {
            root.prepend(card);
        }
    }

    function renderTimeline() {
        const existing = root.querySelector(".playback-timeline");
        if (existing) existing.remove();

        if (!state.events.length) return;

        const list = el("div", "playback-timeline");
        state.events.forEach((event, i) => {
            const row = el("div", "playback-event-row");
            if (i === state.currentIndex) row.classList.add("is-current");
            else if (i < state.currentIndex) row.classList.add("is-past");

            const dot = el("div", "playback-event-dot");
            const content = el("div", "playback-event-content");
            const time = el("div", "playback-event-time", formatTime(event));
            const title = el("div", "playback-event-title", event.title || "");

            content.append(time, title);
            row.append(dot, content);

            row.addEventListener("click", () => {
                if (state.isPlaying) pause();
                jumpTo(i);
            });

            list.append(row);
        });

        root.append(list);

        const currentRow = list.querySelector(".is-current");
        if (currentRow) {
            currentRow.scrollIntoView({ behavior: "smooth", block: "nearest" });
        }
    }

    function renderProgress() {
        const existing = root.querySelector(".playback-progress");
        if (existing) existing.remove();

        const progress = el("div", "playback-progress");
        if (state.events.length) {
            progress.textContent = `Event ${state.currentIndex + 1} of ${state.events.length}`;
        } else {
            progress.textContent = "";
        }
        root.append(progress);
    }

    function render() {
        if (!root) return;
        root.replaceChildren();

        if (!state.data) {
            const empty = el("div", "playback-empty");
            empty.append(
                el("div", "playback-empty-icon", "\u25B6"),
                el("div", "playback-empty-title", "No investigation loaded"),
                el("div", "playback-empty-desc", "Select an investigation to replay its recorded activity.")
            );
            root.append(empty);
            return;
        }

        if (!state.events.length) {
            const emptyState = getPlaybackEmptyState();
            const empty = el("div", "playback-empty");
            empty.append(
                el("div", "playback-empty-icon", "\u25B6"),
                el("div", "playback-empty-title", emptyState.title),
                el("div", "playback-empty-desc", emptyState.description)
            );
            root.append(empty);
            return;
        }

        const panel = el("div", "playback-panel");

        const header = el("div", "playback-header");
        header.append(el("h3", "playback-header-title", "Investigation Playback"));
        const statusText = state.isPlaying ? "Playing" : (state.currentIndex >= 0 ? "Paused" : "Ready");
        header.append(el("span", "playback-header-status", statusText));
        panel.append(header);

        const controls = el("div", "playback-controls");
        panel.append(controls);
        renderControls();

        panel.append(el("div", "playback-timeline-placeholder"));

        root.append(panel);

        renderEventCard();
        renderTimeline();
        renderProgress();
    }

    function destroy() {
        stop();
        state.events = [];
        state.data = null;
        if (root) root.replaceChildren();
    }

    render();

    return {
        loadInvestigation,
        play,
        pause,
        previous,
        next,
        jumpTo,
        setSpeed,
        destroy,
        getState: () => ({
            events: state.events.length,
            currentIndex: state.currentIndex,
            isPlaying: state.isPlaying,
            speed: state.speed
        })
    };
}
