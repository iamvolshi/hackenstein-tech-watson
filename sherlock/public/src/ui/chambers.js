import { extToClass, formatBytes } from "./formatters.js";
import { escapeHtml } from "./shared.js";

const CHAMBERS_LAYOUT_STYLES = `
<style id="sherlock-evidence-workspace-styles">
  body:not(.sherlock-landing-active) #workspace-evidence {
    max-width: none !important;
    margin: 0 !important;
    padding: 0 !important;
    height: calc(100dvh - 72px) !important;
    min-height: 620px !important;
    overflow: hidden !important;
  }
  body:not(.sherlock-landing-active) #workspace-evidence .workspace-tab-bar {
    display: none !important;
  }
  body:not(.sherlock-landing-active) #workspace-evidence .workspace-tab-content,
  body:not(.sherlock-landing-active) #workspace-evidence .tab-pane,
  body:not(.sherlock-landing-active) #workspace-evidence #vault-content {
    min-height: 0 !important;
    height: 100% !important;
  }
  body:not(.sherlock-landing-active) #workspace-evidence .workspace-tab-content {
    height: 100% !important;
    padding: 0 !important;
  }
  body:not(.sherlock-landing-active) #workspace-evidence #vault-content {
    padding: 12px !important;
    overflow: hidden !important;
  }
  .ev-workspace {
    height: 100% !important;
    min-height: 0 !important;
    display: flex !important;
    flex-direction: column !important;
    overflow: hidden !important;
    border: 1px solid var(--sites-line, var(--clean-border, #dce2de)) !important;
    border-radius: 10px !important;
    background: var(--sites-panel, var(--clean-surface, #fff)) !important;
  }
  .ev-toolbar {
    flex: 0 0 auto !important;
    min-height: 64px !important;
    padding: 10px 14px !important;
    display: grid !important;
    grid-template-columns: 1fr auto 1fr !important;
    grid-template-areas: "left center right" !important;
    gap: 14px !important;
    align-items: center !important;
    border-bottom: 1px solid var(--sites-line, var(--clean-border, #dce2de)) !important;
  }
  .ev-toolbar-left,
  .ev-toolbar-right {
    display: flex !important;
    align-items: center !important;
    gap: 10px !important;
    min-width: 0 !important;
    overflow: hidden !important;
  }
  .ev-toolbar-left {
    justify-self: start !important;
    grid-area: left !important;
  }
  .ev-toolbar-center {
    min-width: 0 !important;
    width: var(--ev-search-width, 320px) !important;
    justify-self: center !important;
    grid-area: center !important;
  }
  .ev-toolbar-right {
    justify-content: flex-end !important;
    justify-self: end !important;
    grid-area: right !important;
    flex-wrap: wrap !important;
  }
  .ev-title {
    margin: 0 !important;
    font-size: 18px !important;
    line-height: 1 !important;
  }
  .ev-count {
    white-space: nowrap !important;
  }
  .ev-search-wrap,
  .ev-search {
    width: 100% !important;
  }
  .ev-summary-rail {
    flex: 0 0 auto !important;
    min-height: 68px !important;
    display: grid !important;
    grid-template-columns: repeat(4, minmax(110px, 1fr)) minmax(210px, 1.35fr) !important;
    border-bottom: 1px solid var(--sites-line, var(--clean-border, #dce2de)) !important;
    background: color-mix(in srgb, var(--sites-panel, var(--clean-surface, #fff)) 88%, var(--sites-ink, var(--clean-text, #17201d)) 4%) !important;
  }
  .ev-summary-metric {
    min-width: 0 !important;
    padding: 12px 16px !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: center !important;
    border-right: 1px solid var(--sites-line, var(--clean-border, #dce2de)) !important;
  }
  .ev-summary-metric:last-child {
    border-right: 0 !important;
  }
  .ev-summary-label {
    color: var(--sites-muted, var(--clean-text-3, #7f8b86)) !important;
    font-family: "IBM Plex Mono", monospace !important;
    font-size: 9px !important;
    font-weight: 700 !important;
    letter-spacing: 0.12em !important;
    text-transform: uppercase !important;
  }
  .ev-summary-value {
    margin-top: 4px !important;
    color: var(--sites-ink, var(--clean-text, #17201d)) !important;
    font-size: 18px !important;
    font-weight: 650 !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    white-space: nowrap !important;
  }
  .ev-summary-metric--range .ev-summary-value {
    font-size: 13px !important;
    font-weight: 550 !important;
  }
  .ev-body {
    flex: 1 1 auto !important;
    min-height: 0 !important;
    display: grid !important;
    grid-template-columns: minmax(560px, 1.35fr) minmax(360px, 0.85fr) !important;
    overflow: hidden !important;
  }
  .ev-list-panel,
  .ev-preview-panel {
    min-width: 0 !important;
    min-height: 0 !important;
    height: 100% !important;
    overflow: auto !important;
  }
  .ev-list-panel {
    border-right: 1px solid var(--sites-line, var(--clean-border, #dce2de)) !important;
  }
  .ev-list {
    min-height: 100% !important;
    user-select: none !important;
    -webkit-user-select: none !important;
  }
  .ev-list .ev-row,
  .ev-list .ev-row * {
    user-select: none !important;
    -webkit-user-select: none !important;
  }
  .ev-preview-panel {
    display: flex !important;
    flex-direction: column !important;
    background: color-mix(in srgb, var(--sites-panel, var(--clean-surface, #fff)) 94%, var(--sites-ink, var(--clean-text, #17201d)) 2%) !important;
  }
  .ev-preview-header,
  .ev-preview-body,
  .ev-preview-section,
  .ev-preview-actions {
    flex: 0 0 auto !important;
  }
  .ev-preview-body {
    max-height: 38vh !important;
    overflow: auto !important;
  }
  .ev-preview-section {
    padding: 16px 18px !important;
    border-top: 1px solid var(--sites-line, var(--clean-border, #dce2de)) !important;
  }
  .ev-preview-section-label {
    margin-bottom: 10px !important;
    color: var(--sites-muted, var(--clean-text-3, #7f8b86)) !important;
    font-family: "IBM Plex Mono", monospace !important;
    font-size: 9px !important;
    font-weight: 700 !important;
    letter-spacing: 0.12em !important;
    text-transform: uppercase !important;
  }
  .ev-provenance-grid {
    display: grid !important;
    grid-template-columns: minmax(110px, 0.45fr) minmax(0, 1fr) !important;
    gap: 8px 12px !important;
    font-size: 12px !important;
  }
  .ev-provenance-key {
    color: var(--sites-muted, var(--clean-text-3, #7f8b86)) !important;
  }
  .ev-provenance-value {
    min-width: 0 !important;
    overflow-wrap: anywhere !important;
    color: var(--sites-ink, var(--clean-text, #17201d)) !important;
  }
  .ev-relationship-list,
  .ev-decision-list {
    display: grid !important;
    gap: 7px !important;
  }
  .ev-relationship-item,
  .ev-decision-item {
    padding: 9px 10px !important;
    border: 1px solid var(--sites-line, var(--clean-border, #dce2de)) !important;
    border-radius: 6px !important;
    font-size: 12px !important;
    line-height: 1.45 !important;
  }
  .ev-empty {
    min-height: 100% !important;
    padding: 48px 28px !important;
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: center !important;
    text-align: center !important;
  }
  .ev-empty-action {
    margin-top: 16px !important;
    min-height: 36px !important;
    padding: 0 14px !important;
    border: 1px solid var(--sites-line, var(--clean-border, #dce2de)) !important;
    border-radius: 6px !important;
    background: var(--sites-panel, var(--clean-surface, #fff)) !important;
    color: var(--sites-ink, var(--clean-text, #17201d)) !important;
    font-weight: 650 !important;
  }
  @media (max-width: 1100px) {
    .ev-toolbar {
      grid-template-columns: 1fr !important;
      grid-template-areas: "center" "left" "right" !important;
      row-gap: 8px !important;
    }
    .ev-toolbar-center {
      width: 100% !important;
      max-width: var(--ev-search-width, 320px) !important;
    }
    .ev-toolbar-left,
    .ev-toolbar-right {
      justify-self: center !important;
    }
    .ev-toolbar-right {
      justify-content: flex-start !important;
      flex-wrap: wrap !important;
    }
    .ev-summary-rail {
      grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
    }
    .ev-body {
      grid-template-columns: 1fr !important;
      overflow: auto !important;
    }
    .ev-list-panel {
      min-height: 420px !important;
      border-right: 0 !important;
      border-bottom: 1px solid var(--sites-line, var(--clean-border, #dce2de)) !important;
    }
    .ev-preview-panel {
      min-height: 420px !important;
    }
  }
</style>`;

