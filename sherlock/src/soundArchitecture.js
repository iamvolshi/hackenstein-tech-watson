/* ============================================
   SHERLOCK — Sound Architecture & Event Hooks
   OCME Modernization (Phase II) — July 2026
   ============================================ */

/**
 * Event hook system for future audio feedback integration.
 * Fires events when key investigative milestones occur.
 * No audio files are played directly, but listeners can attach Web Audio API or HTML5 Audio handlers.
 */

const LISTENERS = new Map();
let debugMode = false;

export const SOUND_EVENTS = {
  EVIDENCE_IMPORTED: "evidence_imported",
  SPECIALIST_ASSIGNED: "specialist_assigned",
  CONTRADICTION_DISCOVERED: "contradiction_discovered",
  HYPOTHESIS_GENERATED: "hypothesis_generated",
  CHALLENGE_ACCEPTED: "challenge_accepted",
  CHALLENGE_COMPLETED: "challenge_completed",
  REPORT_SECTION_ASSEMBLED: "report_section_assembled",
  TRUST_SCORE_UPDATED: "trust_score_updated",
  INVESTIGATION_STARTED: "investigation_started",
  INVESTIGATION_FINISHED: "investigation_finished",
  FOCUS_MODE_TOGGLED: "focus_mode_toggled",
  REPLAY_STEP: "replay_step"
};

export const soundHooks = {
  /**
   * Register an event listener for a sound hook
   * @param {string} event - Event name from SOUND_EVENTS or custom string
   * @param {Function} callback - Listener function (payload) => void
   * @returns {Function} Unsubscribe function
   */
  on(event, callback) {
    if (!LISTENERS.has(event)) {
      LISTENERS.set(event, new Set());
    }
    LISTENERS.get(event).add(callback);
    return () => this.off(event, callback);
  },

  /**
   * Remove a listener
   */
  off(event, callback) {
    const set = LISTENERS.get(event);
    if (set) {
      set.delete(callback);
    }
  },

  /**
   * Emit a sound hook event
   * @param {string} event - Event name
   * @param {Object} [payload] - Optional metadata
   */
  emit(event, payload = {}) {
    if (debugMode) {
      console.debug(`[SherlockSound] Hook fired: ${event}`, payload);
    }

    const set = LISTENERS.get(event);
    if (set) {
      for (const listener of set) {
        try {
          listener(payload);
        } catch (err) {
          console.error(`[SherlockSound] Error in listener for ${event}:`, err);
        }
      }
    }

    // Also dispatch a DOM custom event for global window listening
    if (typeof window !== "undefined") {
      window.dispatchEvent(
        new CustomEvent("sherlock:sound-hook", {
          detail: { event, payload, timestamp: Date.now() }
        })
      );
    }
  },

  /**
   * Enable/disable debug logging
   */
  setDebug(enable) {
    debugMode = Boolean(enable);
  }
};

export default soundHooks;
