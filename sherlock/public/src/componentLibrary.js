/* ============================================
   SHERLOCK — Unified Component Library
   OCME Modernization — July 2026
   ============================================ */

function el(tag, className, content) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (content !== undefined && content !== null) {
    if (typeof content === "string" || typeof content === "number") {
      node.textContent = content;
    } else if (content instanceof Node) {
      node.append(content);
    }
  }
  return node;
}

function els(tag, className, children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (children) {
    for (const child of children) {
      if (typeof child === "string") node.append(document.createTextNode(child));
      else if (child) node.append(child);
    }
  }
  return node;
}

/* ─── Status Badge ─── */
export function StatusBadge(label, variant = "info") {
  const colors = {
    info: "badge-info", verified: "badge-verified", investigating: "badge-investigating",
    warning: "badge-warning", contradiction: "badge-contradiction", reasoning: "badge-reasoning",
    historical: "badge-historical", idle: "badge-idle", active: "badge-active"
  };
  return el("span", `status-badge ${colors[variant] || colors.info}`, label);
}

/* ─── Card ─── */
export function Card({ variant, header, children, actions, onClick, compact } = {}) {
  const classes = ["sherlock-card", variant ? `sherlock-card--${variant}` : "", compact ? "sherlock-card--compact" : ""].filter(Boolean).join(" ");
  const card = el("article", classes);
  if (onClick) { card.style.cursor = "pointer"; card.addEventListener("click", onClick); }
  if (header) {
    const h = el("div", "card-header");
    if (typeof header === "string") h.append(el("h3", "card-title", header));
    else h.append(header);
    card.append(h);
  }
  if (children) {
    const body = el("div", "card-body");
    if (Array.isArray(children)) children.forEach((c) => { if (c) body.append(c); });
    else body.append(children);
    card.append(body);
  }
  if (actions) {
    const a = el("div", "card-actions");
    if (Array.isArray(actions)) actions.forEach((act) => { if (act) a.append(act); });
    else a.append(actions);
    card.append(a);
  }
  return card;
}

/* ─── Status Card ─── */
export function StatusCard({ title, status, phase, specialist, detail, variant }) {
  return Card({
    variant,
    header: els("div", "flex items-center justify-between", [
      el("span", "card-title-text", title),
      StatusBadge(status, variant)
    ]),
    children: [
      phase ? el("p", "text-sm text-muted", phase) : null,
      specialist ? el("p", "text-sm text-faint", specialist) : null,
      detail ? el("p", "text-sm text-faint mt-1", detail) : null
    ].filter(Boolean)
  });
}

/* ─── Evidence Card ─── */
export function EvidenceCard({ title, source, date, type, excerpt, confidence, onClick }) {
  return Card({
    variant: confidence >= 0.8 ? "verified" : confidence <= 0.3 ? "warning" : "info",
    header: els("div", "flex items-center justify-between", [
      el("span", "card-title-text", title || "Untitled evidence"),
      el("span", "text-xs text-faint", type || "unknown")
    ]),
    children: [
      source ? el("p", "text-sm text-faint", `Source: ${source}`) : null,
      date ? el("p", "text-sm text-faint", `Date: ${date}`) : null,
      excerpt ? el("p", "text-sm text-muted mt-1", excerpt) : null,
      confidence != null ? el("p", "text-xs text-faint mt-1", `Confidence: ${(confidence * 100).toFixed(0)}%`) : null
    ].filter(Boolean),
    onClick
  });
}

/* ─── Finding Card ─── */
export function FindingCard({ statement, agent, phase, impact, confidence, onClick }) {
  return Card({
    header: els("div", "flex items-center justify-between", [
      el("span", "card-title-text", "Finding"),
      el("span", "text-xs text-faint", agent || "unknown")
    ]),
    children: [
      el("p", "text-sm", statement || "No statement"),
      phase ? el("p", "text-xs text-faint mt-1", `Phase: ${phase}`) : null,
      impact != null ? el("p", "text-xs text-faint", `Impact: ${impact}`) : null,
      confidence != null ? el("div", "mt-1", ConfidenceBar(confidence)) : null
    ].filter(Boolean),
    onClick
  });
}

