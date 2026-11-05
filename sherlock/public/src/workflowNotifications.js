var TERMINAL = new Set(["complete", "complete_with_warnings", "failed", "timed_out", "cancelled"]);
var tracked = new Map();

var notifyCallback = function(type, title, message, action) {
  var detail = {
    type: type,
    title: title,
    message: message,
    duration: type === "error" ? 10000 : type === "warning" ? 8000 : 5000
  };
  if (action) detail.action = action;
  try {
    window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: detail }));
  } catch (e) {}
};

function getTracker(path) {
  var t = tracked.get(path);
  if (!t) {
    t = { lastStatus: null, notifiedTerminal: false, notifiedStart: false, initialSnapshotDone: false };
    tracked.set(path, t);
  }
  return t;
}

function handleTransition(job, path, kind) {
  if (!job) return;
  var tracker = getTracker(path);
  var status = String(job.status || "unknown");

  if (!tracker.initialSnapshotDone) {
    tracker.initialSnapshotDone = true;
    tracker.lastStatus = status;
    if (TERMINAL.has(status)) {
      tracker.notifiedTerminal = true;
    }
    if (["running"].includes(status)) {
      tracker.notifiedStart = true;
    }
    return;
  }

  if (status === tracker.lastStatus) return;
  if (tracker.notifiedTerminal) return;

  tracker.lastStatus = status;

  if (TERMINAL.has(status)) {
    tracker.notifiedTerminal = true;
    switch (status) {
      case "complete":
        notifyCallback("success", kind === "export" ? "Export ready" : "Recovery complete",
          kind === "export" ? "Your case archive is ready to download." : "Your recovered archive is ready.");
        break;
      case "complete_with_warnings":
        notifyCallback("warning", kind === "export" ? "Export ready with warnings" : "Recovery complete with warnings",
          kind === "export" ? "The archive was created, but some items could not be included." : "The archive was created, but some items could not be restored.");
        break;
      case "failed":
        notifyCallback("error", kind === "export" ? "Export failed" : "Recovery failed",
          kind === "export" ? "The archive could not be created. Review the export details and try again." : "The archive could not be completed. Review the recovery details before retrying.");
        break;
      case "timed_out":
        notifyCallback("error", kind === "export" ? "Export timed out" : "Recovery timed out",
          "The " + (kind === "export" ? "export" : "recovery") + " did not finish within the allowed processing window.");
        break;
      case "cancelled":
        notifyCallback("info", kind === "export" ? "Export cancelled" : "Recovery cancelled",
          "The " + (kind === "export" ? "export" : "recovery") + " job was stopped before completion.");
        break;
    }
  } else if (status === "running" && !tracker.notifiedStart) {
    tracker.notifiedStart = true;
    notifyCallback("info", kind === "export" ? "Export started" : "Recovery started",
      kind === "export" ? "SHERLOCK is preparing your case archive. You can continue working while it is created." : "SHERLOCK is reconstructing your archive. Progress remains available in the recovery workspace.");
  }
}

export function setNotifyCallback(callback) {
  notifyCallback = callback;
}

export function trackExportJob(job, jobPath) {
  handleTransition(job, jobPath, "export");
}

export function trackRecoveryJob(job, jobPath) {
  handleTransition(job, jobPath, "recovery");
}

export function resetWorkflowTracking() {
  tracked.clear();
}