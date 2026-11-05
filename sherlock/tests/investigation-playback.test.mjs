import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import {
    buildPlaybackTimeline,
    resolvePlaybackSpeed,
    mapEventToSurfaces,
    shouldHighlightEntry,
    shouldHighlightEvidence,
    getPlaybackEmptyState
} from "../src/investigationPlaybackModel.js";

const root = "D:\\Sherlock_Copy";
const read = (...parts) => readFileSync(join(root, ...parts), "utf-8");

/* ─── buildPlaybackTimeline ─── */

test("buildPlaybackTimeline: null data → isEmpty", () => {
    const r = buildPlaybackTimeline(null);
    assert.equal(r.isEmpty, true);
    assert.equal(r.reason, "no_data");
});

test("buildPlaybackTimeline: empty data → isEmpty", () => {
    const r = buildPlaybackTimeline({});
    assert.equal(r.isEmpty, true);
    assert.equal(r.reason, "no_data");
});

test("buildPlaybackTimeline: investigation with only startedAt → has 1 lifecycle event", () => {
    const r = buildPlaybackTimeline({ investigation: { id: "inv-1", startedAt: 1000 } });
    assert.equal(r.isEmpty, false);
    assert.ok(r.events.length >= 1, "at least 1 lifecycle event from startedAt");
});

test("buildPlaybackTimeline: investigation with events → sorted chronologically", () => {
    const data = {
        investigation: {
            id: "inv-1",
            startedAt: 1000,
            createdAt: 1000,
            status: "complete",
            completedAt: 5000
        },
        findings: [
            { id: "f1", createdAt: 3000, summary: "Finding 1", agent: "sherlock" },
            { id: "f2", createdAt: 2000, summary: "Finding 2", agent: "sherlock" }
        ]
    };
    const r = buildPlaybackTimeline(data);
    assert.equal(r.isEmpty, false);
    assert.ok(r.events.length >= 3);
    const timestamps = r.events.map((e) => e.timestamp);
    for (let i = 1; i < timestamps.length; i++) {
        assert.ok(timestamps[i] >= timestamps[i - 1], "events sorted chronologically");
    }
});

/* ─── resolvePlaybackSpeed ─── */

test("resolvePlaybackSpeed: 1 → 800ms", () => {
    assert.equal(resolvePlaybackSpeed(1), 800);
});

test("resolvePlaybackSpeed: 2 → 400ms", () => {
    assert.equal(resolvePlaybackSpeed(2), 400);
});

test("resolvePlaybackSpeed: 4 → 200ms", () => {
    assert.equal(resolvePlaybackSpeed(4), 200);
});

test("resolvePlaybackSpeed: instant → 0ms", () => {
    assert.equal(resolvePlaybackSpeed("instant"), 0);
});

test("resolvePlaybackSpeed: unknown → default 800ms", () => {
    assert.equal(resolvePlaybackSpeed(99), 800);
});

/* ─── mapEventToSurfaces ─── */

test("mapEventToSurfaces: null → null", () => {
    assert.equal(mapEventToSurfaces(null), null);
});

test("mapEventToSurfaces: maps specialist to decisionLedger", () => {
    const event = { specialist: "sherlock", timestamp: 1000, category: "findings", technical: { artifactIds: ["a1"] } };
    const m = mapEventToSurfaces(event);
    assert.equal(m.decisionLedger.agent, "sherlock");
    assert.equal(m.evidenceQueue.artifactIds[0], "a1");
});

test("mapEventToSurfaces: maps terminal status to resultsSummary", () => {
    const event = { status: "complete", category: "reports", timestamp: 1000, technical: {} };
    const m = mapEventToSurfaces(event);
    assert.equal(m.resultsSummary.isTerminal, true);
    assert.equal(m.resultsSummary.category, "reports");
});

/* ─── shouldHighlightEntry ─── */

test("shouldHighlightEntry: matching agent + close timestamp → true", () => {
    const pb = { specialist: "sherlock", timestamp: 1000 };
    const entry = { agent: "sherlock", timestamp: 1000 };
    assert.equal(shouldHighlightEntry(pb, entry), true);
});

test("shouldHighlightEntry: different agent → false", () => {
    const pb = { specialist: "sherlock", timestamp: 1000 };
    const entry = { agent: "watson", timestamp: 1000 };
    assert.equal(shouldHighlightEntry(pb, entry), false);
});

test("shouldHighlightEntry: same agent, far timestamp → false", () => {
    const pb = { specialist: "sherlock", timestamp: 1000 };
    const entry = { agent: "sherlock", timestamp: 10000 };
    assert.equal(shouldHighlightEntry(pb, entry), false);
});

test("shouldHighlightEntry: null inputs → false", () => {
    assert.equal(shouldHighlightEntry(null, null), false);
    assert.equal(shouldHighlightEntry({ specialist: "a", timestamp: 1 }, null), false);
});

/* ─── shouldHighlightEvidence ─── */

test("shouldHighlightEvidence: matching artifactId → true", () => {
    const pb = { technical: { artifactIds: ["a1", "a2"] } };
    assert.equal(shouldHighlightEvidence(pb, { id: "a1" }), true);
});