/* ─── Claim Card ─── */
export function ClaimCard({ statement, status, confidence, domain, priority, onChallenge }) {
  const variant = status === "confirmed" ? "verified" : status === "contradicted" ? "contradiction" : status === "investigating" ? "investigating" : "info";
  return Card({
    variant,
    header: els("div", "flex items-center justify-between", [
      el("span", "card-title-text", (statement || "").slice(0, 80)),
      StatusBadge(status, variant)
    ]),
    children: [
      el("div", "flex flex-wrap gap-2 mt-1", [
        domain ? el("span", "text-xs text-faint", domain) : null,
        priority != null ? el("span", "text-xs text-faint", `Priority: ${priority}`) : null,
        confidence != null ? el("span", "text-xs text-faint", `Confidence: ${(confidence * 100).toFixed(0)}%`) : null
      ].filter(Boolean)),
      onChallenge ? el("button", "empty-state-action mt-2", "Challenge claim") : null
    ].filter(Boolean),
    onClick: onChallenge
  });
}

/* ─── Recommendation Card ─── */
export function RecommendationCard({ type, description, rationale, impact, onAccept, onReject }) {
  return Card({
    variant: type === "accept" ? "verified" : type === "reject" ? "contradiction" : "reasoning",
    header: els("div", "flex items-center justify-between", [
      el("span", "card-title-text", type || "Recommendation"),
      impact ? el("span", "text-xs text-faint", `Impact: ${impact}`) : null
    ]),
    children: [
      description ? el("p", "text-sm", description) : null,
      rationale ? el("p", "text-xs text-muted mt-1", rationale) : null
    ].filter(Boolean),
    actions: [onAccept, onReject].filter(Boolean).length ? els("div", "flex gap-2 mt-2", [
      onAccept ? el("button", "text-sm px-3 py-1 border border-verified text-verified hover-bg-verified-dim", "Accept") : null,
      onReject ? el("button", "text-sm px-3 py-1 border border-contradiction text-contradiction hover-bg-contradiction-dim", "Reject") : null
    ].filter(Boolean)) : null
  });
}

/* ─── Timeline Card ─── */
export function TimelineCard({ time, title, specialist, message, status, variant }) {
  return els("article", `timeline-entry timeline-${variant || "info"} animate-slide-up`, [
    els("div", "timeline-marker", [
      el("span", "timeline-dot"),
      time ? el("time", "timeline-time text-xs text-faint", time) : null
    ]),
    els("div", "timeline-content", [
      els("div", "flex items-center gap-2", [
        el("span", "timeline-title text-sm font-semibold", title || "Event"),
        status ? StatusBadge(status, variant) : null
      ]),
      specialist ? el("p", "text-xs text-faint", specialist) : null,
      message ? el("p", "text-sm text-muted mt-1", message) : null
    ])
  ]);
}

/* ─── Specialist Card ─── */
export function SpecialistCard({ name, role, status, findings, confidence, avatar }) {
  return Card({
    variant: status === "active" ? "info" : "historical",
    header: els("div", "flex items-center gap-3", [
      avatar || el("div", "specialist-avatar", (name || "?")[0]),
      els("div", "", [
        el("span", "card-title-text", name || "Unknown"),
        el("p", "text-xs text-faint", role || "")
      ])
    ]),
    children: [
      els("div", "flex flex-wrap gap-3 mt-2", [
        findings != null ? el("span", "text-xs text-faint", `Findings: ${findings}`) : null,
        confidence != null ? el("span", "text-xs text-faint", `Confidence: ${(confidence * 100).toFixed(0)}%`) : null,
        status ? StatusBadge(status, status === "active" ? "active" : "historical") : null
      ].filter(Boolean))
    ]
  });
}

