const EXT_ALIASES = {
    jpeg: "jpg", text: "txt", markdown: "md",
    quicktime: "mov", javascript: "js", typescript: "ts",
    docx: "doc", xlsx: "xls", pptx: "ppt"
};

function normalizeExt(ext) {
    if (!ext) return null;
    const normalized = String(ext).toLowerCase().replace(/^\.+/, "");
    return EXT_ALIASES[normalized] || normalized;
}

export function extToClass(ext) {
    const normalized = normalizeExt(ext);
    if (!normalized) return null;
    const known = ["json", "txt", "md", "pdf", "doc", "xls", "ppt", "png", "jpg", "gif", "svg", "webp", "mp3", "wav", "mp4", "mov", "zip", "html", "css", "js", "ts", "py", "csv", "xml", "yaml", "dat"];
    return known.includes(normalized) ? `type-${normalized}` : "type-unknown";
}

export function readingTime(wordCount) {
    const minutes = Math.ceil(wordCount / 250);
    if (minutes < 1) return "< 1 min read";
    if (minutes === 1) return "1 min read";
    return `${minutes} min read`;
}

export function formatBytes(bytes, decimals = 2) {
    if (!Number.isFinite(bytes) || bytes <= 0) return "0 Bytes";
    const k = 1024;
    const precision = decimals < 0 ? 0 : decimals;
    const sizes = ["Bytes", "KB", "MB", "GB", "TB"];
    const index = Math.min(Math.floor(Math.log(bytes) / Math.log(k)), sizes.length - 1);
    return `${parseFloat((bytes / Math.pow(k, index)).toFixed(precision))} ${sizes[index]}`;
}

export function groupEventsByDate(events) {
    const now = new Date();
    const year = now.getFullYear();
    const month = now.getMonth();
    const date = now.getDate();
    const dayOfWeek = now.getDay();
    const startOfToday = new Date(year, month, date).getTime();
    const mondayOffset = dayOfWeek === 0 ? -6 : 1 - dayOfWeek;
    const startOfWeek = new Date(year, month, date + mondayOffset).getTime();
    const startOfMonth = new Date(year, month, 1).getTime();
    const buckets = { today: [], thisWeek: [], earlierThisMonth: [], older: [] };

    for (const event of events) {
        const time = Number.isFinite(event.sortAt) ? event.sortAt : 0;
        if (time >= startOfToday) buckets.today.push(event);
        else if (time >= startOfWeek) buckets.thisWeek.push(event);
        else if (time >= startOfMonth) buckets.earlierThisMonth.push(event);
        else buckets.older.push(event);
    }

    return [
        { label: "Today", events: buckets.today },
        { label: "This Week", events: buckets.thisWeek },
        { label: "Earlier This Month", events: buckets.earlierThisMonth },
        { label: "Older", events: buckets.older }
    ].filter((bucket) => bucket.events.length > 0);
}
