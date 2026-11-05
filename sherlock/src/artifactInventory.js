import { doc, onSnapshot } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { getFunctions, httpsCallable } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-functions.js";
import { db } from "./firebaseClient.js";
import { trackExportJob, trackRecoveryJob } from "./workflowNotifications.js";
import {
  CHECKOUT_RETURN_KEY,
  recoveryCheckoutLedgerState,
  recoveryCheckoutReturnIntent
} from "./checkoutReturnModel.js";
import {
  INVENTORY_TERMINAL_STATUSES,
  canonicalInventoryMetrics,
  buildInventoryCopy,
  exportJobPresentation,
  recoveryTicketActions,
  normalizeInventoryPresentationState,
  recoveryJobPresentation
} from "./artifactInventoryModel.js";

const CATEGORIES = ["", "document", "handoff", "architecture_note", "milestone_report", "plan", "application", "prompt", "decision", "code_or_configuration", "unclassified"];
const ORIGINS = ["", "user_created", "assistant_generated", "copied_source", "mixed", "unknown"];
const TERMINAL = INVENTORY_TERMINAL_STATUSES;
const categoryLabel = (value) => String(value || "unclassified").replaceAll("_", " ");
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
const formatDate = (value) => {
  if (!value) return "Date unknown";
  const seconds = value?._seconds ?? value?.seconds;
  const date = value?.toDate?.() || new Date(Number.isFinite(seconds) ? seconds * 1000 : value);
  return Number.isFinite(date.getTime()) ? date.toLocaleDateString() : "Date unknown";
};

