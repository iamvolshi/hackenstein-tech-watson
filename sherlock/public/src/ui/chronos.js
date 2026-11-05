import { escapeHtml } from "./shared.js";

export function buildChronosHourGrid(hourCounts = {}, selectedHour = null) {
    const hours = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, "0"));
    const counts = hours.map((h) => hourCounts[h] || 0);
    const maxCount = Math.max(...counts, 0);

    const getState = (count) => {
        if (count === 0) return "empty";
        if (count === maxCount && maxCount >= 3) return "high-signal";
        if (count >= maxCount * 0.5 && maxCount > 1) return "dense";
        if (count > 0) return "active";
        return "empty";
    };

    return hours.map((h) => {
        const count = hourCounts[h] || 0;
        const state = getState(count);
        const stateClass = ` chronos-hour-bucket--${state}`;
        const selectedClass = selectedHour === h ? " chronos-hour-bucket--selected" : "";
        return `
            <div class="chronos-hour-bucket${stateClass}${selectedClass}" data-hour="${h}">
                <span class="hour-label">${h}:00</span>
                <span class="hour-dot"></span>
                <span class="hour-count">${count}</span>
            </div>
        `;
    }).join("");
}

function toMs(value) {
    if (!value) return null;
    if (typeof value.toMillis === "function") return value.toMillis();
    if (typeof value.seconds === "number") return (value.seconds * 1000) + Math.floor((value.nanoseconds || 0) / 1e6);
    if (value instanceof Date) return value.getTime();
    if (typeof value === "number") return value;
    if (typeof value === "string") {
        const parsed = Date.parse(value);
        return Number.isFinite(parsed) ? parsed : null;
    }
    return null;
}

export function getChronosTimestampInfo(artifact) {
    if (!artifact) return null;
    const data = typeof artifact.data === "function" ? artifact.data() : artifact;
    if (!data) return null;
    const rm = data.rawMetadata || {};

    const checks = (list) => {
        for (const { field, val } of list) {
            const ms = toMs(val);
            if (ms !== null) return { field, ms };
        }
        return null;
    };

    const l1 = checks([
        { field: "rawMetadata.createdAt", val: rm.createdAt },
        { field: "rawMetadata.modifiedAt", val: rm.modifiedAt },
        { field: "rawMetadata.lastModified", val: rm.lastModified },
        { field: "rawMetadata.dateCreated", val: rm.dateCreated },
        { field: "rawMetadata.dateModified", val: rm.dateModified },
        { field: "rawMetadata.exifDateTimeOriginal", val: rm.exifDateTimeOriginal },
        { field: "rawMetadata.messageTimestamp", val: rm.messageTimestamp },
        { field: "rawMetadata.sentAt", val: rm.sentAt },
        { field: "rawMetadata.capturedAt", val: rm.capturedAt },
        { field: "occurredAt", val: data.occurredAt },
        { field: "timestampMarker", val: data.timestampMarker },
    ]);
    if (l1) return { timestampMs: l1.ms, field: l1.field, level: 1, label: "Original artifact timestamp", note: null };

    const l2 = checks([
        { field: "rawMetadata.exportedAt", val: rm.exportedAt },
        { field: "rawMetadata.sourceCreatedAt", val: rm.sourceCreatedAt },
        { field: "rawMetadata.sourceModifiedAt", val: rm.sourceModifiedAt },
        { field: "createdAt", val: data.createdAt },
        { field: "updatedAt", val: data.updatedAt },
    ]);
    if (l2) return { timestampMs: l2.ms, field: l2.field, level: 2, label: "Source/export timestamp", note: null };

    const l3 = checks([
        { field: "processedAt", val: data.processedAt },
        { field: "ingestedAt", val: data.ingestedAt },
        { field: "completedAt", val: data.completedAt },
    ]);
    if (l3) return { timestampMs: l3.ms, field: l3.field, level: 3, label: "Ingestion timestamp", note: "This is when Sherlock processed the artifact, not necessarily when the original work happened." };

    return null;
}

export function getArtifactTimestamp(artifact) {
    const info = getChronosTimestampInfo(artifact);
    return info ? info.timestampMs : null;
}

