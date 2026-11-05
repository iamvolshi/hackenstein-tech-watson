const fs = require("fs");
const path = require("path");

describe("callable investigation ownership contract", () => {
  const indexSource = fs.readFileSync(path.resolve(__dirname, "../index.js"), "utf8");
  const mirrorSource = fs.readFileSync(path.resolve(__dirname, "../telemetryMirror.js"), "utf8");

  test("existing investigations cannot be reassigned", () => {
    expect(mirrorSource).toContain("INVESTIGATION_OWNERSHIP_MISMATCH");
    expect(mirrorSource).not.toContain("await snap.ref.update({ userId, projectId");
  });

  test("direct investigation handlers require ownership", () => {
    const handlers = [
      "processSmithTask",
      "processNextSmithTask",
      "reviewInvestigationPlan",
      "recoverInvestigationPlan"
    ];

    for (const handler of handlers) {
      const start = indexSource.indexOf(`exports.${handler} = onCall`);
      expect(start).toBeGreaterThanOrEqual(0);
      const next = indexSource.indexOf("\nexports.", start + 1);
      const body = indexSource.slice(start, next === -1 ? undefined : next);
      expect(body).toContain(
        "await requireInvestigationOwner(investigationId, request.auth.uid)"
      );
    }
  });

  test("project-aware handlers establish or verify immutable ownership", () => {
    const handlers = [
      "createInvestigationTask",
      "processAgent47Task",
      "processNextAgent47Task",
      "processWatsonTask",
      "processNextWatsonTask"
    ];

    for (const handler of handlers) {
      const start = indexSource.indexOf(`exports.${handler} = onCall`);
      expect(start).toBeGreaterThanOrEqual(0);
      const next = indexSource.indexOf("\nexports.", start + 1);
      const body = indexSource.slice(start, next === -1 ? undefined : next);
      expect(body).toContain("await ensureOwnedInvestigationRelationship(");
      expect(body).toContain("await requireInvestigationOwner(");
    }
  });

  test("triggerRecovery verifies project ownership", () => {
    const start = indexSource.indexOf("exports.triggerRecovery = onCall");
    expect(start).toBeGreaterThanOrEqual(0);
    const next = indexSource.indexOf("\nexports.", start + 1);
    const body = indexSource.slice(start, next === -1 ? undefined : next);
    expect(body).toContain("permission-denied");
    expect(body).toContain("projectSnap");
    expect(body).toContain("ownerId !== uid");
  });

  test("triggerRecovery rejects unauthenticated requests", () => {
    const start = indexSource.indexOf("exports.triggerRecovery = onCall");
    expect(start).toBeGreaterThanOrEqual(0);
    const next = indexSource.indexOf("\nexports.", start + 1);
    const body = indexSource.slice(start, next === -1 ? undefined : next);
    expect(body).toContain("unauthenticated");
  });
});
