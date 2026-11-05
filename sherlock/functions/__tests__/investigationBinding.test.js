const { BINDING_MISMATCH } = require("../investigationBinding");

function mockOwner(docs, errors = {}) {
  jest.doMock("../telemetryMirror", () => ({
    assertInvestigationOwner: jest.fn(async (investigationId) => {
      if (errors[investigationId]) throw errors[investigationId];
      if (!docs[investigationId]) throw new Error("INVESTIGATION_ACCESS_DENIED");
      return docs[investigationId];
    })
  }));
  return require("../telemetryMirror");
}

function loadBinding() {
  return require("../investigationBinding");
}

describe("resolveBoundInvestigation", () => {
  beforeEach(() => {
    jest.resetModules();
    jest.clearAllMocks();
  });

  test("keeps an investigation owned by the user and bound to the active case/project", async () => {
    mockOwner({
      inv_active: { userId: "u1", caseId: "caseA", projectId: "projA" }
    });
    const { resolveBoundInvestigation } = loadBinding();
    const result = await resolveBoundInvestigation({
      uid: "u1",
      investigationId: "inv_active",
      caseId: "caseA",
      projectId: "projA"
    });
    expect(result).toEqual({ investigationId: "inv_active", dropped: false, reason: null });
  });

  test("drops an owned investigation that is stale — not bound to the active case/project", async () => {
    mockOwner({
      inv_old: { userId: "u1", caseId: "caseOLD", projectId: "projOLD" }
    });
    const { resolveBoundInvestigation } = loadBinding();
    const result = await resolveBoundInvestigation({
      uid: "u1",
      investigationId: "inv_old",
      caseId: "caseA",
      projectId: "projA"
    });
    expect(result.dropped).toBe(true);
    expect(result.investigationId).toBeNull();
    expect(result.reason).toBe(BINDING_MISMATCH);
    expect(result.actual).toEqual({ caseId: "caseOLD", projectId: "projOLD" });
  });

  test("returns null without dropping when no investigation is supplied", async () => {
    mockOwner({});
    const { resolveBoundInvestigation } = loadBinding();
    const result = await resolveBoundInvestigation({ uid: "u1", caseId: "caseA", projectId: "projA" });
    expect(result).toEqual({ investigationId: null, dropped: false, reason: null });
  });

  test("still throws for investigations the user does not own — access control never degrades", async () => {
    mockOwner({}, {
      inv_other: Object.assign(new Error("INVESTIGATION_ACCESS_DENIED"), { code: "INVESTIGATION_ACCESS_DENIED" })
    });
    const { resolveBoundInvestigation } = loadBinding();
    await expect(
      resolveBoundInvestigation({ uid: "u1", investigationId: "inv_other", caseId: "caseA", projectId: "projA" })
    ).rejects.toThrow("INVESTIGATION_ACCESS_DENIED");
  });
});