export function matchChronosTime(timestampMs, selectedDayKey, selectedHourKey) {
    if (!Number.isFinite(timestampMs) || timestampMs <= 0) return false;
    if (!selectedDayKey) return false;
    const date = new Date(timestampMs);
    const y = date.getFullYear();
    const m = String(date.getMonth() + 1).padStart(2, "0");
    const d = String(date.getDate()).padStart(2, "0");
    const artifactDayKey = `${y}-${m}-${d}`;
    if (artifactDayKey !== selectedDayKey) return false;
    if (selectedHourKey) {
        const h = String(date.getHours()).padStart(2, "0");
        if (h !== selectedHourKey) return false;
    }
    return true;
}

export function buildChronosArtifactCard(docSnap, timestampMs, selectedArtifactId = null) {
    const data = typeof docSnap.data === "function" ? docSnap.data() : docSnap;
    // Support both artifact format (title, createdAt, messageCount, etc.) and scanResults format (rawMetadata)
    const isArtifact = data.type === "conversation" || data.provider || data.messageCount != null;
    const title = isArtifact ? (data.title || "Untitled") : (data.rawMetadata?.title || data.sourceId || data.fileName || "Untitled Artifact");
    const time = timestampMs ? new Date(timestampMs).toLocaleString() : (isArtifact ? (data.createdAt ? new Date(data.createdAt).toLocaleString() : "Unknown") : "Unknown");
    const mime = isArtifact ? (data.provider || "conversation") : (data.rawMetadata?.mimeType || data.mimeType || "Unknown");
    const selected = (data.id === selectedArtifactId || docSnap.id === selectedArtifactId) ? " chronos-session-card--selected" : "";
    const tsInfo = getChronosTimestampInfo(docSnap);
    const level = tsInfo ? tsInfo.level : null;
    const levelClass = level ? `chronos-badge--l${level}` : "";
    const messageCount = isArtifact ? (data.messageCount || 0) : 0;
    const charCount = isArtifact ? (data.charCount || 0) : 0;
    const sourceFileName = isArtifact ? (data.sourceFileName || "unknown") : (data.rawMetadata?.fileName || data.fileName || "unknown");
    const provider = isArtifact ? (data.provider || "unknown") : "unknown";
    const artifactId = isArtifact ? (data.id || docSnap.id || "") : (docSnap.id || "");
    return `
        <div class="chronos-session-card${selected}" data-artifact-id="${escapeHtml(artifactId)}">
            <div class="chronos-session-card-top">
                <span class="chronos-session-card-title">${escapeHtml(String(title).slice(0, 60))}</span>
                <span class="chronos-session-card-time">${escapeHtml(time)}</span>
            </div>
            <div class="chronos-session-card-body">
                <span class="chronos-session-tag chronos-session-tag--signal">${escapeHtml(data.sourceId ? "Linked" : "Orphan")}</span>
                <span class="chronos-session-tag">${escapeHtml(`${messageCount} msgs / ${charCount} chars`)}</span>
                <span class="chronos-session-tag">${escapeHtml(sourceFileName)}</span>
                <span class="chronos-session-tag">${escapeHtml(provider)}</span>
                ${level ? `<span class="chronos-session-tag chronos-badge ${levelClass}">L${level}</span>` : ""}
            </div>
        </div>
    `;
}

