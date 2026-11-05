export function toMillis(value) {
    if (!value) return 0;
    if (typeof value.toMillis === "function") return value.toMillis();
    if (typeof value.seconds === "number") {
        return (value.seconds * 1000) + Math.floor((value.nanoseconds || 0) / 1e6);
    }
    if (value instanceof Date) return value.getTime();
    if (typeof value === "number") return value;
    if (typeof value === "string") {
        const parsed = Date.parse(value);
        return Number.isFinite(parsed) ? parsed : 0;
    }
    return 0;
}

export function formatTime(value) {
    const millis = toMillis(value);
    if (!millis) return "Pending";
    return new Date(millis).toLocaleString([], {
        month: "short",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit"
    });
}

export function escapeHtml(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll("\"", "&quot;")
        .replaceAll("'", "&#39;");
}

export function getMonthFromWeekKey(weekKey) {
    const parts = weekKey.split("-W");
    const year = parseInt(parts[0], 10);
    const week = parseInt(parts[1], 10);
    const jan4 = new Date(Date.UTC(year, 0, 4));
    const jan4Day = jan4.getUTCDay() || 7;
    const week1Monday = new Date(jan4.getTime() - (jan4Day - 1) * 86400000);
    const targetMonday = new Date(week1Monday.getTime() + (week - 1) * 7 * 86400000);
    const thursday = new Date(targetMonday.getTime() + 3 * 86400000);
    const month = String(thursday.getUTCMonth() + 1).padStart(2, "0");
    return `${thursday.getUTCFullYear()}-${month}`;
}

export function getWeekFromDayKey(dayKey) {
    const date = new Date(`${dayKey}T00:00:00Z`);
    const dayNumber = date.getUTCDay() || 7;
    date.setUTCDate(date.getUTCDate() + 4 - dayNumber);
    const year = date.getUTCFullYear();
    const jan4 = new Date(Date.UTC(year, 0, 4));
    const jan4Day = jan4.getUTCDay() || 7;
    const week1Monday = new Date(jan4.getTime() - (jan4Day - 1) * 86400000);
    const weekNumber = Math.ceil(((date.getTime() - week1Monday.getTime()) / 86400000 + 1) / 7);
    return `${year}-W${String(weekNumber).padStart(2, "0")}`;
}

export function shortId(id) {
    return String(id || "UNKNOWN").slice(0, 8).toUpperCase();
}
