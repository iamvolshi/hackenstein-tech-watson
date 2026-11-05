import { appConfig } from "../config.js";
import { escapeHtml, formatTime, shortId } from "./shared.js";

export function buildSummaryCard({ kicker, title, copy, pillText, metrics }) {
    return `
        <section class="timeline-summary-card">
            <div class="timeline-summary-head">
                <div>
                    <p class="timeline-kicker">${escapeHtml(kicker)}</p>
                    <h4>${escapeHtml(title)}</h4>
                    <p class="timeline-summary-copy">${escapeHtml(copy)}</p>
                </div>
                <div class="timeline-summary-pill">
                    <i class="fa-solid fa-bolt"></i>
                    <span>${escapeHtml(pillText)}</span>
                </div>
            </div>
            <div class="timeline-summary-grid">
                ${metrics.map((metric) => `
                    <div class="timeline-stat">
                        <span>${escapeHtml(metric.label)}</span>
                        <strong>${escapeHtml(metric.value)}</strong>
                    </div>
                `).join("")}
            </div>
        </section>
    `;
}

export function buildCard({ timeLabel, title, detail, kindLabel, label, tone, status, icon, meta, progressPercentage, actionArtifactId, actionLabel }) {
    const metaItems = Array.isArray(meta) ? meta : [];
    const progressValue = Number(progressPercentage);
    const progress = Number.isFinite(progressValue) ? Math.max(0, Math.min(100, progressValue)) : null;

    return `
        <article class="timeline-card">
            <div class="timeline-card-top">
                <div class="timeline-card-time">${escapeHtml(timeLabel || "Live")}</div>
                <div class="timeline-card-badges">
                    <span class="status-badge status-${escapeHtml(tone || "cyan")}">${escapeHtml(label || kindLabel || "LIVE")}</span>
                    <span class="timeline-status timeline-status-${escapeHtml(status || "logged")}">${escapeHtml(String(status || "logged").toUpperCase())}</span>
                </div>
            </div>
            <div class="timeline-card-body">
                <div class="timeline-card-icon timeline-card-icon-${escapeHtml(tone || "cyan")}">
                    <i class="fa-solid ${escapeHtml(icon || "fa-folder-open")}"></i>
                </div>
                <div class="timeline-card-content">
                    <div class="timeline-card-title-row">
                        <h4>${escapeHtml(title)}</h4>
                        <span class="timeline-card-kind">${escapeHtml(kindLabel || "LIVE")}</span>
                    </div>
                    <p class="timeline-card-detail">${escapeHtml(detail)}</p>
                    ${progress === null ? "" : `
                        <div class="mt-3">
                            <div class="h-2 rounded-full bg-slate-900 border border-slate-800 overflow-hidden">
                                <div class="h-full rounded-full bg-cyan-500 transition-all" style="width: ${progress}%;"></div>
                            </div>
                            <div class="mt-1 text-[10px] font-mono text-slate-500">${Math.round(progress)}% complete</div>
                        </div>
                    `}
                    <div class="timeline-card-meta">
                        ${metaItems.map((item) => `<span>${escapeHtml(item)}</span>`).join("")}
                    </div>
                    ${actionArtifactId ? `<button type="button" class="timeline-evidence-action" data-open-evidence-id="${escapeHtml(actionArtifactId)}">${escapeHtml(actionLabel || "Open supporting evidence")}</button>` : ""}
                </div>
            </div>
        </article>
    `;
}
