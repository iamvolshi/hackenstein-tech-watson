import { buildStudyEvents } from "./studyModel.js";
import { toMillis } from "./investigationObservatoryModel.js";

const PLAYBACK_SPEEDS = Object.freeze({ 1: 800, 2: 400, 4: 200, "instant": 0 });

const PLAYBACK_EMPTY_STATE = Object.freeze({
    title: "Playback unavailable",
    description: "This investigation was completed before playback recording was introduced."
});

export function buildPlaybackTimeline(data) {
    if (!data || !data.investigation) {
        return { events: [], isEmpty: true, reason: "no_data" };
    }
    const events = buildStudyEvents(data);
    if (!events.length) {
        return { events: [], isEmpty: true, reason: "no_events" };
    }
    const sorted = events.sort((a, b) => toMillis(a.timestamp) - toMillis(b.timestamp));
    return { events: sorted, isEmpty: false, reason: null };
}

export function resolvePlaybackSpeed(speed) {
    if (speed === "instant") return 0;
    const ms = PLAYBACK_SPEEDS[speed];
    return typeof ms === "number" ? ms : 800;
}

export function mapEventToSurfaces(event) {
    if (!event) return null;
    const tech = event.technical || {};
    return {
        decisionLedger: {
            agent: event.specialist || null,
            timestamp: toMillis(event.timestamp),
            sourceCollection: event.category === "findings" ? "decisions" : null
        },
        chronograph: {
            timestamp: toMillis(event.timestamp)
        },
        evidenceQueue: {
            artifactIds: tech.artifactIds || [],
            evidenceIds: tech.evidenceIds || []
        },
        resultsSummary: {
            isTerminal: event.status === "complete" || event.status === "complete_with_warnings",
            category: event.category
        }
    };
}

export function shouldHighlightEntry(playbackEvent, ledgerEntry) {
    if (!playbackEvent || !ledgerEntry) return false;
    if (playbackEvent.specialist && ledgerEntry.agent && playbackEvent.specialist !== ledgerEntry.agent) return false;
    const pbTs = toMillis(playbackEvent.timestamp);
    const enTs = toMillis(ledgerEntry.timestamp);
    if (pbTs && enTs && Math.abs(pbTs - enTs) <= 5000) return true;
    return false;
}

export function shouldHighlightEvidence(playbackEvent, artifact) {
    if (!playbackEvent || !artifact) return false;
    const tech = playbackEvent.technical || {};
    const ids = tech.artifactIds || [];
    return ids.includes(artifact.id);
}

export function getPlaybackEmptyState() {
    return { ...PLAYBACK_EMPTY_STATE };
}
