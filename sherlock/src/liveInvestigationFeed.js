// src/liveInvestigationFeed.js
// Live Investigation Feed – persistent activity stream
// ------------------------------------------------
// This module creates a feed UI that listens for investigation events
// and renders them as animated TimelineCard entries. It also emits
// future‑ready sound hooks.

import { TimelineCard } from "./componentLibrary.js";
import { specialistIdentity } from "./specialistIdentity.js";
import soundHooks from "./soundArchitecture.js";

/**
 * Initialise the live investigation feed inside a container element.
 * @param {HTMLElement} host - The DOM element that will host the feed.
 * @returns {{addEvent:Function}} API to manually push events.
 */
export function initLiveInvestigationFeed(host) {
  // Create the feed container
  const feed = document.createElement("section");
  feed.className = "live-investigation-feed";
  feed.setAttribute("aria-live", "polite");
  host.appendChild(feed);

  // Auto‑scroll handling – pause when user scrolls up
  let paused = false;
  const pauseThreshold = 30; // px from bottom
  feed.addEventListener("scroll", () => {
    const nearBottom = feed.scrollHeight - feed.scrollTop - feed.clientHeight < pauseThreshold;
    paused = !nearBottom;
  });

  // Map severity/status to a visual variant and a sound hook name
  const severityMap = {
    information: { variant: "info", hook: "investigation:event" },
    verified: { variant: "verified", hook: "investigation:event" },
    warning: { variant: "warning", hook: "investigation:warning" },
    contradiction: { variant: "contradiction", hook: "investigation:challenge" },
    reasoning: { variant: "reasoning", hook: "investigation:event" },
    completed: { variant: "completed", hook: "investigation:completed" },
    trust: { variant: "trust", hook: "investigation:trust" }
  };

  /**
   * Append a new event to the feed.
   * @param {Object} ev - Event data.
   */
  function addEvent(ev) {
    const time = new Date(ev.timestamp ?? Date.now()).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const specialist = ev.specialist ? specialistIdentity(ev.specialist).displayName : "System";
    const title = ev.title || "Event";
    const message = ev.message || "";
    const status = ev.status || "information";
    const { variant = "info", hook = "investigation:event" } = severityMap[status] || {};

    const card = TimelineCard({
      time,
      title,
      specialist,
      message,
      status,
      variant
    });
    // Fade‑slide animation – CSS class defined in foundation.css
    card.style.animation = "fadeSlideIn 0.35s ease-out forwards";
    feed.appendChild(card);
    if (!paused) {
      feed.scrollTop = feed.scrollHeight;
    }
    // Emit sound hook for future audio integration
    soundHooks.emit(hook, { event: ev });
  }

  // Listen to global investigation‑change events and surface a generic entry
  window.addEventListener("sherlock:investigation-change", (e) => {
    const inv = e.detail?.investigation;
    if (!inv) return;
    // Minimal event – more detailed events are emitted elsewhere (e.g., study)
    addEvent({
      timestamp: Date.now(),
      title: "Investigation update",
      message: `Phase: ${inv.progressivePhase || "unknown"}`,
      specialist: "SHERLOCK",
      status: "information"
    });
  });

  return { addEvent };
}