export function buildChambersWorkspace(artifacts = [], sources = [], state = {}, scanResults = []) {
    const allArtifacts = normalizeArtifacts(
        Array.isArray(state.artifacts) && state.artifacts.length ? state.artifacts : artifacts
    );
    const contextualArtifacts = applyContextFilters(allArtifacts, state);
    const requestedFilter = state.evidenceFilter || "all";
    const requestedArtifacts = requestedFilter === "all"
        ? contextualArtifacts
        : contextualArtifacts.filter((artifact) => (artifact.evidenceClass || "unclassified") === requestedFilter);
    const currentFilter = requestedFilter !== "all" && requestedArtifacts.length === 0 && contextualArtifacts.length > 0
        ? "all"
        : requestedFilter;
    const visibleArtifacts = applyVaultSort(
        currentFilter === "all" ? contextualArtifacts : requestedArtifacts,
        state.vaultSort
    );
    const selectedId = visibleArtifacts.some((artifact) => artifact.vaultKey === state.selectedVaultArtifactId)
        ? state.selectedVaultArtifactId
        : (visibleArtifacts[0]?.vaultKey || null);
    const componentState = {
        ...state,
        artifacts: visibleArtifacts,
        selectedVaultArtifactId: selectedId,
        evidenceFilter: currentFilter,
        totalArtifactCount: allArtifacts.length
    };

    const streamHtml = buildChambersArtifactStream(visibleArtifacts, componentState);
    const previewHtml = buildChambersPreview(componentState, scanResults);
    const sourceOptions = sources.map((source) => {
        const active = state.activeSourceId === source.id;
        return `<option value="${escapeHtml(source.id)}"${active ? " selected" : ""}>${escapeHtml(source.title)} (${source.artifactCount})</option>`;
    }).join("");
    const linkedCount = allArtifacts.filter(isArtifactLinked).length;
    const dateRange = formatArtifactDateRange(allArtifacts);
    const shownLabel = visibleArtifacts.length === allArtifacts.length
        ? `${allArtifacts.length} artifact${allArtifacts.length === 1 ? "" : "s"}`
        : `${allArtifacts.length} total · ${visibleArtifacts.length} shown`;
    const evidenceSelection = state.evidenceSelection || new Set();
    const selectionCount = evidenceSelection.size;

    return `
        ${CHAMBERS_LAYOUT_STYLES}
        <div class="ev-workspace" data-chambers-workspace>
            <div class="ev-toolbar">
                <div class="ev-toolbar-left">
                    <h2 class="ev-title">Evidence</h2>
                    <span class="ev-count" data-artifact-count>${shownLabel}</span>
                </div>
                <div class="ev-toolbar-center">
                    <div class="ev-search-wrap">
                        <input class="ev-search" type="search" value="${escapeHtml(state.vaultSearchText || "")}" placeholder="Search filenames, conversations, and titles" data-chambers-search aria-label="Search evidence" />
                    </div>
                </div>
                <div class="ev-toolbar-right">
                    <div class="ev-source-select-wrap">
                        <label for="ev-source-filter" class="ev-visually-hidden">Filter by source</label>
                        <select id="ev-source-filter" class="ev-source-select" data-evidence-source>
                            <option value="">All sources</option>
                            ${sourceOptions}
                        </select>
                    </div>
                    <div class="ev-evidence-filter" data-evidence-filter role="group" aria-label="Evidence class filter">
                        <button class="ev-filter-btn${currentFilter === "primary" ? " ev-filter-btn--active" : ""}" data-evidence-class="primary">Primary</button>
                        <button class="ev-filter-btn${currentFilter === "secondary" ? " ev-filter-btn--active" : ""}" data-evidence-class="secondary">Secondary</button>
                        <button class="ev-filter-btn${currentFilter === "system" ? " ev-filter-btn--active" : ""}" data-evidence-class="system">System</button>
                        <button class="ev-filter-btn${currentFilter === "all" ? " ev-filter-btn--active" : ""}" data-evidence-class="all">All</button>
                    </div>
                </div>
            </div>
            <div class="ev-selection-bar" data-evidence-selection-bar>
                <span class="ev-selection-count" data-evidence-selection-count>${selectionCount} selected</span>
                <div class="ev-selection-actions">
                    <button type="button" class="ev-btn" data-evidence-action="clear-selection" ${selectionCount ? "" : "disabled"}>Clear Selection</button>
                    <button type="button" class="ev-btn" data-evidence-action="export-selected" ${selectionCount ? "" : "disabled"}>EXPORT SELECTED${selectionCount ? ` (${selectionCount})` : ""}</button>
                    <button type="button" class="ev-btn ev-btn--primary" data-evidence-action="add-to-watson" ${selectionCount ? "" : "disabled"}>ADD TO WATSON${selectionCount ? ` (${selectionCount})` : ""}</button>
                </div>
            </div>
            <div class="ev-summary-rail" aria-label="Evidence summary">
                ${buildSummaryMetric("Artifacts", allArtifacts.length)}
                ${buildSummaryMetric("Sources", sources.length)}
                ${buildSummaryMetric("Linked", linkedCount)}
                ${buildSummaryMetric("Unlinked", Math.max(0, allArtifacts.length - linkedCount))}
                ${buildSummaryMetric("Evidence range", dateRange, "ev-summary-metric--range")}
            </div>
            <div class="ev-body">
                <div class="ev-list-panel">${streamHtml}</div>
                <div class="ev-preview-panel">${previewHtml}</div>
            </div>
        </div>
    `;
}