test("shouldHighlightEvidence: no match → false", () => {
    const pb = { technical: { artifactIds: ["a1"] } };
    assert.equal(shouldHighlightEvidence(pb, { id: "b1" }), false);
});

test("shouldHighlightEvidence: null inputs → false", () => {
    assert.equal(shouldHighlightEvidence(null, null), false);
});

/* ─── getPlaybackEmptyState ─── */

test("getPlaybackEmptyState: returns title and description", () => {
    const s = getPlaybackEmptyState();
    assert.ok(s.title.includes("unavailable"));
    assert.ok(s.description.length > 10);
});

/* ─── Source scanning: Playback tab in HTML ─── */

test("Playback tab exists in index.html", () => {
    const html = read("src", "index.html");
    assert.ok(html.includes('data-tab="inv-playback"'), "inv-playback tab exists");
});

test("#playback-root mount point exists", () => {
    const html = read("src", "index.html");
    assert.ok(html.includes('id="playback-root"'), "playback-root exists");
});

test("Playback tab has is-active false by default", () => {
    const html = read("src", "index.html");
    assert.ok(html.includes('inv-playback" role="tab" aria-selected="false"'), "tab starts inactive");
});

/* ─── Source scanning: Controller functions ─── */

test("createInvestigationPlayback function exists", () => {
    const src = read("src", "investigationPlayback.js");
    assert.ok(src.includes("function createInvestigationPlayback"), "controller function defined");
});

test("investigationPlaybackModel.js exists", () => {
    const src = read("src", "investigationPlaybackModel.js");
    assert.ok(src.includes("buildPlaybackTimeline"), "model has buildPlaybackTimeline");
});

test("investigation-playback.css imported in styles.css", () => {
    const css = read("src", "styles.css");
    assert.ok(css.includes("investigation-playback.css"), "CSS imported");
});

/* ─── Source scanning: Event dispatching ─── */

test("sherlock:playback-step event dispatched", () => {
    const src = read("src", "investigationPlayback.js");
    assert.ok(src.includes("sherlock:playback-step"), "step event dispatched");
});

test("sherlock:playback-state event dispatched", () => {
    const src = read("src", "investigationPlayback.js");
    assert.ok(src.includes("sherlock:playback-state"), "state event dispatched");
});

/* ─── Source scanning: Playback controls ─── */

test("Previous button exists", () => {
    const src = read("src", "investigationPlayback.js");
    assert.ok(src.includes("function previous"), "previous function exists");
});

test("Next button exists", () => {
    const src = read("src", "investigationPlayback.js");
    assert.ok(src.includes("function next"), "next function exists");
});

test("Speed buttons include Instant", () => {
    const src = read("src", "investigationPlayback.js");
    assert.ok(src.includes('"instant"'), "instant speed option");
});

test("Speed buttons include 1x, 2x, 4x", () => {
    const src = read("src", "investigationPlayback.js");
    assert.ok(src.includes("1, 2, 4"), "speed options 1, 2, 4");
});

/* ─── Source scanning: Empty state ─── */

test("Empty state mentions before playback recording", () => {
    const src = read("src", "investigationPlaybackModel.js");
    assert.ok(src.includes("before playback recording"), "empty state message correct");
});

/* ─── Source scanning: Play Investigation button ─── */

test("Play Investigation button in CASE Story", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("case-playback-btn"), "playback button ID exists");
    assert.ok(src.includes("Play Investigation"), "playback button label exists");
});

test("Play Investigation button navigates to playback tab", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("view-playback"), "navigates to playback view");
});

/* ─── Source scanning: Director Mode ─── */

test("Director Mode listens to playback-step in app.js", () => {
    const src = read("src", "app.js");
    assert.ok(src.includes("sherlock:playback-step"), "Director Mode event listener exists");
});

test("Playback component instantiated in app.js", () => {
    const src = read("src", "app.js");
    assert.ok(src.includes("createInvestigationPlayback"), "playback imported in app.js");
});

test("Playback loadInvestigation called on investigation-change", () => {
    const src = read("src", "app.js");
    assert.ok(src.includes("investigationPlayback.loadInvestigation"), "loadInvestigation wired to investigation-change");
});

/* ─── Source scanning: CSS classes ─── */

test("CSS contains playback-panel style", () => {
    const css = read("src", "styles", "investigation-playback.css");
    assert.ok(css.includes(".playback-panel"), "panel CSS exists");
});

test("CSS contains playback-controls style", () => {
    const css = read("src", "styles", "investigation-playback.css");
    assert.ok(css.includes(".playback-controls"), "controls CSS exists");
});

test("CSS contains playback-current style", () => {
    const css = read("src", "styles", "investigation-playback.css");
    assert.ok(css.includes(".playback-current"), "current event card CSS exists");
});

test("CSS contains playback-empty style", () => {
    const css = read("src", "styles", "investigation-playback.css");
    assert.ok(css.includes(".playback-empty"), "empty state CSS exists");
});

test("CSS contains case-story-playback style", () => {
    const css = read("src", "styles", "investigation-playback.css");
    assert.ok(css.includes(".case-story-playback"), "CASE Story playback button CSS exists");
});

test("CSS contains playback-highlight animation", () => {
    const css = read("src", "styles", "investigation-playback.css");
    assert.ok(css.includes("playback-highlight"), "highlight animation CSS exists");
});
