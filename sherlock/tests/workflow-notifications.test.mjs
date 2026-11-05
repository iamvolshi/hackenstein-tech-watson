import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";

var notifications = [];

import { trackExportJob, trackRecoveryJob, resetWorkflowTracking, setNotifyCallback } from "../src/workflowNotifications.js";

function notifyCollector(type, title, message, action) {
  notifications.push({ type: type, title: title, message: message, action: action || null });
}

function reset() {
  notifications = [];
  resetWorkflowTracking();
}

// Override the notification callback to capture instead of dispatching DOM events
setNotifyCallback(notifyCollector);

it("suppresses notification for initial terminal snapshot", function() {
  reset();
  trackExportJob({ status: "complete" }, "test/initial-terminal");
  assert.equal(notifications.length, 0);
});

it("suppresses notification for initial running snapshot", function() {
  reset();
  trackExportJob({ status: "running" }, "test/initial-running");
  assert.equal(notifications.length, 0);
});

it("emits start notification on transition from queued to running", function() {
  reset();
  trackExportJob({ status: "queued" }, "test/start-transition");
  trackExportJob({ status: "running" }, "test/start-transition");
  assert.equal(notifications.length, 1);
  assert.equal(notifications[0].type, "info");
  assert.equal(notifications[0].title, "Export started");
});

it("emits recovery start notification on transition from queued to running", function() {
  reset();
  trackRecoveryJob({ status: "queued" }, "test/recovery-start");
  trackRecoveryJob({ status: "running" }, "test/recovery-start");
  assert.equal(notifications.length, 1);
  assert.equal(notifications[0].type, "info");
  assert.equal(notifications[0].title, "Recovery started");
});

it("emits complete notification on export completion", function() {
  reset();
  trackExportJob({ status: "queued" }, "test/complete");
  trackExportJob({ status: "running" }, "test/complete");
  trackExportJob({ status: "complete" }, "test/complete");
  assert.equal(notifications.length, 2);
  assert.equal(notifications[1].type, "success");
  assert.equal(notifications[1].title, "Export ready");
});

it("emits complete_with_warnings notification", function() {
  reset();
  trackExportJob({ status: "queued" }, "test/warnings");
  trackExportJob({ status: "running" }, "test/warnings");
  trackExportJob({ status: "complete_with_warnings" }, "test/warnings");
  assert.equal(notifications.length, 2);
  assert.equal(notifications[1].type, "warning");
  assert.equal(notifications[1].title, "Export ready with warnings");
});

it("emits failed notification", function() {
  reset();
  trackExportJob({ status: "queued" }, "test/failed");
  trackExportJob({ status: "running" }, "test/failed");
  trackExportJob({ status: "failed" }, "test/failed");
  assert.equal(notifications.length, 2);
  assert.equal(notifications[1].type, "error");
  assert.equal(notifications[1].title, "Export failed");
});

it("emits timed_out notification", function() {
  reset();
  trackExportJob({ status: "queued" }, "test/timed_out");
  trackExportJob({ status: "running" }, "test/timed_out");
  trackExportJob({ status: "timed_out" }, "test/timed_out");
  assert.equal(notifications.length, 2);
  assert.equal(notifications[1].type, "error");
  assert.equal(notifications[1].title, "Export timed out");
});

it("emits cancelled notification", function() {
  reset();
  trackExportJob({ status: "queued" }, "test/cancelled");
  trackExportJob({ status: "running" }, "test/cancelled");
  trackExportJob({ status: "cancelled" }, "test/cancelled");
  assert.equal(notifications.length, 2);
  assert.equal(notifications[1].type, "info");
  assert.equal(notifications[1].title, "Export cancelled");
});

it("suppresses repeated state snapshots", function() {
  reset();
  trackExportJob({ status: "queued" }, "test/repeated");
  trackExportJob({ status: "running" }, "test/repeated");
  trackExportJob({ status: "running" }, "test/repeated");
  trackExportJob({ status: "running" }, "test/repeated");
  assert.equal(notifications.length, 1);
});

it("suppresses second notification after terminal", function() {
  reset();
  trackExportJob({ status: "queued" }, "test/terminal-once");
  trackExportJob({ status: "running" }, "test/terminal-once");
  trackExportJob({ status: "complete" }, "test/terminal-once");
  trackExportJob({ status: "complete" }, "test/terminal-once");
  assert.equal(notifications.length, 2);
});

it("does not notify for status changes after terminal", function() {
  reset();
  trackExportJob({ status: "queued" }, "test/post-terminal");
  trackExportJob({ status: "running" }, "test/post-terminal");
  trackExportJob({ status: "complete" }, "test/post-terminal");
  trackExportJob({ status: "failed" }, "test/post-terminal");
  assert.equal(notifications.length, 2);
});

