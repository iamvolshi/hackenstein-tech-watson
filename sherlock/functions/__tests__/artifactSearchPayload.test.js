const zlib = require("zlib");

function firestoreMock({ artifactDocs = [], scanResultDocs = [] }) {
  const artifactsQuery = {
    where: jest.fn(() => artifactsQuery),
    get: jest.fn(async () => ({ docs: artifactDocs }))
  };
  const scanResultsQuery = {
    doc: jest.fn(() => ({ get: jest.fn(async () => ({ exists: false })) })),
    orderBy: jest.fn(() => scanResultsQuery),
    limit: jest.fn(() => scanResultsQuery),
    get: jest.fn(async () => ({ docs: scanResultDocs }))
  };
  const subsystemMetric = { set: jest.fn(async () => {}) };
  const metricRef = {
    set: jest.fn(async () => {}),
    collection: jest.fn(() => ({ doc: jest.fn(() => subsystemMetric) }))
  };
  const projectDoc = {
    collection: jest.fn((name) => {
      if (name === "artifacts") return artifactsQuery;
      if (name === "scanResults") return scanResultsQuery;
      if (name === "state") return { doc: jest.fn(() => metricRef) };
      throw new Error(`Unexpected collection ${name}`);
    })
  };
  const projectsCollection = { doc: jest.fn(() => projectDoc) };
  const userDoc = { collection: jest.fn(() => projectsCollection) };
  const usersCollection = { doc: jest.fn(() => userDoc) };
  const db = { collection: jest.fn(() => usersCollection) };

  return { db, artifactsQuery, scanResultsQuery };
}

describe("artifact search payload retrieval", () => {
  beforeEach(() => {
    jest.resetModules();
  });

  test("searches oversized external scanResult content without inline extractedContent", async () => {
    const fullText = [
      "A quiet opening section.",
      "The crucial needlesignal appears only inside the externalized payload.",
      "A closing section."
    ].join("\n");
    const storagePath = "users/u1/projects/p1/payloads/scanResults/source-1/extractedContent.txt.gz";
    const descriptor = {
      type: "cloud_storage",
      provider: "firebase_storage",
      storagePath,
      fieldName: "extractedContent",
      contentType: "text/plain; charset=utf-8",
      contentEncoding: "gzip",
      charLength: fullText.length,
      byteLength: Buffer.byteLength(fullText, "utf8"),
      hash: require("../ingestion/artifactPayload").sha256Hex(fullText)
    };

    const scanResultDocs = [{
      id: "source-1",
      data: () => ({
        sourceId: "source-1",
        contentPreview: "A quiet opening section.",
        payloads: { extractedContent: descriptor },
        contentExternalized: true
      })
    }];
    const { db, scanResultsQuery } = firestoreMock({ scanResultDocs });

    jest.doMock("firebase-admin/firestore", () => ({ getFirestore: () => db }));
    jest.doMock("firebase-admin/storage", () => ({
      getStorage: () => ({
        bucket: () => ({
          file: jest.fn(() => ({
            download: jest.fn(async () => [zlib.gzipSync(Buffer.from(fullText, "utf8"))])
          }))
        })
      })
    }));

    const { searchArtifacts } = require("../ingestion/artifactSearch");
    const result = await searchArtifacts({
      uid: "u1",
      projectId: "p1",
      query: "needlesignal",
      maxResults: 3
    });

    expect(scanResultsQuery.orderBy).toHaveBeenCalledWith("processedAt", "desc");
    expect(result.artifacts).toHaveLength(1);
    expect(result.artifacts[0]).toMatchObject({
      artifactId: "scan:source-1",
      sourceId: "source-1",
      type: "content_match"
    });
    expect(result.artifacts[0].matchedContent).toContain("needlesignal");
  });

  test("prefers a canonical artifact and skips the same-source scan result", async () => {
    const artifactDocs = [{
      id: "source-1_source",
      data: () => ({
        sourceId: "source-1",
        title: "Needlesignal canonical record",
        extractedContent: "Needlesignal canonical evidence."
      })
    }];
    const scanResultDocs = [{
      id: "source-1",
      data: () => ({ sourceId: "source-1", extractedContent: "Needlesignal legacy duplicate." })
    }];
    const { db } = firestoreMock({ artifactDocs, scanResultDocs });

    jest.doMock("firebase-admin/firestore", () => ({
      getFirestore: () => db,
      FieldValue: { increment: jest.fn(), serverTimestamp: jest.fn() }
    }));
    const { searchArtifacts } = require("../ingestion/artifactSearch");
    const result = await searchArtifacts({ uid: "u1", projectId: "p1", query: "needlesignal" });

    expect(result.artifacts).toHaveLength(1);
    expect(result.artifacts[0].artifactId).toBe("source-1_source");
    expect(result.artifacts[0].matchedContent).toContain("canonical evidence");
  });
});
