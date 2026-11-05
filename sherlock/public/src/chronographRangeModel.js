export const RANGE_PRESETS = [
    { id: "all", label: "All Time", shortLabel: "ALL" },
    { id: "7d", label: "7D", shortLabel: "7D", days: 7 },
    { id: "30d", label: "30D", shortLabel: "30D", days: 30 },
    { id: "90d", label: "90D", shortLabel: "90D", days: 90 },
    { id: "1y", label: "1Y", shortLabel: "1Y", days: 365 },
    { id: "custom", label: "Custom", shortLabel: "Date Range" }
];

const DAY_MS = 86400000;
const TARGET_BUCKETS = 50;

const ZOOM_LEVELS = [
    { id: "year", durationMs: 365 * DAY_MS, bucketUnit: "month", bucketMs: 30 * DAY_MS },
    { id: "quarter", durationMs: 91 * DAY_MS, bucketUnit: "day", bucketMs: DAY_MS },
    { id: "month", durationMs: 30 * DAY_MS, bucketUnit: "day", bucketMs: DAY_MS },
    { id: "week", durationMs: 7 * DAY_MS, bucketUnit: "day", bucketMs: DAY_MS },
    { id: "day", durationMs: DAY_MS, bucketUnit: "hour", bucketMs: 3600000 }
];

export function createChronographState() {
    return {
        preset: "all",
        customFrom: null,
        customTo: null,
        effectiveFrom: null,
        effectiveTo: null
    };
}

export function resolveRange(state, earliestTs, latestTs) {
    if (!earliestTs || !latestTs) return { from: null, to: null };
    const now = Date.now();
    const to = latestTs > now ? latestTs : now;
    if (state.preset === "all") {
        return { from: earliestTs, to };
    }
    if (state.preset === "custom") {
        const from = state.customFrom || earliestTs;
        const toMs = state.customTo || now;
        return { from: Math.max(from, earliestTs), to: Math.min(toMs, to) };
    }
    const preset = RANGE_PRESETS.find((p) => p.id === state.preset);
    if (preset && preset.days) {
        const from = Math.max(to - preset.days * DAY_MS, earliestTs);
        return { from, to };
    }
    return { from: earliestTs, to };
}

export function computeBuckets(events, from, to) {
    if (!from || !to || events.length === 0) return [];
    const durationMs = Math.max(to - from, 1);
    const bucketMs = chooseBucketSize(durationMs);
    const bucketCount = Math.min(Math.ceil(durationMs / bucketMs), 200);
    const buckets = new Array(bucketCount).fill(null).map(() => []);
    for (const evt of events) {
        if (evt.ts < from || evt.ts > to) continue;
        const idx = Math.min(Math.floor((evt.ts - from) / bucketMs), bucketCount - 1);
        buckets[idx].push(evt);
    }
    return buckets;
}

function chooseBucketSize(durationMs) {
    for (const level of ZOOM_LEVELS) {
        if (durationMs <= level.durationMs * 1.1) return level.bucketMs;
    }
    return durationMs / TARGET_BUCKETS;
}

export function formatDateRange(from, to) {
    if (!from || !to) return "";
    const opts = { month: "short", day: "numeric", year: "numeric" };
    const fromStr = new Date(from).toLocaleDateString("en-US", opts);
    const toStr = new Date(to).toLocaleDateString("en-US", opts);
    return `${fromStr} \u2014 ${toStr}`;
}

export function formatBucketDate(ts, durationMs) {
    if (!ts) return "";
    const date = new Date(ts);
    if (durationMs <= DAY_MS) {
        return date.toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
    }
    if (durationMs <= 91 * DAY_MS) {
        return date.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
    }
    return date.toLocaleDateString("en-US", { month: "short", year: "numeric" });
}

export function parseUrlRange() {
    const params = new URLSearchParams(window.location.search);
    const from = params.get("from");
    const to = params.get("to");
    if (from && to) {
        const fromTs = Date.parse(from);
        const toTs = Date.parse(to);
        if (!Number.isNaN(fromTs) && !Number.isNaN(toTs)) {
            return { from: fromTs, to: toTs };
        }
    }
    return null;
}

export function setUrlRange(from, to) {
    const params = new URLSearchParams(window.location.search);
    if (from && to) {
        params.set("from", new Date(from).toISOString().split("T")[0]);
        params.set("to", new Date(to).toISOString().split("T")[0]);
    } else {
        params.delete("from");
        params.delete("to");
    }
    const qs = params.toString();
    const url = qs ? `${window.location.pathname}?${qs}` : window.location.pathname;
    window.history.replaceState({}, "", url);
}

export function buildTooltipData(buckets, bucketIndex) {
    const bucket = buckets[bucketIndex];
    if (!bucket || bucket.length === 0) return null;
    const evidence = bucket.filter((e) => e.type === "evidence");
    const messages = bucket.reduce((sum, e) => sum + (e.messages || 0), 0);
    const themes = [];
    const themeCounts = {};
    for (const evt of bucket) {
        if (evt.themes) {
            for (const t of evt.themes) {
                const normalized = t.replace(/^[^:]+:\s*/, "");
                themeCounts[normalized] = (themeCounts[normalized] || 0) + 1;
            }
        }
    }
    const sorted = Object.entries(themeCounts).sort((a, b) => b[1] - a[1]);
    for (const [theme] of sorted.slice(0, 3)) {
        if (!themes.includes(theme)) themes.push(theme);
    }
    const extraThemes = sorted.length > 3 ? sorted.length - 3 : 0;
    return {
        date: bucket[0]?.ts,
        evidenceCount: evidence.length,
        messageCount: messages,
        themes,
        extraThemes
    };
}