/* ─── Metric Card ─── */
export function MetricCard({ label, value, trend, variant }) {
  return Card({
    variant,
    compact: true,
    children: [
      el("p", "text-xs text-faint uppercase tracking-wide", label || ""),
      el("p", "text-xl font-bold mt-1", value != null ? String(value) : "-"),
      trend ? el("p", `text-xs mt-1 ${trend > 0 ? "text-verified" : "text-contradiction"}`, `${trend > 0 ? "+" : ""}${trend}%`) : null
    ]
  });
}

/* ─── Trust Card ─── */
export function TrustCard({ score, label, components }) {
  const variant = score >= 0.7 ? "verified" : score >= 0.4 ? "warning" : "contradiction";
  return Card({
    variant,
    header: els("div", "flex items-center justify-between", [
      el("span", "card-title-text", "Trust score"),
      el("span", `text-lg font-bold ${score >= 0.7 ? "text-verified" : score >= 0.4 ? "text-warning" : "text-contradiction"}`, `${(score * 100).toFixed(0)}%`)
    ]),
    children: [
      label ? el("p", "text-sm text-muted", label) : null,
      components ? els("div", "flex flex-col gap-1 mt-2", Object.entries(components).map(([key, val]) => {
        if (val == null) return null;
        return els("div", "flex items-center justify-between text-xs", [
          el("span", "text-faint", key.replace(/([a-z])([A-Z])/g, "$1 $2")),
          el("span", "", `${(val * 100).toFixed(0)}%`)
        ]);
      }).filter(Boolean)) : null
    ]
  });
}

/* ─── Confidence Bar ─── */
export function ConfidenceBar(value) {
  const pct = Math.max(0, Math.min(100, (value || 0) * 100));
  const color = pct >= 70 ? "var(--color-verified)" : pct >= 40 ? "var(--color-warning)" : "var(--color-contradiction)";
  const bar = el("div", "confidence-bar");
  bar.style.cssText = `height:4px;background:var(--sherlock-border);border-radius:2px;overflow:hidden;`;
  const fill = el("div", "");
  fill.style.cssText = `height:100%;width:${pct}%;background:${color};border-radius:2px;transition:width var(--duration-slower) var(--ease-out);`;
  bar.append(fill);
  return bar;
}

/* ─── Empty State ─── */
export function EmptyState({ title, description, icon, action }) {
  const state = el("div", "empty-state");
  if (icon) { const wrap = el("div", "empty-state-icon"); if (icon.startsWith("fa-")) { const i = document.createElement("i"); i.className = icon; wrap.append(i); } else { wrap.textContent = icon; } state.append(wrap); }
  if (title) state.append(el("h3", "empty-state-title", title));
  if (description) state.append(el("p", "empty-state-desc", description));
  if (action) state.append(action);
  return state;
}

/* ─── Loading State ─── */
export function LoadingState({ text } = {}) {
  const state = el("div", "loading-state");
  state.append(el("div", "loading-spinner"));
  state.append(el("p", "loading-text", text || "Loading…"));
  return state;
}

/* ─── Error State ─── */
export function ErrorState({ title, description, recovery } = {}) {
  const state = el("div", "error-state");
  state.append(el("div", "error-state-icon", "!"));
  state.append(el("h3", "error-state-title", title || "Something went wrong"));
  state.append(el("p", "error-state-desc", description || "An unexpected error occurred. Please try again."));
  if (recovery) state.append(recovery);
  return state;
}

/* ─── Skeleton Card ─── */
export function SkeletonCard(count = 1) {
  const frag = document.createDocumentFragment();
  for (let i = 0; i < count; i++) {
    const card = el("div", "sherlock-card");
    card.append(el("div", "skeleton skeleton-title"));
    card.append(el("div", "skeleton skeleton-text"));
    card.append(el("div", "skeleton skeleton-text", "", { style: "width:60%" }));
    frag.append(card);
  }
  return frag;
}

