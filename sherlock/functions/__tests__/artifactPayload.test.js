const zlib = require("zlib");
const { Writable } = require("stream");

const {
  INLINE_TEXT_MAX_BYTES,
  prepareTextPayload,
  resolveTextPayload,
  reconstructTextPayload,
  sha256Hex
} = require("../ingestion/artifactPayload");
const {
  ARTIFACT_INLINE_TEXT_MAX_BYTES,
  externalizeArtifactPayloads
} = require("../ingestion/artifactWriter");
const { hydrateArtifactPayloads } = require("../artifactReader");

function mockBucket() {
  const saved = new Map();
  return {
    saved,
    bucket: {
      file: jest.fn((storagePath) => ({
        save: jest.fn(async (buffer, options) => {
          saved.set(storagePath, { buffer, options });
        }),
        createWriteStream: jest.fn((options) => {
          const chunks = [];
          return new Writable({
            write(chunk, _encoding, callback) {
              chunks.push(Buffer.from(chunk));
              callback();
            },
            final(callback) {
              saved.set(storagePath, { buffer: Buffer.concat(chunks), options });
              callback();
            }
          });
        }),
        download: jest.fn(async () => [saved.get(storagePath).buffer])
      }))
    }
  };
}

describe("artifact payload storage", () => {
  test("keeps small extractedContent inline for legacy compatibility", async () => {
    const result = await prepareTextPayload({
      uid: "u1",
      projectId: "p1",
      ownerType: "scanResults",
      ownerId: "source-1",
      text: "small artifact text"
    });

    expect(result.externalized).toBe(false);
    expect(result.fields.extractedContent).toBe("small artifact text");
    expect(result.fields.contentExternalized).toBeUndefined();
    expect(result.fields.payloadByteLength).toBe(Buffer.byteLength("small artifact text", "utf8"));
    expect(await resolveTextPayload(result.fields)).toBe("small artifact text");
  });

  test("stores oversized extractedContent losslessly outside Firestore", async () => {
    const { bucket, saved } = mockBucket();
    const text = `intro\n${"large payload needle ".repeat(Math.ceil(INLINE_TEXT_MAX_BYTES / 20))}`;

    const result = await prepareTextPayload({
      bucket,
      uid: "u1",
      projectId: "p1",
      ownerType: "scanResults",
      ownerId: "source-1",
      text
    });

    expect(result.externalized).toBe(true);
    expect(result.fields.extractedContent).toBeUndefined();
    expect(result.fields.contentExternalized).toBe(true);
    expect(result.fields.contentLocation.storagePath).toBe("users/u1/projects/p1/payloads/scanResults/source-1/extractedContent.txt.gz");

    const stored = saved.get(result.fields.contentLocation.storagePath);
    expect(zlib.gunzipSync(stored.buffer).toString("utf8")).toBe(text);
    expect(result.fields.payloadHash).toBe(sha256Hex(text));
    expect(JSON.stringify(result.fields).length).toBeLessThan(50_000);
  });

  test("resolves and reconstructs external payloads through the shared abstraction", async () => {
    const { bucket } = mockBucket();
    const text = "external payload ".repeat(60_000);
    const result = await prepareTextPayload({
      bucket,
      uid: "u2",
      projectId: "p2",
      ownerType: "artifacts",
      ownerId: "artifact-1",
      text
    });

    await expect(resolveTextPayload(result.fields, { bucket })).resolves.toBe(text);
    await expect(reconstructTextPayload(result.fields, { bucket })).resolves.toBe(text);
  });

  test("keeps preview bounded while preserving full external payload", async () => {
    const { bucket } = mockBucket();
    const text = "0123456789".repeat(100_000);
    const result = await prepareTextPayload({
      bucket,
      uid: "u3",
      projectId: "p3",
      ownerType: "scanResults",
      ownerId: "source-3",
      text
    });

    expect(result.fields.previewText).toBe(text.slice(0, 4000));
    expect(result.fields.previewLength).toBe(4000);
    expect(await resolveTextPayload(result.fields, { bucket })).toBe(text);
  });
});

describe("artifact payload consumers", () => {
  test("externalizes mixed artifact searchableContent without changing artifact identity", async () => {
    const { bucket } = mockBucket();
    const artifact = {
      id: "artifact-47",
      title: "Large JSON",
      searchableContent: "json event ".repeat(90_000)
    };

    const result = await externalizeArtifactPayloads({
      artifact,
      bucket,
      uid: "u1",
      projectId: "p1",
      artifactId: "artifact-47"
    });

    expect(result.id).toBe("artifact-47");
    expect(result.searchableContent).toBeUndefined();
    expect(result.payloads.searchableContent.storagePath)
      .toBe("users/u1/projects/p1/payloads/artifacts/artifact-47/searchableContent.txt.gz");
    expect(await resolveTextPayload(result, { fieldName: "searchableContent", bucket }))
      .toBe(artifact.searchableContent);
  });

  test("externalizes artifact extractedContent before it can bloat Firestore batch requests", async () => {
    const { bucket } = mockBucket();
    const artifact = {
      id: "artifact-batch-safe",
      title: "Batch-safe artifact",
      extractedContent: "artifact text ".repeat(Math.ceil((ARTIFACT_INLINE_TEXT_MAX_BYTES + 1) / 14))
    };

    const result = await externalizeArtifactPayloads({
      artifact,
      bucket,
      uid: "u1",
      projectId: "p1",
      artifactId: "artifact-batch-safe"
    });

    expect(result.extractedContent).toBeUndefined();
    expect(result.payloads.extractedContent.storagePath)
      .toBe("users/u1/projects/p1/payloads/artifacts/artifact-batch-safe/extractedContent.txt.gz");
    await expect(resolveTextPayload(result, { fieldName: "extractedContent", bucket }))
      .resolves.toBe(artifact.extractedContent);
  });

  test("hydrates external artifact payloads for export and Chronos consumers", async () => {
    const { bucket } = mockBucket();
    const text = "export reconstruction text ".repeat(50_000);
    const payload = await prepareTextPayload({
      bucket,
      uid: "u4",
      projectId: "p4",
      ownerType: "artifacts",
      ownerId: "artifact-export",
      text
    });

    jest.doMock("firebase-admin/storage", () => ({
      getStorage: () => ({ bucket: () => bucket })
    }));

    const hydrated = await hydrateArtifactPayloads({
      title: "Artifact Export",
      ...payload.fields
    });

    await expect(resolveTextPayload(hydrated, { bucket })).resolves.toBe(text);
  });
});