function normalizeArtifacts(artifacts = []) {
    return artifacts.map((artifact, index) => {
        const vaultKey = artifact.vaultKey || artifact.id || artifact.artifactId || artifact.conversationId || `${artifact.sourceId || "source"}:${artifact.conversationIndex ?? index}`;
        return { ...artifact, id: artifact.id || vaultKey, vaultKey };
    }).sort((left, right) => getArtifactTime(right) - getArtifactTime(left));
}

function applyContextFilters(artifacts, state) {
    let result = state.activeSourceId
        ? artifacts.filter((artifact) => artifact.sourceId === state.activeSourceId)
        : artifacts;
    const query = String(state.vaultSearchText || "").trim().toLowerCase();
    if (!query) return result;
    return result.filter((artifact) => [
        artifact.displayName,
        artifact.originalFileName,
        artifact.sourceFileName,
        artifact.title,
        artifact.fileName,
        artifact.name,
        artifact.conversationId
    ].some((value) => String(value || "").toLowerCase().includes(query)));
}

function buildSummaryMetric(label, value, extraClass = "") {
    return `
        <div class="ev-summary-metric ${extraClass}">
            <span class="ev-summary-label">${escapeHtml(label)}</span>
            <span class="ev-summary-value">${escapeHtml(String(value))}</span>
        </div>
    `;
}