/* ─── Section ─── */
export function Section({ title, subtitle, children, variant, actions }) {
  const section = el("section", `obs-panel ${variant ? `obs-panel--${variant}` : ""}`);
  const header = el("div", "obs-panel-header");
  header.append(el("h2", "obs-panel-title", title));
  if (subtitle) header.append(el("p", "obs-panel-subtitle", subtitle));
  if (actions) {
    const actEl = el("div", "obs-panel-actions");
    if (Array.isArray(actions)) actions.forEach((a) => { if (a) actEl.append(a); });
    else actEl.append(actions);
    header.append(actEl);
  }
  section.append(header);
  const body = el("div", "obs-panel-body");
  if (Array.isArray(children)) children.forEach((c) => { if (c) body.append(c); });
  else if (children) body.append(children);
  section.append(body);
  return section;
}

/* ─── Metric Grid ─── */
export function MetricGrid(metrics) {
  const grid = el("div", "metric-grid");
  for (const m of metrics) {
    grid.append(MetricCard(m));
  }
  return grid;
}

/* ─── Phase Timeline (for Case view) ─── */
export function PhaseTimeline({ phases, currentPhase }) {
  const container = el("div", "phase-timeline");
  for (const phase of phases) {
    const isActive = phase.id === currentPhase;
    const isComplete = phase.completed;
    const dot = el("div", `phase-dot${isActive ? " active" : ""}${isComplete ? " complete" : ""}`);
    const label = el("span", `phase-label${isActive ? " active" : ""}`, phase.label);
    const step = el("div", "phase-step");
    step.append(dot, label);
    container.append(step);
  }
  return container;
}

/* ─── Investigation Banner ─── */
export function InvestigationBanner({ phase, specialist, activity, confidence, remaining, estimatedCompletion }) {
  const banner = el("div", "investigation-banner");
  banner.innerHTML = `
    <div class="banner-phase">
      <span class="banner-label">Phase</span>
      <span class="banner-value">${phase || "Idle"}</span>
    </div>
    <div class="banner-specialist">
      <span class="banner-label">Specialist</span>
      <span class="banner-value">${specialist || "—"}</span>
    </div>
    <div class="banner-activity">
      <span class="banner-label">Activity</span>
      <span class="banner-value">${activity || "Waiting"}</span>
    </div>
    <div class="banner-confidence">
      <span class="banner-label">Confidence</span>
      <span class="banner-value">${confidence != null ? `${(confidence * 100).toFixed(0)}%` : "—"}</span>
    </div>
    <div class="banner-remaining">
      <span class="banner-label">Remaining</span>
      <span class="banner-value">${remaining || "—"}</span>
    </div>
    <div class="banner-estimate">
      <span class="banner-label">Est. completion</span>
      <span class="banner-value">${estimatedCompletion || "—"}</span>
    </div>
  `;
  return banner;
}

/* ─── Replay Controls ─── */
export function ReplayControls({ onPlay, onPause, onScrub, onJumpTo, isPlaying, progress, currentIndex, totalEvents }) {
  const container = el("div", "replay-controls");
  const playBtn = el("button", "replay-btn", isPlaying ? "❚❚" : "▶");
  playBtn.addEventListener("click", () => isPlaying ? onPause?.() : onPlay?.());
  const scrub = el("input", "replay-scrub");
  scrub.type = "range";
  scrub.min = "0";
  scrub.max = String(totalEvents - 1 || 0);
  scrub.value = String(currentIndex || 0);
  scrub.addEventListener("input", () => onScrub?.(parseInt(scrub.value)));
  const info = el("span", "replay-info text-xs text-faint", `${currentIndex ?? 0} / ${totalEvents ?? 0}`);
  container.append(playBtn, scrub, info);
  return container;
}
