jest.mock("firebase-admin/firestore", () => ({
  getFirestore: jest.fn(),
  FieldValue: { serverTimestamp: () => "SERVER_TIMESTAMP" }
}));

const {
  resolveCaseProjectRelationship,
  resolveWorkspaceResetRelationship,
  investigationRelationshipFields
} = require("../identityRelationships");

function firestoreWith({ caseData, projectData, caseId = "case-1", otherCases = [] }) {
  const snapshots = {
    case: { exists: !!caseData, data: () => caseData },
    project: { exists: !!projectData, data: () => projectData }
  };
  const caseDocs = [
    ...(caseData ? [{ id: caseId, data: () => caseData }] : []),
    ...otherCases.map((entry) => ({ id: entry.id, data: () => entry.data }))
  ];
  return {
    collection: () => ({
      doc: () => ({
        collection: (name) => {
          const isCases = name === "cases";
          return {
            doc: () => ({ get: async () => snapshots[isCases ? "case" : "project"] }),
            get: async () => ({ docs: isCases ? caseDocs : [] })
          };
        }
      })
    })
  };
}

describe("identity relationship contract", () => {
  test("accepts a canonical v2 Case without a root Project identifier", async () => {
    const result = await resolveCaseProjectRelationship({
      uid: "u1",
      caseId: "case-47",
      firestore: firestoreWith({
        caseId: "case-47",
        caseData: { owner: "u1", caseId: "case-47", schemaVersion: 2 },
        projectData: null
      })
    });
    expect(result).toMatchObject({
      caseId: "case-47",
      projectId: null,
      containerCollection: "cases",
      containerId: "case-47",
      relationshipMode: "case-v2",
      legacy: false,
      schemaVersion: 2
    });
  });

  test("accepts an immutable v1 case/project pair", async () => {
    const result = await resolveCaseProjectRelationship({
      uid: "u1",
      caseId: "case-1",
      projectId: "case-1",
      firestore: firestoreWith({
        caseData: { owner: "u1", projectId: "case-1", schemaVersion: 1 },
        projectData: {
          ownerId: "u1",
          caseId: "case-1",
          projectId: "case-1",
          schemaVersion: 1
        }
      })
    });
    expect(result).toEqual(expect.objectContaining({
      caseId: "case-1",
      projectId: "case-1",
      legacy: false
    }));
  });

  test("rejects a mismatched or missing required project parent", async () => {
    await expect(resolveCaseProjectRelationship({
      uid: "u1",
      caseId: "case-1",
      projectId: "case-2",
      firestore: firestoreWith({
        caseData: { owner: "u1", projectId: "case-1", schemaVersion: 1 },
        projectData: null
      })
    })).rejects.toMatchObject({ code: "CASE_PROJECT_MISMATCH" });
  });

  test("allows only the deterministic historical namespace fallback", async () => {
    const result = await resolveCaseProjectRelationship({
      uid: "u1",
      caseId: "legacy-case",
      projectId: "project_sherlock_live",
      firestore: firestoreWith({
        caseData: { owner: "u1" },
        projectData: null
      })
    });
    expect(result.legacy).toBe(true);

    await expect(resolveCaseProjectRelationship({
      uid: "u1",
      caseId: "legacy-case",
      projectId: "guessed-project",
      firestore: firestoreWith({
        caseData: { owner: "u1" },
        projectData: null
      })
    })).rejects.toMatchObject({ code: "HISTORICAL_PROJECT_MISMATCH" });
  });

  test("accepts an explicit historical case even when the legacy project parent exists", async () => {
    const result = await resolveWorkspaceResetRelationship({
      uid: "u1",
      caseId: "legacy-case",
      requestedProjectId: "project_sherlock_live",
      firestore: firestoreWith({
        caseId: "legacy-case",
        caseData: { owner: "u1" },
        projectData: { status: "legacy-workspace" }
      })
    });

    expect(result).toMatchObject({
      caseId: "legacy-case",
      projectId: "project_sherlock_live",
      relationshipMode: "historical-explicit-fallback",
      legacy: true
    });
  });

  test("allows a historical reset when multiple historical cases exist", async () => {
    const result = await resolveWorkspaceResetRelationship({
      uid: "u1",
      caseId: "legacy-case",
      requestedProjectId: "project_sherlock_live",
      firestore: firestoreWith({
        caseId: "legacy-case",
        caseData: { owner: "u1" },
        projectData: { status: "legacy-workspace" },
        otherCases: [{ id: "legacy-sibling", data: { owner: "u1" } }]
      })
    });
    expect(result).toMatchObject({
      caseId: "legacy-case",
      projectId: "project_sherlock_live",
      legacy: true,
      relationshipMode: "historical-explicit-fallback"
    });
  });

  test("rejects the legacy fallback for a Version 1 case", async () => {
    await expect(resolveWorkspaceResetRelationship({
      uid: "u1",
      caseId: "case-1",
      requestedProjectId: "project_sherlock_live",
      firestore: firestoreWith({
        caseData: { owner: "u1", projectId: "case-1", schemaVersion: 1 },
        projectData: null
      })
    })).rejects.toMatchObject({ code: "CASE_PROJECT_MISMATCH" });
  });

  test("denies malformed and missing reset cases", async () => {
    await expect(resolveWorkspaceResetRelationship({
      uid: "u1",
      caseId: "case-1",
      requestedProjectId: "case-1",
      firestore: firestoreWith({
        caseData: { owner: "u1", projectId: "case-1" },
        projectData: null
      })
    })).rejects.toMatchObject({ code: "CASE_RELATIONSHIP_MALFORMED" });

    await expect(resolveWorkspaceResetRelationship({
      uid: "u1",
      caseId: "missing",
      requestedProjectId: "missing",
      firestore: firestoreWith({ caseData: null, projectData: null })
    })).rejects.toMatchObject({ code: "CASE_NOT_FOUND" });
  });

  test("rejects a case where the owner does not match", async () => {
    await expect(resolveCaseProjectRelationship({
      uid: "u1",
      caseId: "case-1",
      projectId: "case-1",
      firestore: firestoreWith({
        caseData: { owner: "different-user", projectId: "case-1", schemaVersion: 1 },
        projectData: { ownerId: "u1", caseId: "case-1", projectId: "case-1", schemaVersion: 1 }
      })
    })).rejects.toMatchObject({ code: "CASE_OWNERSHIP_MISMATCH" });
  });

  test("rejects a v2 case that includes a projectId field", async () => {
    await expect(resolveCaseProjectRelationship({
      uid: "u1",
      caseId: "case-47",
      projectId: "case-47",
      firestore: firestoreWith({
        caseData: { owner: "u1", caseId: "case-47", schemaVersion: 2, projectId: "case-47" },
        projectData: null
      })
    })).rejects.toMatchObject({ code: "CASE_RELATIONSHIP_MALFORMED" });
  });

  test("rejects a v1 case where projectId does not match caseId", async () => {
    await expect(resolveCaseProjectRelationship({
      uid: "u1",
      caseId: "case-1",
      projectId: "case-1",
      firestore: firestoreWith({
        caseData: { owner: "u1", projectId: "wrong-project", schemaVersion: 1 },
        projectData: null
      })
    })).rejects.toMatchObject({ code: "CASE_RELATIONSHIP_MALFORMED" });
  });

  test("rejects when project document fields are inconsistent", async () => {
    await expect(resolveCaseProjectRelationship({
      uid: "u1",
      caseId: "case-1",
      projectId: "case-1",
      firestore: firestoreWith({
        caseData: { owner: "u1", projectId: "case-1", schemaVersion: 1 },
        projectData: { ownerId: "u1", caseId: "case-1", projectId: "case-1", schemaVersion: 99 }
      })
    })).rejects.toMatchObject({ code: "CASE_PROJECT_MISMATCH" });
  });

  test("requires uid and caseId", async () => {
    await expect(resolveCaseProjectRelationship({
      uid: null,
      caseId: "case-1",
      firestore: firestoreWith({ caseData: null, projectData: null })
    })).rejects.toMatchObject({ code: "RELATIONSHIP_IDENTIFIERS_REQUIRED" });
  });

  test("investigation bindings include immutable relationship scope", () => {
    expect(investigationRelationshipFields({
      uid: "u1",
      caseId: "case-1",
      projectId: "case-1",
      sourceIds: ["s1", "s1"],
      artifactIds: ["a1"]
    })).toEqual(expect.objectContaining({
      userId: "u1",
      ownerId: "u1",
      caseId: "case-1",
      projectId: "case-1",
      sourceIds: ["s1"],
      artifactIds: ["a1"],
      schemaVersion: 1
    }));
  });
});
