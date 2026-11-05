jest.mock("firebase-admin/firestore", () => ({
  getFirestore: jest.fn(() => null),
  FieldValue: {
    serverTimestamp: jest.fn(() => ({ __serverTimestamp: true }))
  }
}));

const {
  SCOPES,
  buildAgentDecision,
  recordAgentDecision
} = require("../agentDecisions");

function makeFakeDb() {
  const writes = [];
  const docRef = (path) => ({
    path,
    id: path.split("/").pop(),
    async set(payload) {
      writes.push({ path, payload });
      return { id: this.id };
    },
    collection(name) {
      return collRef(`${path}/${name}`);
    },
    doc(id) {
      return docRef(`${path}/${id || `auto_${writes.length + 1}`}`);
    }
  });
  const collRef = (path) => ({
    path,
    doc(id) {
      return docRef(`${path}/${id || `auto_${writes.length + 1}`}`);
    }
  });
  return {
    collection(name) {
      return collRef(name);
    },
    writes
  };
}

describe("buildAgentDecision", () => {
  test("produces canonical fields with defaults", () => {
    const doc = buildAgentDecision({
      agent: "chronos",
      decision: "TIMELINE_RECONSTRUCTION_COMPLETED",
      action: "Timeline reconstruction completed",
      status: "complete",
      confidence: 0.84,
      evidenceIds: ["ev_1"],
      reasonCodes: ["ARTIFACTS_NORMALIZED"],
      summary: "3 sessions reconstructed.",
      metadata: { totalSessions: 3 }
    });

    expect(doc.agent).toBe("chronos");
    expect(doc.decision).toBe("TIMELINE_RECONSTRUCTION_COMPLETED");
    expect(doc.action).toBe("Timeline reconstruction completed");
    expect(doc.status).toBe("complete");
    expect(doc.confidence).toBe(0.84);
    expect(doc.evidenceIds).toEqual(["ev_1"]);
    expect(doc.reasonCodes).toEqual(["ARTIFACTS_NORMALIZED"]);
    expect(doc.summary).toBe("3 sessions reconstructed.");
    expect(doc.metadata).toEqual({ totalSessions: 3 });
    expect(doc.taskId).toBeNull();
    expect(doc.planId).toBeNull();
    expect(doc.durationMs).toBeNull();
    expect(doc.scope).toBeNull();
  });

  test("strips undefined fields", () => {
    const doc = buildAgentDecision({ agent: "watson", decision: "RECONSTRUCTION_COMPLETE", metadata: { a: undefined, b: 1 } });
    expect(doc.summary).toBeNull();
    expect(doc.metadata).toEqual({ b: 1 });
    expect(Object.values(doc.metadata)).not.toContain(undefined);
  });
});

describe("recordAgentDecision", () => {
  test("writes to project scope with decisionId and createdAt", async () => {
    const db = makeFakeDb();
    const result = await recordAgentDecision({
      db,
      userId: "uid-1",
      projectId: "proj-1",
      docId: "chronos_1",
      input: {
        agent: "chronos",
        decision: "TIMELINE_RECONSTRUCTION_COMPLETED",
        action: "Timeline reconstruction completed",
        status: "complete",
        summary: "Reconstructed.",
        metadata: { sourceId: "src-1" }
      }
    });

    expect(result.id).toBe("chronos_1");
    expect(result.decisionId).toBe("chronos_1");
    expect(result.scope).toBe(SCOPES.PROJECT);
    expect(db.writes).toHaveLength(1);
    expect(db.writes[0].path).toBe("users/uid-1/projects/proj-1/decisions/chronos_1");
    expect(db.writes[0].payload.createdAt).toEqual({ __serverTimestamp: true });
    expect(db.writes[0].payload.decisionId).toBe("chronos_1");
  });

  test("writes to investigation scope", async () => {
    const db = makeFakeDb();
    const result = await recordAgentDecision({
      db,
      investigationId: "inv-1",
      input: {
        agent: "sherlock",
        decision: "SYNTHESIS_COMPLETE",
        action: "Synthesis complete",
        status: "complete"
      }
    });

    expect(result.scope).toBe(SCOPES.INVESTIGATION);
    expect(db.writes).toHaveLength(1);
    expect(db.writes[0].path.startsWith("investigations/inv-1/decisions/")).toBe(true);
  });

  test("throws when project scope is missing user/project context", async () => {
    const db = makeFakeDb();
    await expect(
      recordAgentDecision({ db, input: { agent: "chronos", decision: "X" } })
    ).rejects.toThrow(/userId and projectId/);
  });
});