function formatArtifactTypeLabel(type) {
    const normalized = String(type || "").toLowerCase();
    if (normalized === "conversation" || normalized === "chat") return "CONV";
    return type;
}

function applyVaultSort(artifacts, sort = {}) {
    const key = sort.key || "date";
    const dir = sort.dir === "asc" ? 1 : -1;
    const arr = artifacts.slice();
    const str = (value) => String(value || "").toLowerCase();
    const read = (artifact, column) => {
        switch (column) {
            case "name": return str(artifact.displayName || artifact.title || artifact.name || artifact.conversationId || "");
            case "type": return str(artifact.type || (artifact.extension ? artifact.extension : "artifact"));
            case "source": return str(artifact.provider || artifact.source || artifact.sourceFileName || "");
            case "date": return getArtifactTime(artifact) || -Infinity;
            case "size": return typeof artifact.sizeBytes === "number" && artifact.sizeBytes != null ? artifact.sizeBytes : parseArtifactSize(artifact.size);
            case "class": return str(artifact.evidenceClass || "unclassified");
            case "status": return isArtifactLinked(artifact) ? "linked" : "unlinked";
            default: return 0;
        }
    };
    const numericColumn = key === "date" || key === "size";
    return arr.sort((left, right) => {
        const leftValue = read(left, key);
        const rightValue = read(right, key);
        if (numericColumn) {
            const lv = Number.isFinite(leftValue) ? leftValue : -Infinity;
            const rv = Number.isFinite(rightValue) ? rightValue : -Infinity;
            if (lv === -Infinity && rv !== -Infinity) return 1;
            if (rv === -Infinity && lv !== -Infinity) return -1;
            if (lv === rv) return 0;
            return (lv > rv ? 1 : -1) * dir;
        }
        const cmp = String(leftValue ?? "").localeCompare(String(rightValue ?? ""));
        return cmp * dir;
    });
}