export function buildEvidenceInspector(docSnap) {
    const data = typeof docSnap.data === "function" ? docSnap.data() : docSnap;
    const isArtifact = data.type === "conversation" || data.provider || data.messageCount != null;
    const id = docSnap.id || "";
    const title = isArtifact ? (data.displayName || data.title || "Untitled Conversation") : (data.rawMetadata?.title || data.fileName || data.sourceId || "Untitled Artifact");
    const originalFileName = isArtifact ? (data.originalFileName || null) : null;
    const provider = isArtifact ? (data.provider || "unknown") : "unknown";
    const messageCount = isArtifact ? (data.messageCount ?? 0) : 0;
    const charCount = isArtifact ? (data.charCount ?? 0) : 0;
    const sourceFileName = isArtifact ? (data.sourceFileName || "unknown") : (data.rawMetadata?.fileName || data.fileName || "unknown");
    const sourceStoragePath = isArtifact ? (data.sourceStoragePath || "") : "";
    const preview = isArtifact ? (data.preview || "") : "";
    const mime = isArtifact ? (data.provider ? `chat/${data.provider}` : "conversation") : (data.rawMetadata?.mimeType || data.mimeType || "Unknown");
    const status = isArtifact ? "processed" : (data.processingStatus || data.status || "processed");
    const tsInfo = getChronosTimestampInfo(docSnap);
    const chronosTime = tsInfo ? new Date(tsInfo.timestampMs).toLocaleString() : "Unavailable";
    const summary = isArtifact ? preview : (data.rawMetadata?.summary || "");
    const extractedPreview = isArtifact ? preview : (data.extractedContent
        ? (typeof data.extractedContent === "string" ? data.extractedContent.slice(0, 300) : JSON.stringify(data.extractedContent).slice(0, 300))
        : "");
    const errorMsg = data.error?.message || data.error || "";
    const confidence = data.confidence != null ? data.confidence : null;
    const rawMeta = isArtifact
        ? [
            ["provider", data.provider],
            ["conversationId", data.conversationId],
            ["conversationIndex", data.conversationIndex],
            ["sourceFileName", data.sourceFileName],
            ["sourceStoragePath", data.sourceStoragePath],
            ["importedAt", data.importedAt],
            ["checksum", data.checksum]
          ].filter(([, v]) => v != null && v !== "")
        : (data.rawMetadata ? Object.entries(data.rawMetadata).filter(([k]) => !["title", "summary", "mimeType"].includes(k)).slice(0, 8) : []);

    return `
        <div class="chronos-inspector-content">
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Artifact</span>
                <span class="chronos-inspector-value">${escapeHtml(String(title).slice(0, 80))}</span>
            </div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Artifact ID</span>
                <span class="chronos-inspector-value chronos-inspector-mono">${escapeHtml(id)}</span>
            </div>
            <div class="chronos-inspector-divider"></div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Source ID</span>
                <span class="chronos-inspector-value chronos-inspector-mono">${escapeHtml(data.sourceId || "none")}</span>
            </div>
            ${isArtifact ? `
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Provider</span>
                <span class="chronos-inspector-value chronos-inspector-mono">${escapeHtml(provider)}</span>
            </div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Messages</span>
                <span class="chronos-inspector-value chronos-inspector-mono">${escapeHtml(String(messageCount))}</span>
            </div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Characters</span>
                <span class="chronos-inspector-value chronos-inspector-mono">${escapeHtml(String(charCount))}</span>
            </div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Source File</span>
                <span class="chronos-inspector-value chronos-inspector-mono">${escapeHtml(sourceFileName)}</span>
            </div>
            ${originalFileName ? `
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Original Export Name</span>
                <span class="chronos-inspector-value chronos-inspector-mono">${escapeHtml(originalFileName)}</span>
            </div>
            ` : ""}
            ` : `
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">MIME Type</span>
                <span class="chronos-inspector-value chronos-inspector-mono">${escapeHtml(mime)}</span>
            </div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Processing Status</span>
                <span class="chronos-inspector-value">${escapeHtml(status)}</span>
            </div>
            `}
            <div class="chronos-inspector-divider"></div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Chronos Timestamp</span>
                <span class="chronos-inspector-value">${escapeHtml(chronosTime)}</span>
            </div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Timestamp Source</span>
                <span class="chronos-inspector-value chronos-inspector-mono">${escapeHtml(tsInfo ? tsInfo.field : "none")}</span>
            </div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Timestamp Authority</span>
                <span class="chronos-inspector-value">${escapeHtml(tsInfo ? tsInfo.label : "none")}</span>
                ${tsInfo && tsInfo.note ? `<span class="chronos-inspector-note">${escapeHtml(tsInfo.note)}</span>` : ""}
            </div>
            ${confidence !== null ? `
                <div class="chronos-inspector-divider"></div>
                <div class="chronos-inspector-section">
                    <span class="chronos-inspector-label">Confidence</span>
                    <span class="chronos-inspector-value">${escapeHtml(String(confidence))}</span>
                </div>
            ` : ""}
            ${summary ? `
                <div class="chronos-inspector-divider"></div>
                <div class="chronos-inspector-section">
                    <span class="chronos-inspector-label">Summary</span>
                    <p class="chronos-inspector-text">${escapeHtml(summary)}</p>
                </div>
            ` : ""}
            ${extractedPreview ? `
                <div class="chronos-inspector-divider"></div>
                <div class="chronos-inspector-section">
                    <span class="chronos-inspector-label">Extracted Preview</span>
                    <p class="chronos-inspector-text chronos-inspector-preview">${escapeHtml(extractedPreview)}${extractedPreview.length >= 300 ? "..." : ""}</p>
                </div>
            ` : ""}
            ${errorMsg ? `
                <div class="chronos-inspector-divider"></div>
                <div class="chronos-inspector-section">
                    <span class="chronos-inspector-label">Errors</span>
                    <p class="chronos-inspector-text chronos-inspector-error">${escapeHtml(String(errorMsg))}</p>
                </div>
            ` : ""}
            ${rawMeta.length ? `
                <div class="chronos-inspector-divider"></div>
                <div class="chronos-inspector-section">
                    <span class="chronos-inspector-label">Metadata</span>
                    <div class="chronos-inspector-meta-list">
                        ${rawMeta.map(([k, v]) => `
                            <span class="chronos-inspector-meta-item"><span class="chronos-inspector-meta-key">${escapeHtml(k)}</span> ${escapeHtml(String(v ?? "null").slice(0, 40))}</span>
                        `).join("")}
                    </div>
                </div>
            ` : ""}
        </div>
    `;
}

