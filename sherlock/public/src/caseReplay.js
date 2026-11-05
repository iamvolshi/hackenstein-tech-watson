/* ============================================
   SHERLOCK — Case Replay Engine
   OCME Modernization — July 2026
   ============================================ */

import { buildStudyEvents } from "./studyModel.js";
import { toMillis } from "./investigationObservatoryModel.js";
import { TimelineCard, ReplayControls, EmptyState, LoadingState } from "./componentLibrary.js";

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

export function createCaseReplay({ root }) {
  const state = {
    events: [],
    currentIndex: -1,
    isPlaying: false,
    playInterval: null,
    speed: 1,
    onEventHighlight: null
  };

  function stop() {
    if (state.playInterval) {
      clearInterval(state.playInterval);
      state.playInterval = null;
    }
    state.isPlaying = false;
  }

  function jumpTo(index) {
    const clamped = Math.max(0, Math.min(index, state.events.length - 1));
    if (clamped === state.currentIndex) return;
    state.currentIndex = clamped;
    render();
    if (state.onEventHighlight) state.onEventHighlight(state.events[clamped]);
  }

  function play() {
    if (state.isPlaying) return;
    if (state.currentIndex >= state.events.length - 1) {
      state.currentIndex = -1;
      render();
    }
    state.isPlaying = true;
    renderControls();
    state.playInterval = setInterval(() => {
      const next = state.currentIndex + 1;
      if (next >= state.events.length) {
        stop();
        render();
        return;
      }
      jumpTo(next);
    }, 800 / state.speed);
  }

  function pause() {
    stop();
    renderControls();
  }

  function setSpeed(speed) {
    state.speed = speed;
    if (state.isPlaying) {
      stop();
      play();
    }
  }

  function loadEvents(data) {
    state.events = buildStudyEvents(data).sort((a, b) => toMillis(a.timestamp) - toMillis(b.timestamp));
    state.currentIndex = -1;
    state.isPlaying = false;
    stop();
    render();
    return state.events.length;
  }

  function renderControls() {
    const controlsRoot = root.querySelector(".replay-controls");
    if (!controlsRoot) return;
    controlsRoot.replaceChildren();
    const controls = ReplayControls({
      onPlay: play,
      onPause: pause,
      onScrub: (index) => {
        if (state.isPlaying) pause();
        jumpTo(index);
      },
      isPlaying: state.isPlaying,
      currentIndex: state.currentIndex,
      totalEvents: state.events.length
    });
    // Add speed controls
    const speeds = [0.5, 1, 2, 4];
    const speedGroup = el("div", "replay-speeds");
    speeds.forEach((s) => {
      const btn = el("button", `replay-speed${state.speed === s ? " active" : ""}`, `${s}x`);
      btn.addEventListener("click", () => setSpeed(s));
      speedGroup.append(btn);
    });
    controls.append(speedGroup);
    controlsRoot.append(controls);
  }

  function render() {
    if (!root) return;
    root.replaceChildren();

    if (!state.events.length) {
      root.append(EmptyState({
        title: "No investigation data",
        description: "Select an investigation with recorded events to replay."
      }));
      return;
    }

    // Controls
    const controlsRoot = el("div", "replay-controls");
    root.append(controlsRoot);
    renderControls();

    // Current event timeline card
    if (state.currentIndex >= 0 && state.currentIndex < state.events.length) {
      const event = state.events[state.currentIndex];
      const card = TimelineCard({
        time: event.timestamp ? new Date(toMillis(event.timestamp)).toLocaleTimeString() : "",
        title: event.title,
        specialist: event.specialist,
        message: event.message,
        status: event.status,
        variant: getTimelineVariant(event.category)
      });
      card.classList.add("animate-scale-in");
      root.append(card);
    }

    // Event list
    const list = el("div", "replay-event-list");
    state.events.forEach((event, i) => {
      const dot = el("div", `replay-dot${i === state.currentIndex ? " current" : ""}${i < state.currentIndex ? " past" : ""}`);
      dot.title = event.title;
      dot.addEventListener("click", () => {
        if (state.isPlaying) pause();
        jumpTo(i);
      });
      list.append(dot);
    });
    root.append(list);

    // Progress info
    const progress = el("div", "replay-progress text-xs text-faint");
    progress.textContent = `Event ${state.currentIndex + 1} of ${state.events.length}`;
    root.append(progress);
  }

  function getTimelineVariant(category) {
    const map = {
      lifecycle: "info", questions: "info", evidence: "info",
      findings: "verified", specialists: "investigating", llm: "reasoning",
      reports: "verified", errors: "contradiction"
    };
    return map[category] || "info";
  }

  function destroy() {
    stop();
    state.events = [];
    if (root) root.replaceChildren();
  }

  return { loadEvents, play, pause, jumpTo, setSpeed, destroy, getState: () => ({ ...state, events: state.events.length }) };
}