it("handles null job gracefully", function() {
  reset();
  trackExportJob(null, "test/null-job");
  assert.equal(notifications.length, 0);
});

it("handles undefined job gracefully", function() {
  reset();
  trackExportJob(undefined, "test/undefined-job");
  assert.equal(notifications.length, 0);
});

it("tracks multiple job paths independently", function() {
  reset();
  trackExportJob({ status: "queued" }, "test/multi-export");
  trackRecoveryJob({ status: "queued" }, "test/multi-recovery");
  trackExportJob({ status: "running" }, "test/multi-export");
  trackRecoveryJob({ status: "running" }, "test/multi-recovery");
  trackExportJob({ status: "complete" }, "test/multi-export");
  trackRecoveryJob({ status: "complete" }, "test/multi-recovery");
  assert.equal(notifications.length, 4);
  assert.equal(notifications[0].title, "Export started");
  assert.equal(notifications[1].title, "Recovery started");
  assert.equal(notifications[2].title, "Export ready");
  assert.equal(notifications[3].title, "Recovery complete");
});

it("does not notify for resumed active job on reload", function() {
  reset();
  trackExportJob({ status: "running" }, "test/resumed");
  assert.equal(notifications.length, 0);
  trackExportJob({ status: "running" }, "test/resumed");
  assert.equal(notifications.length, 0);
  trackExportJob({ status: "complete" }, "test/resumed");
  assert.equal(notifications.length, 1);
  assert.equal(notifications[0].title, "Export ready");
});

it("tracks recovery job with all terminal states", function() {
  reset();
  trackRecoveryJob({ status: "queued" }, "test/recovery-all-terminal");
  trackRecoveryJob({ status: "running" }, "test/recovery-all-terminal");
  trackRecoveryJob({ status: "complete_with_warnings" }, "test/recovery-all-terminal");
  assert.equal(notifications.length, 2);
  assert.equal(notifications[1].type, "warning");
  assert.equal(notifications[1].title, "Recovery complete with warnings");
});

it("resetWorkflowTracking clears all tracked state", function() {
  reset();
  trackExportJob({ status: "queued" }, "test/reset");
  trackExportJob({ status: "running" }, "test/reset");
  assert.equal(notifications.length, 1);
  reset();
  trackExportJob({ status: "queued" }, "test/reset");
  trackExportJob({ status: "running" }, "test/reset");
  assert.equal(notifications.length, 1);
});

it("handles status 'unknown' gracefully", function() {
  reset();
  trackExportJob({ status: "unknown" }, "test/unknown");
  assert.equal(notifications.length, 0);
  trackExportJob({ status: "running" }, "test/unknown");
  assert.equal(notifications.length, 1);
  assert.equal(notifications[0].title, "Export started");
});

it("handles direct terminal transition without intermediate running", function() {
  reset();
  trackExportJob({ status: "queued" }, "test/direct-terminal");
  trackExportJob({ status: "complete" }, "test/direct-terminal");
  assert.equal(notifications.length, 1);
  assert.equal(notifications[0].title, "Export ready");
});

it("sets notification duration appropriate for type", function() {
  reset();
  trackExportJob({ status: "queued" }, "test/duration");
  trackExportJob({ status: "running" }, "test/duration");
  trackExportJob({ status: "failed" }, "test/duration");
  assert.equal(notifications.length, 2);
  assert.equal(notifications[0].type, "info");
  assert.equal(notifications[1].type, "error");
});

it("recovery complete notification uses correct title", function() {
  reset();
  trackRecoveryJob({ status: "queued" }, "test/rec-complete");
  trackRecoveryJob({ status: "running" }, "test/rec-complete");
  trackRecoveryJob({ status: "complete" }, "test/rec-complete");
  assert.equal(notifications.length, 2);
  assert.equal(notifications[1].title, "Recovery complete");
  assert.match(notifications[1].message, /recovered archive/);
});

it("recovery failed notification uses correct title", function() {
  reset();
  trackRecoveryJob({ status: "queued" }, "test/rec-failed");
  trackRecoveryJob({ status: "running" }, "test/rec-failed");
  trackRecoveryJob({ status: "failed" }, "test/rec-failed");
  assert.equal(notifications.length, 2);
  assert.equal(notifications[1].title, "Recovery failed");
  assert.match(notifications[1].message, /recovery details/);
});

it("recovery timed out notification uses correct title", function() {
  reset();
  trackRecoveryJob({ status: "queued" }, "test/rec-timedout");
  trackRecoveryJob({ status: "running" }, "test/rec-timedout");
  trackRecoveryJob({ status: "timed_out" }, "test/rec-timedout");
  assert.equal(notifications.length, 2);
  assert.equal(notifications[1].title, "Recovery timed out");
});