function parseArtifactSize(text) {
    if (text == null || text === "") return -Infinity;
    const match = String(text).match(/([\d.]+)\s*(Bytes?|KB|MB|GB)/i);
    if (!match) return -Infinity;
    const units = { B: 1, KB: 1024, MB: 1024 ** 2, GB: 1024 ** 3 };
    return parseFloat(match[1]) * (units[match[2].toUpperCase()] || 1);
}

function buildChambersArtifactStream(artifacts = [], state = {}) {
    const selectedId = state.selectedVaultArtifactId;
    const evidenceSelection = state.evidenceSelection || new Set();
    if (!artifacts.length) {
        const isSearched = Boolean(state.vaultSearchText && state.vaultSearchText.trim());
        if (isSearched) {
            return `
                <div class="ev-empty" role="status">
                    <div class="ev-empty-icon"></div>
                    <div class="ev-empty-title">No search results</div>
                    <div class="ev-empty-desc">No artifacts match "${escapeHtml(state.vaultSearchText)}".</div>
                    <button class="ev-empty-action" data-evidence-class="all">Show all evidence</button>
                </div>
            `;
        }
        if (state.totalArtifactCount > 0) {
            return `
                <div class="ev-empty" role="status">
                    <div class="ev-empty-icon"></div>
                    <div class="ev-empty-title">No evidence in this view</div>
                    <div class="ev-empty-desc">The current source or class filter excludes the available artifacts.</div>
                    <button class="ev-empty-action" data-evidence-class="all">Show all evidence</button>
                </div>
            `;
        }
        return `
            <div class="ev-empty" role="status">
                <div class="ev-empty-icon"></div>
                <div class="ev-empty-title">No evidence yet</div>
                <div class="ev-empty-desc">Upload a source file to begin populating the evidence library.</div>
            </div>
        `;
    }

    const rows = artifacts.map((artifact, index) => {
        const vaultKey = artifact.vaultKey;
        const isSelected = evidenceSelection.has(vaultKey);
        const isPreviewed = vaultKey === selectedId;
        const type = artifact.type || "artifact";
        const title = artifact.displayName || artifact.title || artifact.name || artifact.conversationId || `Artifact #${index + 1}`;
        const provider = artifact.provider || artifact.source || artifact.sourceFileName || "";
        const time = artifact.timestamp || artifact.createdAt || artifact.created || "";
        const timeStr = time ? formatTimestamp(time) : "";
        const msgCount = typeof artifact.messageCount === "number" ? artifact.messageCount : (artifact.messages?.length || 0);
        const isLinked = isArtifactLinked(artifact);
        const isFile = type !== "conversation" && type !== "chat";
        const typeLabel = isFile && artifact.extension ? artifact.extension.toUpperCase() : formatArtifactTypeLabel(type);
        const sizeLabel = isFile && artifact.sizeBytes
            ? formatBytes(artifact.sizeBytes)
            : (!isFile && msgCount > 0 ? `${msgCount} msgs` : "");
        const evidenceClass = artifact.evidenceClass || "unclassified";
        const statusLabel = isLinked ? "Linked" : "Unlinked";

        return `
            <div class="ev-row${isSelected ? " ev-row--selected" : ""}${isPreviewed ? " ev-row--previewed" : ""}" data-vault-artifact-id="${escapeHtml(vaultKey)}">
                <div class="ev-row-name">
                    <span class="ev-row-icon">${isFile ? "&#128196;" : "&#128172;"}</span>
                    <span class="ev-row-title">${escapeHtml(title)}</span>
                </div>
                <div class="ev-row-type"><span class="ev-type-badge ev-type-badge--${escapeHtml(type)}${isFile && artifact.extension ? ` ${extToClass(artifact.extension)}` : ""}">${escapeHtml(typeLabel)}</span></div>
                <div class="ev-row-source">${provider ? escapeHtml(provider) : "—"}</div>
                <div class="ev-row-date">${timeStr || "—"}</div>
                <div class="ev-row-size">${sizeLabel ? escapeHtml(sizeLabel) : "—"}</div>
                <div class="ev-row-class"><span class="ev-ec-badge ev-ec-badge--${escapeHtml(evidenceClass)}">${escapeHtml(evidenceClass)}</span></div>
                <div class="ev-row-status"><span class="ev-status-dot ev-status-dot--${isLinked ? "linked" : "unlinked"}"></span>${statusLabel}</div>
            </div>
        `;
    }).join("");

    const sortState = state.vaultSort || { key: "date", dir: "desc" };
    const sortCols = [["name", "Name"], ["type", "Type"], ["source", "Source"], ["date", "Date"], ["size", "Size"], ["class", "Class"], ["status", "Status"]];
    const headerHtml = sortCols.map(([key, label]) => {
        const active = sortState.key === key;
        const dirIndicator = active ? (sortState.dir === "asc" ? "↑" : "↓") : "";
        return `<span class="ev-list-hd${active ? " ev-list-hd--active" : ""}" role="columnheader" tabindex="0" data-vault-sort="${key}" aria-sort="${active ? (sortState.dir === "asc" ? "ascending" : "descending") : "none"}" title="Sort by ${label}">${label}<span class="ev-sort-dir" aria-hidden="true">${dirIndicator}</span></span>`;
    }).join("");

    return `
        <div class="ev-list-header" role="rowgroup">
            <div class="ev-list-header-row" role="row">
                ${headerHtml}
            </div>
        </div>
        <div class="ev-list" data-vault-artifact-list role="list">${rows}</div>
    `;
}

