import test from "node:test";
import assert from "node:assert/strict";
import { completedReports, reportDeepLink, shouldNotify, unreadReportCount } from "../src/investigationNotificationsModel.js";

const ready = (id, viewedAt = null) => ({ id, status: "complete", completionNotification: { eventId: `completion_${id}`, readyAt: new Date(`2026-07-${id === "new" ? "21" : "20"}`), viewedAt } });

test("reports include only successfully completed investigations with a central event", () => {
  const reports = completedReports([ready("old"), ready("new"), { id: "failed", status: "failed", completionNotification: { eventId: "x" } }, { id: "missing", status: "complete" }]);
  assert.deepEqual(reports.map((report) => report.id), ["new", "old"]);
});

test("badge counts unread reports and clears viewed reports", () => {
  assert.equal(unreadReportCount([ready("new"), ready("old", new Date())]), 1);
});

test("browser delivery requires opt-in, permission, and an unseen event", () => {
  const report = ready("new");
  assert.equal(shouldNotify({ previousEventIds: new Set(), report, browserEnabled: true, permission: "granted" }), true);
  assert.equal(shouldNotify({ previousEventIds: new Set(["completion_new"]), report, browserEnabled: true, permission: "granted" }), false);
  assert.equal(shouldNotify({ previousEventIds: new Set(), report, browserEnabled: false, permission: "granted" }), false);
});

test("deep links target the completed report", () => {
  assert.equal(reportDeepLink("inv 1", "https://example.test"), "https://example.test/app?view=reports&report=inv%201");
});
