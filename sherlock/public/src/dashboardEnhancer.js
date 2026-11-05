/* ============================================
   SHERLOCK — Dashboard Enhancement Module
   OCME Modernization (Phase II / Sprint 1.4) — July 2026
   ============================================ */

import { Card, MetricCard, StatusBadge, EmptyState, InvestigationBanner, Section, SkeletonCard } from "./componentLibrary.js";
import { toMillis } from "./investigationTimelineModel.js";
import { buildStudyEvents } from "./studyModel.js";
import {
  getCaseStatusPresentation,
  getPrimaryAction,
  getActiveSpecialistPresentation,
  getLatestMeaningfulActivity,
  sortCases,
  filterCases,
  formatRelativeTime
} from "./workspacePresentationModel.js";

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

export function enhanceDashboard({ dashboardState, bannerRoot }) {
  const enhState = {
    activeInvestigation: null,
    search: "",
    statusFilter: "all",
    orderBy: "recent"
  };

  function updateBanner(investigation) {
    if (!bannerRoot) return;
    enhState.activeInvestigation = investigation || null;
    if (!investigation) {
      bannerRoot.classList.add("hidden");
      bannerRoot.replaceChildren();
      return;
    }
    bannerRoot.classList.remove("hidden");

    const statusPres = getCaseStatusPresentation(investigation);
    const specPres = getActiveSpecialistPresentation(investigation);
    const specText = specPres ? `${specPres.identity.displayName} (${specPres.identity.roleTitle})` : "—";
    const actText = specPres ? specPres.task : (investigation.status || "Waiting");

    bannerRoot.replaceChildren(InvestigationBanner({
      phase: statusPres.label,
      specialist: specText,
      activity: actText,
      confidence: investigation.domainConfidence != null ? investigation.domainConfidence : dashboardState?.domainConfidence,
      remaining: investigation.remainingWork ? `${investigation.remainingWork} tasks` : "—",
      estimatedCompletion: investigation.estimatedCompletion ? new Date(toMillis(investigation.estimatedCompletion)).toLocaleTimeString() : "—"
    }));
  }

  function getTrustLevel(investigation) {
    if (!investigation) return { score: null, label: "Unknown" };
    const score = investigation.trustScore ?? investigation.domainConfidence;
    if (score == null) return { score: null, label: "Unknown" };
    if (score >= 0.7) return { score, label: "High" };
    if (score >= 0.4) return { score, label: "Moderate" };
    return { score, label: "Low" };
  }

  function renderCaseCards(host, rawInvestigations) {
    if (!host) return;
    const container = host.querySelector(".enhanced-case-cards");
    if (!container) return;

    container.replaceChildren();

    // Loading State
    if (rawInvestigations === null || rawInvestigations === undefined) {
      const loadWrap = el("div", "dashboard-loading");
      loadWrap.setAttribute("role", "status");
      loadWrap.setAttribute("aria-live", "polite");
      loadWrap.append(el("p", "dashboard-loading-text", "Loading cases…"));
      loadWrap.append(el("div", "dashboard-skeleton-grid", [
        SkeletonCard(1),
        SkeletonCard(1),
        SkeletonCard(1)
      ]));
      container.append(loadWrap);
      return;
    }

    // Empty State: No cases in system at all
    if (!rawInvestigations.length) {
      const emptyWrap = el("div", "dashboard-empty-wrap");
      const emptyCreate = el("button", "dashboard-primary-btn", "Create a Case");
      emptyCreate.type = "button";
      emptyCreate.addEventListener("click", () => {
        document.body.dispatchEvent(new CustomEvent("sherlock:create-case", { bubbles: true }));
      });
      emptyWrap.append(emptyCreate);
      container.append(emptyWrap);
      container.append(EmptyState({
        title: "No cases yet",
        description: "Cases organize your investigations into separate workspaces. Drop files into the upload pane to start, or create a case first.",
        icon: "+"
      }));
      return;
    }

    // Filter and Sort cases
    const filtered = filterCases(rawInvestigations, { search: enhState.search, statusFilter: enhState.statusFilter });
    const sorted = sortCases(filtered, enhState.orderBy);

    // Controls bar
    const controls = el("div", "dashboard-controls");

    const searchInput = el("input", "dashboard-search");
    searchInput.type = "search";
    searchInput.placeholder = "Search cases by name, query, or ID…";
    searchInput.value = enhState.search;
    searchInput.setAttribute("aria-label", "Search cases");
    searchInput.addEventListener("input", (e) => {
      enhState.search = e.target.value;
      renderCaseCards(host, rawInvestigations);
    });

    const filterSelect = el("select", "dashboard-select");
    filterSelect.setAttribute("aria-label", "Filter by status");
    filterSelect.innerHTML = `
      <option value="all">All statuses</option>
      <option value="active">Active</option>
      <option value="complete">Complete</option>
      <option value="failed">Failed / Errors</option>
    `;
    filterSelect.value = enhState.statusFilter;
    filterSelect.addEventListener("change", (e) => {
      enhState.statusFilter = e.target.value;
      renderCaseCards(host, rawInvestigations);
    });

    const sortSelect = el("select", "dashboard-select");
    sortSelect.setAttribute("aria-label", "Sort cases");
    sortSelect.innerHTML = `
      <option value="recent">Most recent</option>
      <option value="oldest">Oldest</option>
      <option value="name">A–Z</option>
      <option value="status">By status</option>
    `;
    sortSelect.value = enhState.orderBy;
    sortSelect.addEventListener("change", (e) => {
      enhState.orderBy = e.target.value;
      renderCaseCards(host, rawInvestigations);
    });

    controls.append(searchInput, filterSelect, sortSelect);

    // Empty State: No cases match search/filter
    if (!sorted.length) {
      const clearBtn = el("button", "dashboard-clear-btn", "Clear filters");
      clearBtn.addEventListener("click", () => {
        enhState.search = "";
        enhState.statusFilter = "all";
        renderCaseCards(host, rawInvestigations);
      });

      container.append(controls);
      container.append(EmptyState({
        title: "No matching cases",
        description: "No cases match your current search or filter. Adjust your criteria to see your cases.",
        icon: "~",
        action: clearBtn
      }));
      return;
    }

    // Grid of Case Cards
    const cardsGrid = el("div", "dashboard-case-grid");

    sorted.forEach((inv) => {
      const statusPres = getCaseStatusPresentation(inv);
      const primaryAction = getPrimaryAction(inv);
      const specPres = getActiveSpecialistPresentation(inv);
      const events = buildStudyEvents({ investigation: inv });
      const activity = getLatestMeaningfulActivity(inv, events);
      const trust = getTrustLevel(inv);
      const lastActivityMs = inv.updatedAt || inv.createdAt;
      const relativeTime = formatRelativeTime(lastActivityMs);

      const card = el("div", "dashboard-case-card");
      card.setAttribute("role", "button");
      card.setAttribute("tabindex", "0");

      // Check if this is the currently selected/active case
      const activeCaseId = document.getElementById("workspace-title")?.textContent?.trim();
      const isSelectedCase = activeCaseId && activeCaseId !== "Project Sherlock Live" &&
        (inv.title === activeCaseId || inv.question === activeCaseId || inv.id === activeCaseId);
      if (isSelectedCase) {
        card.classList.add("is-selected");
      }

      // Top row: status indicator + case name
      const topRow = el("div", "card-top-row");
      const statusIndicator = el("span", `card-status-indicator ${statusPres.variant ? `indicator-${statusPres.variant}` : "indicator-info"}`);
      statusIndicator.title = statusPres.label;
      const nameEl = el("h3", "card-case-name", inv.title || inv.question || "Untitled Case");
      if (isSelectedCase) {
        const selectedMark = el("span", "card-selected-mark", "Current");
        nameEl.append(selectedMark);
      }
      topRow.append(statusIndicator, nameEl);
      card.append(topRow);

      // Metadata row: status + activity + ID
      const metaRow = el("div", "card-meta-row");
      const statusEl = el("span", "card-status-label", statusPres.label);
      const activityEl = el("span", "card-activity", activity.title);
      const timeEl = el("span", "card-time", relativeTime);
      metaRow.append(statusEl, activityEl, timeEl);
      card.append(metaRow);

      // Specialist row (if active)
      if (specPres) {
        const specRow = el("div", "card-spec-row");
        const specIcon = el("span", "card-spec-icon");
        specIcon.style.color = specPres.identity.color || "var(--shell-text-faint)";
        specIcon.innerHTML = `<i class="${specPres.identity.icon || "fa-solid fa-user"}"></i>`;
        const specName = el("span", "card-spec-name", `${specPres.identity.displayName} · ${specPres.task}`);
        specRow.append(specIcon, specName);
        card.append(specRow);
      }

      // Trust or confidence row (for terminal states)
      if (statusPres.isTerminal && trust.score != null) {
        const trustRow = el("div", "card-trust-row");
        const trustLabel = el("span", "card-trust-label", "Trust");
        const trustBar = el("span", "card-trust-bar");
        const trustFill = el("span", "card-trust-fill");
        const pct = Math.max(0, Math.min(100, trust.score * 100));
        const barColor = pct >= 70 ? "var(--color-verified)" : pct >= 40 ? "var(--color-warning)" : "var(--color-contradiction)";
        trustFill.style.cssText = `width:${pct}%;background:${barColor};`;
        trustBar.append(trustFill);
        trustRow.append(trustLabel, trustBar);
        card.append(trustRow);
      }

      // Card actions
      const actionsRow = el("div", "card-actions-row");
      const ctaBtn = el("button", "card-cta", primaryAction.label);
      ctaBtn.type = "button";
      ctaBtn.innerHTML = `<i class="${primaryAction.icon}" style="font-size:0.65rem"></i> ${primaryAction.label}`;

      const handleNav = (e) => {
        if (e) e.stopPropagation();
        const url = new URL(window.location);
        url.searchParams.set("view", primaryAction.targetView.replace("view-", ""));
        url.searchParams.set(primaryAction.targetView === "view-reports" ? "report" : "investigation", inv.id);
        window.history.pushState({}, "", url);
        if (primaryAction.targetView === "view-reports" && window.__sherlockSelectReport) {
            window.__sherlockSelectReport(inv.id);
        } else if (window.__sherlockSelectInvestigation) {
            window.__sherlockSelectInvestigation(inv.id);
        }
        window.__sherlockActivateWorkspace?.(primaryAction.targetView);
      };

      ctaBtn.addEventListener("click", (e) => { e.stopPropagation(); handleNav(e); });
      actionsRow.append(ctaBtn);
      card.append(actionsRow);

      // Card-level click + keyboard
      card.addEventListener("click", handleNav);
      card.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          handleNav();
        }
      });

      cardsGrid.append(card);
    });

    container.append(controls, cardsGrid);
  }

  function addCaseCardsContainer(dashboardHost) {
    if (!dashboardHost) return;
    let container = dashboardHost.querySelector(".enhanced-case-cards");
    if (!container) {
      container = el("div", "enhanced-case-cards");
      const ticker = dashboardHost.querySelector("#system-status-ticker");
      if (ticker && ticker.parentNode) {
        ticker.parentNode.insertBefore(container, ticker.nextSibling);
      } else {
        dashboardHost.append(container);
      }
    }
    return container;
  }

  return { updateBanner, renderCaseCards, addCaseCardsContainer, getTrustLevel };
}