function buildChambersPreview(state = {}, scanResults = []) {
    const artifacts = state.artifacts || [];
    const selectedId = state.selectedVaultArtifactId;
    const artifact = artifacts.find((item) => item.vaultKey === selectedId);
    if (!artifact) return buildChambersEmptyPreview();

    const type = artifact.type || "artifact";
    const title = artifact.displayName || artifact.title || artifact.name || artifact.conversationId || "Untitled";
    const provider = artifact.provider || artifact.source || artifact.sourceFileName || "";
    const originalFileName = artifact.originalFileName || artifact.sourceFileName || artifact.fileName || "";
    const time = artifact.timestamp || artifact.createdAt || artifact.created || "";
    const timeStr = time ? formatTimestamp(time) : "";
    const msgCount = typeof artifact.messageCount === "number" ? artifact.messageCount : (artifact.messages?.length || 0);
    const charCount = typeof artifact.charCount === "number" ? artifact.charCount : (artifact.characterCount || 0);
    const isLinked = isArtifactLinked(artifact);
    const resolved = resolveArtifactPreview(artifact, scanResults);
    const evidenceClass = artifact.evidenceClass || "unclassified";
    const isFile = type !== "conversation" && type !== "chat";
    const size = artifact.sizeBytes ? formatBytes(artifact.sizeBytes) : "";
    const ext = artifact.extension ? artifact.extension.toUpperCase() : "";
    const relatedItems = artifact.relatedFragments || artifact.resolvedFragments || artifact.relationships || [];
    const decisions = artifact.agentDecisions || artifact.decisions || [];

    const bodyHtml = resolved.content
        ? (resolved.content.includes("\n")
            ? `<div class="ev-preview-body-text">${escapeHtml(resolved.content)}</div>`
            : `<p>${escapeHtml(resolved.content)}</p>`)
        : `
            <div class="ev-preview-empty-inline">
                <div class="ev-preview-empty-title">No preview content</div>
                <div class="ev-preview-empty-desc">This record contains metadata only.</div>
            </div>
        `;

    const checksum = artifact.checksum || artifact.sha256 || artifact.contentHash || artifact.hash || "—";
    const extractionMethod = artifact.extractionMethod || artifact.extractor || artifact.parser || "—";
    const provenanceRows = [
        ["Source ID", artifact.sourceId || "—"],
        ["Original file", originalFileName || "—"],
        ["Checksum", checksum],
        ["Recorded", timeStr || "—"],
        ["Extraction", extractionMethod]
    ];

    return `
        <div class="ev-preview-header">
            <div class="ev-preview-title">${escapeHtml(title)}</div>
            ${provider ? `<div class="ev-preview-sub">${escapeHtml(provider)}</div>` : ""}
            <div class="ev-preview-meta">
                <span class="ev-preview-stat">${escapeHtml(formatArtifactTypeLabel(type))}</span>
                <span class="ev-ec-badge ev-ec-badge--${escapeHtml(evidenceClass)}">${escapeHtml(evidenceClass)}</span>
                ${timeStr ? `<span class="ev-preview-stat">${timeStr}</span>` : ""}
                ${isFile ? `<span class="ev-preview-stat">${escapeHtml(ext || artifact.mimeType || "FILE")}</span>${size ? `<span class="ev-preview-stat">${escapeHtml(size)}</span>` : ""}` : `<span class="ev-preview-stat">${msgCount} msgs</span><span class="ev-preview-stat">${charCount} chars</span>`}
                <span class="ev-preview-stat">${isLinked ? "Linked" : "Unlinked"}</span>
            </div>
        </div>
        <div class="ev-preview-body">${bodyHtml}</div>
        <section class="ev-preview-section">
            <div class="ev-preview-section-label">Provenance</div>
            <div class="ev-provenance-grid">
                ${provenanceRows.map(([key, value]) => `<div class="ev-provenance-key">${escapeHtml(key)}</div><div class="ev-provenance-value ev-preview-mono">${escapeHtml(String(value))}</div>`).join("")}
            </div>
        </section>
        <section class="ev-preview-section">
            <div class="ev-preview-section-label">Relationships</div>
            <div class="ev-relationship-list">
                ${relatedItems.length
                    ? relatedItems.slice(0, 6).map((item) => `<div class="ev-relationship-item">${escapeHtml(describeRelatedItem(item))}</div>`).join("")
                    : `<div class="ev-relationship-item">No relationships recorded for this artifact.</div>`}
            </div>
        </section>
        <section class="ev-preview-section">
            <div class="ev-preview-section-label">Agent decisions</div>
            <div class="ev-decision-list">
                ${decisions.length
                    ? decisions.slice(0, 5).map((decision) => `<div class="ev-decision-item">${escapeHtml(describeDecision(decision))}</div>`).join("")
                    : `<div class="ev-decision-item">No agent decision is attached to this artifact.</div>`}
            </div>
        </section>
        <div class="ev-preview-actions">
            <button class="ev-action-btn" data-chambers-action="inspect">Inspect</button>
            <button class="ev-action-btn" data-chambers-action="export">Export</button>
        </div>
    `;
}