export function createArtifactInventory({ root, getCaseId, getProjectId }) {
  let user = null;
  let jobUnsubscribe = null;
  let exportUnsubscribe = null;
  let entitlementUnsubscribe = null;
  let job = null;
  let exportJob = null;
  let result = null;
  let loading = false;
  let loadSequence = 0;
  let error = "";
  let cursors = [null];
  let pageIndex = 0;
  let selected = null;
  let sourceLoaded = false;
  let searchTimer = null;
  let lastFocus = null;
  let restoredKey = null;
  let exportBusy = false;
  let purchaseBusy = false;
  let purchasePanel = false;
  let entitlement = null;
  let checkoutMessage = "";
  let checkoutConfirming = new URLSearchParams(window.location.search).get("checkout") === "success";
  let checkoutReturnPromise = null;
  const filters = { category: "", projectLabel: "", origin: "", duplicate: "all", revision: "all", confidence: "all", unclassified: false, search: "", sort: "newest" };
  const functions = getFunctions();
  const queryCallable = httpsCallable(functions, "queryRecoveryInventory");
  const previewCallable = httpsCallable(functions, "getRecoveryArtifact");
  const backfillCallable = httpsCallable(functions, "runRecoveryBackfill");
  const exportCallable = httpsCallable(functions, "runArtifactArchiveExport");
  const downloadCallable = httpsCallable(functions, "getArtifactArchiveDownload");
  const entitlementCallable = httpsCallable(functions, "getRecoveryExportEntitlementStatus");
  const checkoutCallable = httpsCallable(functions, "createRecoveryExportCheckout");

  function storageKey() {
    return user && getProjectId() ? `sherlock.inventory:${user.uid}:${getProjectId()}` : null;
  }

  function persist() {
    const key = storageKey();
    if (!key) return;
    localStorage.setItem(key, JSON.stringify({ filters, pageIndex, selectedId: selected?.recoveryId || null, previewOpen: Boolean(selected) }));
  }

  function restore() {
    const key = storageKey();
    if (!key || key === restoredKey) return;
    restoredKey = key;
    try {
      const saved = normalizeInventoryPresentationState(JSON.parse(localStorage.getItem(key) || "{}"));
      Object.assign(filters, saved.filters);
      pageIndex = saved.pageIndex;
      cursors = [null];
      if (saved.selectedId) selected = { recoveryId: saved.selectedId, restoring: true };
    } catch { /* presentation state is optional */ }
  }

  async function waitForScope() {
    for (let attempt = 0; attempt < 100; attempt++) {
      if (getCaseId() && getProjectId()) return true;
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
    return false;
  }

  async function refresh({ reset = false } = {}) {
    await waitForScope();
    restore();
    watchJob();
    await refreshEntitlement();
    void handleCheckoutReturn();
    return load({ reset });
  }

  function summaryHtml(summary) {
    if (!summary) return "";
    const canonical = canonicalInventoryMetrics(summary);
    const copy = buildInventoryCopy(canonical, true);
    const labels = {
      document: "Documents", handoff: "Handoffs", architecture_note: "Architecture",
      milestone_report: "Milestones", plan: "Plans", application: "Applications",
      prompt: "Prompts", decision: "Decisions",
      code_or_configuration: "Code / config", unclassified: "Unclassified"
    };
    const categories = Object.entries(labels).map(([type, label]) => [label, canonical.byType[type] || 0]);
    const truncatedWarning = copy.warning
      ? `<div class="inventory-warning" role="alert">${esc(copy.warning)}</div>`
      : "";
    return `<div class="inventory-stat inventory-stat--total"><strong>${canonical.total.toLocaleString()}</strong><span>Recovered</span></div>
      ${categories.map(([label, count]) => `<div class="inventory-stat"><strong>${Number(count).toLocaleString()}</strong><span>${esc(label)}</span></div>`).join("")}
      <div class="inventory-stat inventory-stat--relationship"><strong>${Number(summary.exactDuplicates || 0).toLocaleString()}</strong><span>Exact duplicate relationships</span></div>
      <div class="inventory-stat inventory-stat--relationship"><strong>${Number(summary.revisionGroups || 0).toLocaleString()}</strong><span>Revision groups</span></div>
      ${truncatedWarning}
      ${canonical.consistent ? "" : `<div class="inventory-error" role="alert">Canonical inventory summary is inconsistent: ${canonical.total} total versus ${canonical.categoryTotal} categorized. Refresh or rerun recovery before export.</div>`}`;
  }

  function progressHtml() {
    if (!job) return "";
    const view = recoveryJobPresentation(job);
    return `<section class="inventory-progress" aria-label="Recovery progress">
      <div class="inventory-progress-top"><strong>${esc(view.label)}</strong><span>${esc(view.status)}</span></div>
      <div class="inventory-progress-counts"><span>${view.recordsExamined.toLocaleString()}${view.totalRecords ? ` of ${view.totalRecords.toLocaleString()}` : ""} raw records examined</span>${view.currentBatch ? `<span>Batch ${view.currentBatch}${view.totalBatches ? ` of ${view.totalBatches}` : ""}</span>` : ""}<span>${view.skippedRecords.toLocaleString()} records without recoverable work</span><span>${view.warnings.toLocaleString()} processing warnings</span><span>Last update ${Math.max(0, Math.floor(view.ageMs / 1000))} seconds ago</span>${view.continuation ? `<span>${esc(view.continuation.replaceAll("_", " "))}</span>` : ""}</div>
      <p class="inventory-scope">Operational telemetry only. Recovered, category, duplicate, and revision totals come exclusively from the published canonical inventory below.</p>
    </section>`;
  }

  function exportHtml() {
    const exportView = exportJobPresentation(exportJob);
    const ticketActions = recoveryTicketActions(entitlement, exportView);
    const ticketMetrics = checkoutConfirming
      ? `<div class="inventory-checkout-message" role="status" aria-live="polite">Confirming purchase with the Recovery Ticket ledger…</div>`
      : entitlement ? `<div class="inventory-summary" aria-label="Recovery Ticket status">
      <div class="inventory-stat"><strong>${ticketActions.availableTickets.toLocaleString()}</strong><span>Tickets available</span></div>
      <div class="inventory-stat"><strong>${Number(entitlement.canonicalTotal || 0).toLocaleString()}</strong><span>Canonical artifacts</span></div>
      <div class="inventory-stat"><strong>${Number(entitlement.deliveredCount || 0).toLocaleString()}</strong><span>Previously exported</span></div>
      <div class="inventory-stat"><strong>${Number(entitlement.remainingArtifacts || 0).toLocaleString()}</strong><span>Remaining</span></div>
      <div class="inventory-stat"><strong>${Number(entitlement.availableCapacity || 0).toLocaleString()}</strong><span>Available ticket capacity</span></div>
      <div class="inventory-stat"><strong>${Number(entitlement.additionalTicketsRequired || 0).toLocaleString()}</strong><span>Additional tickets needed</span></div>
    </div>` : "";
    return `<section class="inventory-export" aria-label="Archive export">
      <div><div class="inventory-kicker">Give me my work back</div><h3>SHERLOCK Recovery Tickets</h3><p>Each $5 ticket reconstructs and exports up to 500 previously undelivered artifacts.</p></div>${ticketMetrics}
      <div class="inventory-export-actions">
        ${ticketActions.showBuy ? '<button class="inventory-primary" data-inventory-action="buy-tickets">Buy Recovery Tickets</button>' : ""}
        ${ticketActions.showStart ? `<button class="inventory-primary" data-inventory-action="export-all" ${exportBusy || purchaseBusy || !result?.totalEstimateOrSummary?.total ? "disabled" : ""}>Create My Recovery Export</button>` : ""}
        ${ticketActions.showDownload ? '<button class="inventory-secondary" data-inventory-action="download-export">Download Latest Export</button>' : ""}
      </div>
      ${checkoutMessage ? `<div class="inventory-checkout-message" role="status" aria-live="polite">${esc(checkoutMessage)}</div>` : ""}
      ${purchasePanel ? `<div class="inventory-purchase" role="dialog" aria-modal="false" aria-labelledby="recovery-export-purchase-title">
        <div><h4 id="recovery-export-purchase-title">SHERLOCK Recovery Tickets — $5 each</h4><p>Each ticket adds 500 deliveries. Tickets accumulate and future exports skip previously delivered artifacts.</p></div>
        <div class="inventory-export-actions"><button class="inventory-primary" data-inventory-action="purchase-export" data-ticket-count="1" ${purchaseBusy ? "disabled" : ""}>Buy 1 Ticket</button><button class="inventory-primary" data-inventory-action="purchase-export" data-ticket-count="2" ${purchaseBusy ? "disabled" : ""}>Buy 2 Tickets</button><button class="inventory-primary" data-inventory-action="purchase-export" data-ticket-count="5" ${purchaseBusy ? "disabled" : ""}>Buy 5 Tickets</button><button class="inventory-secondary" data-inventory-action="close-purchase">Not now</button></div>
      </div>` : ""}
      ${exportProgressHtml(checkoutMessage ? null : exportView)}
      ${exportView?.integrityConflicts.length ? `<div class="inventory-error" role="alert">${exportView.integrityConflicts.map(esc).join(" ")}</div>` : ""}
    </section>`;
  }

  function exportProgressHtml(view) {
    if (!view) return "";
    if (view.lifecycle === "ready") {
      return `<div class="inventory-export-progress inventory-export-progress--ready" role="status" aria-live="polite"><strong>${esc(view.headline)}</strong><span>${view.packagedDocuments.toLocaleString()} documents packaged</span>${view.archiveBytes ? `<span>${view.archiveBytes.toLocaleString()} archive bytes</span>` : ""}</div>`;
    }
    if (view.lifecycle === "packaging") {
      return `<div class="inventory-export-progress" role="status" aria-live="polite"><strong>${esc(view.headline)}</strong><span>${view.packagedDocuments.toLocaleString()} documents packaged</span></div>`;
    }
    if (view.lifecycle === "reconstructing") {
      return `<div class="inventory-export-progress" role="status" aria-live="polite"><strong>${esc(view.headline)}</strong><span>${view.processedArtifacts.toLocaleString()} / ${view.totalArtifacts.toLocaleString()} artifacts processed</span><span>Batch ${view.currentBatch.toLocaleString()} / ${view.totalBatches.toLocaleString()}</span><span>${view.warnings.toLocaleString()} reconstruction warnings</span><span>${view.duplicateCount.toLocaleString()} possible duplicate${view.duplicateCount === 1 ? "" : "s"}</span><span>${view.fragmentCount.toLocaleString()} fragments reconstructed</span><span>${view.lowConfidenceCount.toLocaleString()} low-confidence items</span></div>`;
    }
    return `<div class="inventory-export-progress" role="status" aria-live="polite"><strong>${esc(view.headline)}</strong></div>`;
  }

  function listHtml() {
    if (loading) return `<div class="inventory-empty" role="status">Loading recovered artifacts…</div>`;
    if (error) return `<div class="inventory-error" role="alert">${esc(error)} <button class="inventory-secondary" data-inventory-action="refresh">Retry</button></div>`;
    if (!result?.items?.length) {
      const message = job?.status === "running" || job?.status === "queued" ? "Recovery is currently processing." :
        filters.unclassified ? "No unclassified artifacts remain." :
          Object.values(filters).some((value) => value && value !== "all" && value !== "newest") ? "No artifacts matched these filters." :
            "Recovery has not found document-like artifacts for this case.";
      return `<div class="inventory-empty">${esc(message)}</div>`;
    }
    return result.items.map((item) => `<article class="inventory-card-wrap">
      <button class="inventory-card" data-recovery-id="${esc(item.recoveryId)}" aria-label="Open ${esc(item.title)}, ${esc(categoryLabel(item.artifactType))}">
        <div><h3>${esc(item.title)}</h3><div class="inventory-card-meta"><span>${esc(categoryLabel(item.artifactType))}</span><span>${esc(item.projectLabel || item.projectId || "Current case")}</span><span>${esc(formatDate(item.estimatedCreatedAt))}</span><span>${esc(categoryLabel(item.origin))}</span><span>${esc(item.confidenceLabel)} confidence</span></div></div>
        <div class="inventory-card-flags">${item.exactDuplicateOf ? '<span class="inventory-badge warning">Exact duplicate</span>' : ""}${item.revisionGroupId ? `<span class="inventory-badge">Revision ${Number(item.revisionIndex || 1)}</span>` : ""}${item.warningCount ? `<span class="inventory-badge warning">${Number(item.warningCount)} warning</span>` : ""}</div>
      </button>
    </article>`).join("");
  }

  function previewHtml() {
    if (!selected) return `<aside class="inventory-preview" hidden></aside>`;
    if (selected.restoring || selected.loading) return `<aside class="inventory-preview" role="dialog" aria-modal="true" aria-label="Artifact preview"><div class="inventory-preview-panel"><div role="status">Loading artifact preview…</div></div></aside>`;
    const canonical = selected.canonical || {};
    const source = selected.source;
    return `<aside class="inventory-preview" role="dialog" aria-modal="true" aria-labelledby="inventory-preview-title"><div class="inventory-preview-panel" tabindex="-1">
      <div class="inventory-preview-header"><div><div class="inventory-kicker">Recovered artifact</div><h2 id="inventory-preview-title">${esc(selected.title)}</h2></div><button class="inventory-secondary" data-inventory-action="close-preview" aria-label="Close artifact preview">Close</button></div>
      <div class="inventory-preview-grid"><div><span>Category</span>${esc(categoryLabel(selected.artifactType))}</div><div><span>Origin</span>${esc(categoryLabel(selected.origin))}</div><div><span>Confidence</span>${esc(selected.confidenceLabel || selected.confidence)}</div><div><span>Estimated date</span>${esc(formatDate(selected.estimatedCreatedAt))}</div><div><span>Source conversation</span>${esc(selected.sourceConversationTitle || "Canonical file")}</div><div><span>Message range</span>${Number(selected.sourceMessageRange?.start ?? 0)}–${Number(selected.sourceMessageRange?.end ?? 0)}</div></div>
      <h3>Recovered preview</h3><div class="inventory-preview-content">${esc(selected.contentPreview || "No preview content is available.")}</div>
      <div class="inventory-preview-actions"><button class="inventory-primary" data-inventory-action="view-source">${sourceLoaded ? "Refresh Source" : "View Source"}</button>${selected.exactDuplicateOf ? `<button class="inventory-secondary" data-related-id="${esc(selected.exactDuplicateOf)}">View original copy</button>` : ""}</div>
      <section><h3>Relationships</h3><p>${selected.exactDuplicateOf ? `Exact duplicate of ${esc(selected.exactDuplicateOf)}. Same normalized content is retained in both locations.` : "Not an exact duplicate."}</p><p>${selected.revisionGroupId ? `Revision group ${esc(selected.revisionGroupId)}, estimated version ${Number(selected.revisionIndex || 1)}.` : "No revision relationship detected."}</p></section>
      <section><h3>Classification</h3><p>${esc((selected.classification?.signals || []).join(", ") || "Classification withheld; review as unclassified material.")}</p></section>
      ${source ? `<section class="inventory-source-context"><h3>Canonical source</h3>${source.available ? `<p>Artifact ${esc(source.artifactId)} · ${esc(source.title || "")}</p>${(source.surroundingContext || []).map((message) => `<div class="inventory-source-message"><strong>${esc(message.role)} · message ${Number(message.index)}</strong><br>${esc(message.content)}</div>`).join("")}` : `<p>Source context unavailable: ${esc(source.reason)}</p>`}</section>` : ""}
      <div class="inventory-preview-content" hidden>${esc(JSON.stringify(canonical))}</div>
    </div></aside>`;
  }

  function render() {
    if (!root) return;
    const summary = result?.totalEstimateOrSummary || null;
    const canonical = canonicalInventoryMetrics(summary);
    const copy = buildInventoryCopy(canonical, Boolean(summary));
    root.innerHTML = `<main class="artifact-inventory">
      <div class="inventory-live" aria-live="polite">${esc(job ? `${job.status}: ${job.processedCount || 0} records examined` : "")}</div>
      <header class="inventory-header"><div><div class="inventory-kicker">Canonical recovery inventory</div><h2>${esc(copy.headline)}</h2><p class="inventory-subtitle">${esc(copy.subtitle)}</p></div><button class="inventory-primary" data-inventory-action="run-recovery" ${loading || recoveryJobPresentation(job)?.active ? "disabled" : ""}>${recoveryJobPresentation(job)?.controlLabel || "Run Recovery"}</button></header>
      ${progressHtml()}<section class="inventory-summary" aria-label="Recovery summary">${summaryHtml(summary)}</section>${exportHtml()}
      <section class="inventory-toolbar" aria-label="Inventory filters">
        <div class="inventory-search-row"><label class="inventory-live" for="inventory-search">Search recovered artifacts</label><input id="inventory-search" type="search" value="${esc(filters.search)}" placeholder="Search recovered metadata"><button class="inventory-secondary" data-inventory-action="clear-search">Clear</button><button class="inventory-secondary" data-inventory-action="refresh">Refresh</button></div>
        <div class="inventory-filters">
          <label>Category<select data-filter="category">${CATEGORIES.map((value) => `<option value="${value}" ${filters.category === value ? "selected" : ""}>${value ? categoryLabel(value) : "All categories"}</option>`).join("")}</select></label>
          <label>Project<input data-filter="projectLabel" value="${esc(filters.projectLabel)}" placeholder="Project metadata"></label>
          <label>Origin<select data-filter="origin">${ORIGINS.map((value) => `<option value="${value}" ${filters.origin === value ? "selected" : ""}>${value ? categoryLabel(value) : "All origins"}</option>`).join("")}</select></label>
          <label>Duplicate<select data-filter="duplicate">${["all", "exact", "unique"].map((value) => `<option ${filters.duplicate === value ? "selected" : ""}>${value}</option>`).join("")}</select></label>
          <label>Revision<select data-filter="revision">${["all", "grouped", "ungrouped"].map((value) => `<option ${filters.revision === value ? "selected" : ""}>${value}</option>`).join("")}</select></label>
          <label>Confidence<select data-filter="confidence">${["all", "high", "medium", "low"].map((value) => `<option ${filters.confidence === value ? "selected" : ""}>${value}</option>`).join("")}</select></label>
          <label>Sort<select data-filter="sort">${["newest", "oldest", "title", "category", "confidence", "recovered"].map((value) => `<option ${filters.sort === value ? "selected" : ""}>${value}</option>`).join("")}</select></label>
          <label><input type="checkbox" data-filter="unclassified" ${filters.unclassified ? "checked" : ""}> Unclassified only</label>
          <div class="inventory-filter-actions"><button class="inventory-secondary" data-inventory-action="clear-filters">Clear filters</button></div>
        </div><p class="inventory-scope">Search covers recovered titles, projects, source conversations, classification signals, and bounded preview metadata—not full archive bodies.</p>
      </section>
      <div class="inventory-results-meta"><span>${result ? `${result.items.length} result(s); ${result.scanCount || 0} bounded records examined` : ""}</span><span>Page ${pageIndex + 1}</span></div>
      <section class="inventory-list" aria-label="Recovered artifact results">${listHtml()}</section>
      <nav class="inventory-page" aria-label="Inventory pages"><button data-inventory-action="previous" ${pageIndex === 0 || loading ? "disabled" : ""}>Previous</button><button data-inventory-action="next" ${!result?.hasMore || loading ? "disabled" : ""}>Next</button></nav>
      ${previewHtml()}</main>`;
    bind();
    if (selected?.restoring) openPreview(selected.recoveryId);
  }

  async function load({ reset = false } = {}) {
    if (!user || !getCaseId() || !getProjectId()) { error = "Open a case before loading recovered artifacts."; render(); return; }
    const sequence = ++loadSequence;
    if (reset) { pageIndex = 0; cursors = [null]; }
    loading = true; error = ""; render();
    try {
      const response = await queryCallable({ caseId: getCaseId(), projectId: getProjectId(), ...filters, pageSize: 25, cursor: cursors[pageIndex] });
      if (sequence !== loadSequence) return;
      result = response.data;
      if (result.nextCursor) cursors[pageIndex + 1] = result.nextCursor;
    } catch (failure) {
      if (sequence !== loadSequence) return;
      error = failure.message || "Inventory query failed.";
    } finally {
      if (sequence !== loadSequence) return;
      loading = false; persist(); render();
    }
  }

  async function openPreview(id, includeSource = false) {
    if (!id) return;
    lastFocus = document.activeElement;
    selected = { recoveryId: id, loading: true }; sourceLoaded = includeSource; render();
    try {
      selected = (await previewCallable({ caseId: getCaseId(), projectId: getProjectId(), recoveryId: id, includeSource })).data;
    } catch (failure) {
      selected = null; error = failure.message || "Artifact preview failed.";
    }
    persist(); render();
    root.querySelector(".inventory-preview-panel")?.focus();
  }

  async function runRecovery() {
    if (loading) return;
    loading = true; error = ""; render();
    try {
      let next;
      do {
        next = (await backfillCallable({ caseId: getCaseId(), projectId: getProjectId(), resume: true })).data;
        job = next; render();
      } while (next && !TERMINAL.has(next.status));
      await load({ reset: true });
    } catch (failure) {
      error = failure.message || "Recovery backfill failed."; loading = false; render();
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "error", title: "Recovery failed", message: failure.message || "The archive could not be completed.", duration: 10000 } }));
    }
  }

  async function runExport(mode) {
    if (exportBusy) return;
    exportBusy = true; error = ""; checkoutMessage = ""; render();
    try {
      let next = (await exportCallable({
        caseId: getCaseId(), projectId: getProjectId(), mode
      })).data;
      exportJob = next; render();
      while (next && !TERMINAL.has(next.status)) {
        next = (await exportCallable({ caseId: getCaseId(), projectId: getProjectId(), resume: true })).data;
        exportJob = next; render();
      }
      await refreshEntitlement();
    } catch (failure) {
      error = failure.message || "Archive export failed.";
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "error", title: "Export failed", message: failure.message || "The archive could not be created.", duration: 10000 } }));
    } finally {
      exportBusy = false; render();
    }
  }

  async function refreshEntitlement() {
    if (!user || !getCaseId() || !getProjectId()) return null;
    try {
      entitlement = (await entitlementCallable({
        caseId: getCaseId(), projectId: getProjectId()
      })).data;
      return entitlement;
    } catch {
      entitlement = null;
      return null;
    }
  }

  async function startPaidExport() {
    const status = await refreshEntitlement();
    if (status?.status === "available") {
      checkoutMessage = "";
      purchasePanel = false;
      render();
      return runExport("all");
    }
    if (status?.status === "reserved") {
      checkoutMessage = "Your paid Recovery Export is already being prepared.";
      render();
      return;
    }
    purchasePanel = true;
    checkoutMessage = "";
    render();
    root.querySelector(".inventory-purchase .inventory-primary")?.focus();
  }

  async function purchaseExport(ticketCount = 1) {
    if (purchaseBusy) return;
    purchaseBusy = true;
    error = "";
    render();
    try {
      const response = await checkoutCallable({ caseId: getCaseId(), projectId: getProjectId(), ticketCount });
      const url = new URL(response.data.url);
      if (url.protocol !== "https:" || url.hostname !== "checkout.stripe.com") {
        throw new Error("Secure Checkout returned an invalid destination.");
      }
      sessionStorage.setItem(CHECKOUT_RETURN_KEY, JSON.stringify({
        view: "archive",
        checkout: "started",
        caseId: getCaseId(),
        projectId: getProjectId(),
        ticketCount,
        availableCapacityBeforePurchase: Number(entitlement?.availableCapacity || 0),
        startedAt: Date.now()
      }));
      window.location.assign(url.href);
    } catch (failure) {
      purchaseBusy = false;
      error = failure.message || "Secure Checkout could not be opened.";
      render();
    }
  }

  function checkoutReturnIntent() {
    let saved = null;
    try {
      saved = JSON.parse(sessionStorage.getItem(CHECKOUT_RETURN_KEY) || "null");
    } catch { /* a malformed optional return intent is ignored */ }
    const intent = recoveryCheckoutReturnIntent({
      search: window.location.search,
      saved
    });
    if (intent) sessionStorage.setItem(CHECKOUT_RETURN_KEY, JSON.stringify(intent));
    return intent;
  }

  function clearCheckoutReturn() {
    sessionStorage.removeItem(CHECKOUT_RETURN_KEY);
    history.replaceState({}, "", `${window.location.pathname}?view=archive`);
  }

  async function processCheckoutReturn(intent) {
    if (intent.checkout === "cancelled") {
      checkoutConfirming = false;
      checkoutMessage = "Checkout was cancelled. You have not been charged by this flow.";
      render();
      clearCheckoutReturn();
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "info", title: "Checkout cancelled", message: "You have not been charged.", duration: 5000 } }));
      return;
    }
    checkoutConfirming = true;
    checkoutMessage = "Confirming purchase with the Recovery Ticket ledger…";
    render();
    for (let attempt = 0; attempt < 20; attempt++) {
      const status = await refreshEntitlement();
      if (recoveryCheckoutLedgerState(status, intent) === "available") {
        checkoutConfirming = false;
        checkoutMessage = `${Number(intent.ticketCount || 0).toLocaleString()} Recovery Ticket${Number(intent.ticketCount || 0) === 1 ? "" : "s"} available.`;
        render();
        clearCheckoutReturn();
        window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "success", title: "Recovery Tickets available", message: Number(intent.ticketCount || 0).toLocaleString() + " ticket" + (Number(intent.ticketCount || 0) === 1 ? "" : "s") + " ready for your case.", duration: 6000 } }));
        return;
      }
      await new Promise((resolve) => setTimeout(resolve, 1000));
    }
    checkoutMessage = "Purchase still processing. Refresh Archive to continue checking the authoritative ticket ledger.";
    render();
  }

  function handleCheckoutReturn() {
    const intent = checkoutReturnIntent();
    if (!intent) return Promise.resolve();
    if (!checkoutReturnPromise) {
      checkoutReturnPromise = processCheckoutReturn(intent).finally(() => {
        checkoutReturnPromise = null;
      });
    }
    return checkoutReturnPromise;
  }

  async function downloadExport() {
    try {
      const response = await downloadCallable({ caseId: getCaseId(), projectId: getProjectId() });
      const link = document.createElement("a");
      link.href = response.data.url;
      link.download = response.data.fileName || "SHERLOCK-Archive.zip";
      document.body.appendChild(link); link.click(); link.remove();
    } catch (failure) {
      error = failure.message || "Archive download failed."; render();
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "error", title: "Download unavailable", message: "The archive is complete, but the download link is no longer available. Open the export details to try again.", duration: 10000 } }));
    }
  }

  function bind() {
    root.querySelectorAll("[data-filter]").forEach((control) => control.addEventListener("change", () => {
      filters[control.dataset.filter] = control.type === "checkbox" ? control.checked : control.value;
      load({ reset: true });
    }));
    const search = root.querySelector("#inventory-search");
    search?.addEventListener("input", () => {
      filters.search = search.value;
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => load({ reset: true }), 300);
    });
    root.querySelectorAll("[data-recovery-id]").forEach((button) => button.addEventListener("click", () => openPreview(button.dataset.recoveryId)));
    root.querySelectorAll("[data-related-id]").forEach((button) => button.addEventListener("click", () => openPreview(button.dataset.relatedId)));
    root.querySelectorAll("[data-inventory-action]").forEach((button) => button.addEventListener("click", () => {
      const action = button.dataset.inventoryAction;
      if (action === "run-recovery") runRecovery();
      if (action === "refresh") load();
      if (action === "next" && result?.hasMore) { pageIndex++; load(); }
      if (action === "previous" && pageIndex > 0) { pageIndex--; load(); }
      if (action === "clear-search") { filters.search = ""; load({ reset: true }); }
      if (action === "clear-filters") { Object.assign(filters, { category: "", projectLabel: "", origin: "", duplicate: "all", revision: "all", confidence: "all", unclassified: false, search: "", sort: "newest" }); load({ reset: true }); }
      if (action === "view-source" && selected) openPreview(selected.recoveryId, true);
      if (action === "export-all") startPaidExport();
      if (action === "buy-tickets") { purchasePanel = true; checkoutMessage = ""; render(); root.querySelector(".inventory-purchase .inventory-primary")?.focus(); }
      if (action === "purchase-export") purchaseExport(Number(button.dataset.ticketCount || 1));
      if (action === "close-purchase") { purchasePanel = false; render(); }
      if (action === "download-export") downloadExport();
      if (action === "close-preview") { selected = null; sourceLoaded = false; persist(); render(); lastFocus?.focus?.(); }
    }));
  }

  function watchJob() {
    jobUnsubscribe?.(); jobUnsubscribe = null;
    exportUnsubscribe?.(); exportUnsubscribe = null;
    entitlementUnsubscribe?.(); entitlementUnsubscribe = null;
    if (!user || !getCaseId() || !getProjectId()) return;
    jobUnsubscribe = onSnapshot(doc(db, "users", user.uid, "projects", getProjectId(), "recoveryJobs", "artifactRecoveryBackfill"), (snapshot) => {
      job = snapshot.exists() ? snapshot.data() : null;
      trackRecoveryJob(job, "users/" + user.uid + "/projects/" + getProjectId() + "/recoveryJobs/artifactRecoveryBackfill");
      render();
    }, (failure) => { error = failure.message; render(); });
    exportUnsubscribe = onSnapshot(doc(db, "users", user.uid, "projects", getProjectId(), "recoveryJobs", "artifactArchiveExport"), (snapshot) => {
      exportJob = snapshot.exists() ? snapshot.data() : null;
      trackExportJob(exportJob, "users/" + user.uid + "/projects/" + getProjectId() + "/recoveryJobs/artifactArchiveExport");
      render();
    }, (failure) => { error = failure.message; render(); });
    entitlementUnsubscribe = onSnapshot(doc(db, "users", user.uid, "exportTicketLedgers", getCaseId()), () => {
      void refreshEntitlement().then(() => render());
    }, (failure) => { error = failure.message; render(); });
  }

  function onKeydown(event) {
    if (event.key === "Escape" && selected) { selected = null; persist(); render(); lastFocus?.focus?.(); }
    if (event.key === "Tab" && selected) {
      const panel = root.querySelector(".inventory-preview-panel");
      const focusable = [...panel?.querySelectorAll("button,input,select,[tabindex]:not([tabindex='-1'])") || []];
      if (!focusable.length) return;
      const first = focusable[0], last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
  }
  root?.addEventListener("keydown", onKeydown);

  return {
    setSession(nextUser) {
      user = nextUser;
      if (!user) {
        jobUnsubscribe?.(); exportUnsubscribe?.(); entitlementUnsubscribe?.(); jobUnsubscribe = null; exportUnsubscribe = null; entitlementUnsubscribe = null; job = null; exportJob = null; result = null; selected = null; entitlement = null; purchasePanel = false; restoredKey = null; render(); return;
      }
      refresh({ reset: true });
    },
    refresh,
    destroy() { jobUnsubscribe?.(); exportUnsubscribe?.(); entitlementUnsubscribe?.(); clearTimeout(searchTimer); root?.removeEventListener("keydown", onKeydown); }
  };
}