export function buildChronosSourceInspector({ sourceId, sourceMeta, authorityMix, typeMix, qualityLabel, timeSpan, artifactCount, artifacts, selectedHourKey }) {
    const displayName = sourceMeta && sourceMeta.fileName ? escapeHtml(String(sourceMeta.fileName)) : `Source: ${escapeHtml(String(sourceId))}`;
    const authChips = [];
    if (authorityMix) {
        if (authorityMix.l1 > 0) authChips.push(`<span class="chronos-summary-chip chronos-summary-chip--l1">L1: ${authorityMix.l1}</span>`);
        if (authorityMix.l2 > 0) authChips.push(`<span class="chronos-summary-chip chronos-summary-chip--l2">L2: ${authorityMix.l2}</span>`);
        if (authorityMix.l3 > 0) authChips.push(`<span class="chronos-summary-chip chronos-summary-chip--l3">L3: ${authorityMix.l3}</span>`);
        if (authorityMix.missing > 0) authChips.push(`<span class="chronos-summary-chip chronos-summary-chip--missing">Missing: ${authorityMix.missing}</span>`);
    }
    const typeChips = [];
    if (typeMix) {
        if (typeMix.image > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--image">Images: ${typeMix.image}</span>`);
        if (typeMix.pdf > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--pdf">PDFs: ${typeMix.pdf}</span>`);
        if (typeMix.text > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--text">Text: ${typeMix.text}</span>`);
        if (typeMix.json > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--json">JSON: ${typeMix.json}</span>`);
        if (typeMix.other > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--other">Other: ${typeMix.other}</span>`);
    }
    const artList = artifacts.slice(0, 10).map((d) => {
        const data = typeof d.data === "function" ? d.data() : d;
        const title = data.rawMetadata?.title || data.fileName || data.sourceId || "Untitled";
        const info = getChronosTimestampInfo(d);
        const time = info ? new Date(info.timestampMs).toLocaleString() : "No timestamp";
        const level = info ? `L${info.level}` : "–";
        return `<div class="chronos-source-inspector-artifact"><span class="chronos-source-inspector-art-title">${escapeHtml(String(title).slice(0, 50))}</span><span class="chronos-source-inspector-art-meta">${escapeHtml(time)} · ${level}</span></div>`;
    }).join("");
    const overflow = artifacts.length > 10 ? `<div class="chronos-source-inspector-overflow">… and ${artifacts.length - 10} more</div>` : "";
    return `
        <div class="chronos-inspector-content">
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Source</span>
                <span class="chronos-inspector-value">${displayName}</span>
            </div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Source ID</span>
                <span class="chronos-inspector-value chronos-inspector-mono">${escapeHtml(String(sourceId))}</span>
            </div>
            ${qualityLabel ? `
            <div class="chronos-inspector-divider"></div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Chronos Quality</span>
                <span class="chronos-inspector-value">${escapeHtml(qualityLabel)}</span>
            </div>` : ""}
            ${timeSpan ? `
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Active Span</span>
                <span class="chronos-inspector-value">${escapeHtml(timeSpan)}</span>
            </div>` : ""}
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Total Artifacts</span>
                <span class="chronos-inspector-value">${artifactCount}</span>
            </div>
            ${authChips.length ? `
            <div class="chronos-inspector-divider"></div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Authority Distribution</span>
                <div class="chronos-inspector-chips">${authChips.join(" · ")}</div>
            </div>` : ""}
            ${typeChips.length ? `
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Type Distribution</span>
                <div class="chronos-inspector-chips">${typeChips.join(" · ")}</div>
            </div>` : ""}
            ${sourceMeta ? `
            <div class="chronos-inspector-divider"></div>
            ${sourceMeta.fileName ? `
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Original File</span>
                <span class="chronos-inspector-value chronos-inspector-mono">${escapeHtml(String(sourceMeta.fileName))}</span>
            </div>` : ""}
            ${sourceMeta.mimeType ? `
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">MIME Type</span>
                <span class="chronos-inspector-value chronos-inspector-mono">${escapeHtml(String(sourceMeta.mimeType))}</span>
            </div>` : ""}
            ${sourceMeta.uploadedAt ? (() => {
                const ts = typeof sourceMeta.uploadedAt.toMillis === "function" ? sourceMeta.uploadedAt.toMillis() : null;
                return ts ? `
                <div class="chronos-inspector-section">
                    <span class="chronos-inspector-label">Uploaded At</span>
                    <span class="chronos-inspector-value">${escapeHtml(new Date(ts).toLocaleString())}</span>
                </div>` : "";
            })() : ""}` : ""}
            <div class="chronos-inspector-divider"></div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Artifacts (${artifacts.length})</span>
                <div class="chronos-source-inspector-list">${artList}${overflow}</div>
            </div>
        </div>
    `;
}

export function buildChronosCandidateSessionGroup({ startTime, endTime, artifacts, cardsHtml, selectedArtifactId, sourceCount, authorityMix, typeMix, qualityLabel, candidateId = "", selectedCandidateSessionId = null }) {
    const startLabel = new Date(startTime).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    const endLabel = new Date(endTime).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    const duration = Math.round((endTime - startTime) / 60000);
    const durationLabel = duration < 1 ? "<1m" : duration < 60 ? `${duration}m` : `${Math.floor(duration / 60)}h ${duration % 60}m`;
    const count = artifacts.length;
    const isSingle = count === 1;

    const authChips = [];
    if (authorityMix) {
        if (authorityMix.l1 > 0) authChips.push(`<span class="chronos-summary-chip chronos-summary-chip--l1">L1: ${authorityMix.l1}</span>`);
        if (authorityMix.l2 > 0) authChips.push(`<span class="chronos-summary-chip chronos-summary-chip--l2">L2: ${authorityMix.l2}</span>`);
        if (authorityMix.l3 > 0) authChips.push(`<span class="chronos-summary-chip chronos-summary-chip--l3">L3: ${authorityMix.l3}</span>`);
        if (authorityMix.missing > 0) authChips.push(`<span class="chronos-summary-chip chronos-summary-chip--missing">Missing: ${authorityMix.missing}</span>`);
    }

    const typeChips = [];
    if (typeMix) {
        if (typeMix.image > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--image">Images: ${typeMix.image}</span>`);
        if (typeMix.pdf > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--pdf">PDFs: ${typeMix.pdf}</span>`);
        if (typeMix.text > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--text">Text: ${typeMix.text}</span>`);
        if (typeMix.json > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--json">JSON: ${typeMix.json}</span>`);
        if (typeMix.other > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--other">Other: ${typeMix.other}</span>`);
    }

    const qualityHtml = qualityLabel ? `<span class="chronos-quality-badge chronos-quality--${qualityLabel === "Strong chronology" ? "strong" : qualityLabel === "Ingestion-based" ? "ingestion" : qualityLabel === "Mixed chronology" ? "mixed" : "weak"}">${escapeHtml(qualityLabel)}</span>` : "";
    const selectedClass = selectedCandidateSessionId === candidateId ? " chronos-candidate-group--selected" : "";

    return `
        <div class="chronos-candidate-group${selectedClass}" data-candidate-id="${escapeHtml(candidateId)}">
            <div class="chronos-candidate-header">
                <span class="chronos-candidate-label">${isSingle ? "Single-artifact candidate" : "Candidate Session"}</span>
                <span class="chronos-candidate-time">${escapeHtml(startLabel)} – ${escapeHtml(endLabel)}</span>
            </div>
            <div class="chronos-summary-row">
                <span class="chronos-candidate-meta">${count} artifact${count !== 1 ? "s" : ""} · ${escapeHtml(durationLabel)}</span>
                ${sourceCount !== undefined ? `<span class="chronos-candidate-meta">${sourceCount} source${sourceCount !== 1 ? "s" : ""}</span>` : ""}
                ${qualityHtml}
            </div>
            ${authChips.length ? `<div class="chronos-summary-row">${authChips.join(" · ")}</div>` : ""}
            ${typeChips.length ? `<div class="chronos-summary-row">${typeChips.join(" · ")}</div>` : ""}
            <div class="chronos-source-cards">${cardsHtml}</div>
        </div>
    `;
}

export function buildChronosCandidateSessionInspector({ startTime, endTime, artifacts, authorityMix, typeMix, sourceCount, qualityLabel, selectedHourKey }) {
    const startLabel = new Date(startTime).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const endLabel = new Date(endTime).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const duration = Math.round((endTime - startTime) / 60000);
    const durationLabel = duration < 1 ? "<1m" : duration < 60 ? `${duration}m` : `${Math.floor(duration / 60)}h ${duration % 60}m`;
    const isSingle = artifacts.length === 1;
    const authChips = [];
    if (authorityMix) {
        if (authorityMix.l1 > 0) authChips.push(`<span class="chronos-summary-chip chronos-summary-chip--l1">L1: ${authorityMix.l1}</span>`);
        if (authorityMix.l2 > 0) authChips.push(`<span class="chronos-summary-chip chronos-summary-chip--l2">L2: ${authorityMix.l2}</span>`);
        if (authorityMix.l3 > 0) authChips.push(`<span class="chronos-summary-chip chronos-summary-chip--l3">L3: ${authorityMix.l3}</span>`);
        if (authorityMix.missing > 0) authChips.push(`<span class="chronos-summary-chip chronos-summary-chip--missing">Missing: ${authorityMix.missing}</span>`);
    }
    const typeChips = [];
    if (typeMix) {
        if (typeMix.image > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--image">Images: ${typeMix.image}</span>`);
        if (typeMix.pdf > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--pdf">PDFs: ${typeMix.pdf}</span>`);
        if (typeMix.text > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--text">Text: ${typeMix.text}</span>`);
        if (typeMix.json > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--json">JSON: ${typeMix.json}</span>`);
        if (typeMix.other > 0) typeChips.push(`<span class="chronos-summary-chip chronos-summary-chip--other">Other: ${typeMix.other}</span>`);
    }
    const artList = artifacts.slice(0, 15).map((d) => {
        const data = typeof d.data === "function" ? d.data() : d;
        const title = data.rawMetadata?.title || data.fileName || data.sourceId || "Untitled";
        const info = getChronosTimestampInfo(d);
        const time = info ? new Date(info.timestampMs).toLocaleString() : "No timestamp";
        const level = info ? `L${info.level}` : "–";
        return `<div class="chronos-source-inspector-artifact"><span class="chronos-source-inspector-art-title">${escapeHtml(String(title).slice(0, 50))}</span><span class="chronos-source-inspector-art-meta">${escapeHtml(time)} · ${level}</span></div>`;
    }).join("");
    const overflow = artifacts.length > 15 ? `<div class="chronos-source-inspector-overflow">… and ${artifacts.length - 15} more</div>` : "";
    return `
        <div class="chronos-inspector-content">
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Candidate Session</span>
                <span class="chronos-inspector-value">${escapeHtml(startLabel)} – ${escapeHtml(endLabel)}</span>
            </div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Duration</span>
                <span class="chronos-inspector-value">${escapeHtml(durationLabel)}</span>
            </div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Type</span>
                <span class="chronos-inspector-value">${isSingle ? "Single-artifact candidate" : "Time-window cluster"}</span>
            </div>
            ${qualityLabel ? `
            <div class="chronos-inspector-divider"></div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Chronos Quality</span>
                <span class="chronos-inspector-value">${escapeHtml(qualityLabel)}</span>
            </div>` : ""}
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Total Artifacts</span>
                <span class="chronos-inspector-value">${artifacts.length}</span>
            </div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Sources</span>
                <span class="chronos-inspector-value">${sourceCount !== undefined ? sourceCount : "–"}</span>
            </div>
            ${authChips.length ? `
            <div class="chronos-inspector-divider"></div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Authority Distribution</span>
                <div class="chronos-inspector-chips">${authChips.join(" · ")}</div>
            </div>` : ""}
            ${typeChips.length ? `
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Type Distribution</span>
                <div class="chronos-inspector-chips">${typeChips.join(" · ")}</div>
            </div>` : ""}
            <div class="chronos-inspector-divider"></div>
            <div class="chronos-inspector-section">
                <span class="chronos-inspector-label">Artifacts (${artifacts.length})</span>
                <div class="chronos-source-inspector-list">${artList}${overflow}</div>
            </div>
            <div class="chronos-inspector-divider"></div>
            <div class="chronos-inspector-note">Grouped by timestamp proximity. Not yet confirmed as a recovered session.</div>
        </div>
    `;
}

export function buildChronosEmptyState(title, body = "", meta = null, icon = "fa-receipt") {
    return `
        <div class="chronos-empty-state">
            <i class="fa-solid ${escapeHtml(icon)}"></i>
            <strong>${escapeHtml(title)}</strong>
            ${body ? `<p>${escapeHtml(body)}</p>` : ""}
            ${meta ? `<span class="chronos-empty-meta">${escapeHtml(meta)}</span>` : ""}
        </div>
    `;
}

export function buildChronosNotice(title, body = "") {
    return `
        <div class="chronos-notice">
            <strong>${escapeHtml(title)}</strong>
            ${body ? `<span>${escapeHtml(body)}</span>` : ""}
        </div>
    `;
}

export function buildChronosFeedEmpty(reason = "select_day") {
    const messages = {
        select_day: {
            title: "Select a day from the Chronos rail",
            body: "The 24-hour grid will show artifact activity for the selected day.",
            meta: null
        },
        no_matches: {
            title: "No timestamped artifacts found",
            body: "Chronos may have bucket activity, but no scan result artifacts are directly linked to this selected time yet.",
            meta: null
        },
        timestamps_missing: {
            title: "Some artifacts could not be placed in Chronos",
            body: "These items are missing usable original, source, or ingestion timestamps.",
            meta: null
        }
    };
    const msg = messages[reason] || messages.no_matches;
    return buildChronosEmptyState(msg.title, msg.body, msg.meta, "fa-receipt");
}

export function buildChronosGridEmpty(hasDaySelected) {
    if (!hasDaySelected) {
        return buildChronosEmptyState(
            "Select a day from the Chronos rail",
            "The 24-hour grid will show artifact activity for the selected day.",
            null,
            "fa-calendar-day"
        );
    }
    return buildChronosEmptyState(
        "No hour-level activity found for this day",
        "The Chronos timeline has no bucket entries matching this date. Try a different day.",
        null,
        "fa-calendar-day"
    );
}

export function buildRecoveredSessionPlaceholder() {
    return buildChronosFeedEmpty("select_day");
}

export function buildEvidenceInspectorPlaceholder() {
    return `
        <div class="chronos-evidence-placeholder">
            <i class="fa-solid fa-magnifying-glass"></i>
            <strong>Select an artifact</strong>
            <p>Evidence details, timestamp authority, extracted text, and metadata will appear here.</p>
        </div>
    `;
}

export function buildChronosFeedToggle(currentMode) {
    const timeActive = currentMode === "time" ? " chronos-toggle-btn--active" : "";
    const sourceActive = currentMode === "source" ? " chronos-toggle-btn--active" : "";
    const sessionsActive = currentMode === "sessions" ? " chronos-toggle-btn--active" : "";
    return `
        <button class="chronos-toggle-btn${timeActive}" data-feed-mode="time">By Time</button>
        <button class="chronos-toggle-btn${sourceActive}" data-feed-mode="source">By Source</button>
        <button class="chronos-toggle-btn${sessionsActive}" data-feed-mode="sessions">Candidates</button>
    `;
}

export function buildChronosDistStrip(hourCounts, selectedHourKey) {
    if (!hourCounts) return "";
    const values = Object.values(hourCounts);
    const maxCount = values.length > 0 ? Math.max(...values) : 0;
    const segments = Array.from({ length: 24 }, (_, i) => {
        const h = String(i).padStart(2, "0");
        const count = hourCounts[h] || 0;
        let cls = "chronos-dist-seg";
        if (count === 0) {
            cls += " chronos-dist-seg--empty";
        } else if (count === maxCount && count > 0 && maxCount > 1) {
            cls += " chronos-dist-seg--peak";
        } else {
            cls += " chronos-dist-seg--active";
        }
        if (h === selectedHourKey && count > 0) {
            cls += " chronos-dist-seg--hl";
        }
        const label = count > 0 ? `${h}:00 — ${count} artifact${count !== 1 ? "s" : ""}` : `${h}:00`;
        return `<div class="${cls}" title="${escapeHtml(label)}"></div>`;
    }).join("");
    return `<div class="chronos-dist-strip" title="Artifact distribution across hours">${segments}</div>`;
}

export function buildChronosSourceGroup({ sourceId, cardsHtml, count, sourceMeta = null, authorityMix = null, typeMix = null, distStrip = null, qualityLabel = null, qualityClass = null, timeSpan = null, selectedSourceId = null }) {
    const label = count === 1 ? "artifact" : "artifacts";
    let displayName;
    if (sourceId === "Unassigned Source") {
        displayName = "Unassigned Source";
    } else if (sourceMeta && sourceMeta.fileName) {
        displayName = escapeHtml(String(sourceMeta.fileName));
    } else {
        displayName = `Source: ${escapeHtml(String(sourceId))}`;
    }

    let qualityHtml = "";
    if (qualityLabel) {
        const qCls = qualityClass ? ` chronos-quality--${qualityClass}` : "";
        qualityHtml = `<span class="chronos-quality-badge${qCls}">${escapeHtml(qualityLabel)}</span>`;
    }

    let timeSpanHtml = "";
    if (timeSpan) {
        timeSpanHtml = `<span class="chronos-timespan-chip">${escapeHtml(timeSpan)}</span>`;
    }

    const statusHtml = (qualityHtml || timeSpanHtml) ? `<div class="chronos-summary-row chronos-status-row">${qualityHtml}${timeSpanHtml}</div>` : "";

    let authorityHtml = "";
    if (authorityMix) {
        const chips = [];
        if (authorityMix.l1 > 0) chips.push(`<span class="chronos-summary-chip chronos-summary-chip--l1">L1: ${authorityMix.l1}</span>`);
        if (authorityMix.l2 > 0) chips.push(`<span class="chronos-summary-chip chronos-summary-chip--l2">L2: ${authorityMix.l2}</span>`);
        if (authorityMix.l3 > 0) chips.push(`<span class="chronos-summary-chip chronos-summary-chip--l3">L3: ${authorityMix.l3}</span>`);
        if (authorityMix.missing > 0) chips.push(`<span class="chronos-summary-chip chronos-summary-chip--missing">Missing: ${authorityMix.missing}</span>`);
        if (chips.length > 0) authorityHtml = `<div class="chronos-summary-row">${chips.join(" · ")}</div>`;
    }

    let typeHtml = "";
    if (typeMix) {
        const chips = [];
        if (typeMix.image > 0) chips.push(`<span class="chronos-summary-chip chronos-summary-chip--image">Images: ${typeMix.image}</span>`);
        if (typeMix.pdf > 0) chips.push(`<span class="chronos-summary-chip chronos-summary-chip--pdf">PDFs: ${typeMix.pdf}</span>`);
        if (typeMix.text > 0) chips.push(`<span class="chronos-summary-chip chronos-summary-chip--text">Text: ${typeMix.text}</span>`);
        if (typeMix.json > 0) chips.push(`<span class="chronos-summary-chip chronos-summary-chip--json">JSON: ${typeMix.json}</span>`);
        if (typeMix.other > 0) chips.push(`<span class="chronos-summary-chip chronos-summary-chip--other">Other: ${typeMix.other}</span>`);
        if (chips.length > 0) typeHtml = `<div class="chronos-summary-row">${chips.join(" · ")}</div>`;
    }

    let metaHtml = "";
    if (sourceMeta) {
        const parts = [];
        if (sourceMeta.fileName) parts.push(escapeHtml(String(sourceMeta.fileName)));
        if (sourceMeta.mimeType) parts.push(escapeHtml(String(sourceMeta.mimeType)));
        if (sourceMeta.uploadedAt) {
            const ts = typeof sourceMeta.uploadedAt.toMillis === "function" ? sourceMeta.uploadedAt.toMillis() : null;
            if (ts) parts.push(`Uploaded: ${new Date(ts).toLocaleDateString()}`);
        }
        if (parts.length > 0) metaHtml = `<div class="chronos-summary-row chronos-summary-meta">${parts.join(" · ")}</div>`;
    }

    const selectedClass = selectedSourceId === sourceId ? " chronos-source-group--selected" : "";
    return `
        <div class="chronos-source-group${selectedClass}" data-source-id="${escapeHtml(sourceId)}">
            <div class="chronos-source-header">
                <span class="chronos-source-name">${displayName}</span>
                <span class="chronos-source-count">${count} ${label}</span>
            </div>
            ${statusHtml}
            ${distStrip ? `<div class="chronos-summary-row">${distStrip}</div>` : ""}
            ${authorityHtml}${typeHtml}${metaHtml}
            <div class="chronos-source-cards">${cardsHtml}</div>
        </div>
    `;
}