function resolveArtifactPreview(artifact, scanResults = []) {
    if (artifact.preview) return { kind: "preview", content: artifact.preview };
    if (artifact.extractedContent) return { kind: "extracted", content: String(artifact.extractedContent).slice(0, 6000) };

    if (artifact.sourceId && scanResults.length) {
        for (const snapshot of scanResults) {
            const data = typeof snapshot.data === "function" ? snapshot.data() : snapshot;
            if (data.sourceId === artifact.sourceId && data.extractedContent) {
                const sections = data.extractedContent.split(/\n---\n\n/);
                const index = artifact.conversationIndex;
                if (typeof index === "number" && index >= 0 && index < sections.length) {
                    return { kind: "extracted", content: sections[index].trim() };
                }
                return { kind: "extracted", content: data.extractedContent.slice(0, 6000) };
            }
        }
    }

    if (artifact.summary) return { kind: "summary", content: artifact.summary };
    return { kind: "empty", content: "" };
}

function buildChambersEmptyPreview() {
    return `
        <div class="ev-preview-empty">
            <div class="ev-preview-empty-icon"></div>
            <div class="ev-preview-empty-title">No selection</div>
            <div class="ev-preview-empty-desc">Select an artifact to examine its contents, provenance, and relationships.</div>
        </div>
    `;
}

