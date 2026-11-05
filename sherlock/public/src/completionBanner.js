import { switchToWorkspace, switchToTab } from "./navigation.js";
import { getFunctions, httpsCallable } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-functions.js";

export function createCompletionBanner({ root, completedReports }) {
  const bannerEl = root;
  const viewBtn = document.getElementById("banner-view-report");
  const exportBtn = document.getElementById("banner-export");
  const closeBtn = document.getElementById("banner-close");
  let bannerDismissed = false;
  let currentReport = null;

  function show(report) {
    currentReport = report;
    bannerDismissed = false;
    bannerEl.classList.remove("hidden", "completion-banner--exit");
    requestAnimationFrame(() => bannerEl.classList.add("completion-banner--visible"));
    window.dispatchEvent(new CustomEvent("sherlock:companion-context", {
      detail: {
        completed: true,
        message: "Investigation complete. Review the report or ask questions about the findings.",
        reportId: report?.id
      }
    }));
  }

  function hide() {
    bannerEl.classList.remove("completion-banner--visible");
    bannerEl.classList.add("completion-banner--exit");
    setTimeout(() => bannerEl.classList.add("hidden"), 200);
    currentReport = null;
    window.dispatchEvent(new CustomEvent("sherlock:companion-context", {
      detail: { completed: false }
    }));
  }

  function hasUnviewed(reports) {
    return reports.some((r) => !r.completionNotification?.viewedAt);
  }

  function latestUnviewed(reports) {
    return reports.filter((r) => !r.completionNotification?.viewedAt)
      .sort((a, b) => (b.completionNotification?.readyAt || b.completedAt || 0) - (a.completionNotification?.readyAt || a.completedAt || 0))[0] || null;
  }

  function sync(reports) {
    if (bannerDismissed) return;
    const report = latestUnviewed(reports);
    if (report) show(report);
    else hide();
  }

  if (viewBtn) {
    viewBtn.addEventListener("click", async () => {
      if (!currentReport) return;
      switchToWorkspace("report");
      switchToTab("report", "report-reports");
      if (window.__sherlockSelectReport) window.__sherlockSelectReport(currentReport.id);
      hide();
    });
  }

  if (exportBtn) {
    exportBtn.addEventListener("click", async () => {
      if (!currentReport) return;
      try {
        const call = (name, data = {}) => httpsCallable(getFunctions(), name)(data);
        await call("recoveryExport", { investigationId: currentReport.id });
        window.dispatchEvent(new CustomEvent("sherlock:notify", {
          detail: { type: "success", title: "Export complete", message: "Investigation data has been exported.", duration: 3000 }
        }));
      } catch (_) {
        window.dispatchEvent(new CustomEvent("sherlock:notify", {
          detail: { type: "error", title: "Export failed", message: "Could not export investigation data.", duration: 5000 }
        }));
        return;
      }
      hide();
    });
  }

  if (closeBtn) {
    closeBtn.addEventListener("click", () => {
      bannerDismissed = true;
      hide();
    });
  }

  window.addEventListener("sherlock:reports-updated", (e) => {
    sync(e.detail?.reports || []);
  });

  window.addEventListener("sherlock:open-report", (e) => {
    const id = e.detail?.reportId;
    if (id && window.__sherlockSelectReport) window.__sherlockSelectReport(id);
    hide();
  });

  return { show, hide, sync, setDismissed: (v) => { bannerDismissed = v; } };
}