function isArtifactLinked(artifact) {
    return artifact.linked === true ||
        (Array.isArray(artifact.resolvedFragments) && artifact.resolvedFragments.length > 0) ||
        (Array.isArray(artifact.relationships) && artifact.relationships.length > 0) ||
        Boolean(artifact.relationType);
}

function describeRelatedItem(item) {
    if (item == null) return "Related record";
    if (typeof item === "string") return item;
    return item.title || item.name || item.label || item.id || JSON.stringify(item);
}

function describeDecision(decision) {
    if (decision == null) return "Decision recorded";
    if (typeof decision === "string") return decision;
    return decision.summary || decision.decision || decision.action || decision.title || decision.label || decision.id || JSON.stringify(decision);
}

function getArtifactTime(artifact) {
    const raw = artifact.timestamp || artifact.createdAt || artifact.created || artifact.updatedAt;
    try {
        const value = raw?.toDate ? raw.toDate().getTime() : Date.parse(raw);
        return Number.isFinite(value) ? value : 0;
    } catch {
        return 0;
    }
}

function formatArtifactDateRange(artifacts) {
    const times = artifacts.map(getArtifactTime).filter((value) => value > 0).sort((a, b) => a - b);
    if (!times.length) return "No dated evidence";
    const start = new Date(times[0]);
    const end = new Date(times[times.length - 1]);
    const options = { month: "short", day: "numeric", year: "numeric" };
    const startLabel = start.toLocaleDateString("en-US", options);
    const endLabel = end.toLocaleDateString("en-US", options);
    return startLabel === endLabel ? startLabel : `${startLabel} — ${endLabel}`;
}

function formatTimestamp(timestamp) {
    if (!timestamp) return "";
    try {
        const date = timestamp.toDate ? timestamp.toDate() : new Date(timestamp);
        if (Number.isNaN(date.getTime())) return String(timestamp).slice(0, 10);
        return date.toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric", hour: "2-digit", minute: "2-digit" });
    } catch {
        return String(timestamp).slice(0, 10);
    }
}
