jest.mock("firebase-functions", () => ({ logger: { info: jest.fn(), error: jest.fn() } }));
jest.mock("firebase-admin/firestore", () => ({
  FieldValue: { serverTimestamp: jest.fn(() => "SERVER_TIMESTAMP") }
}));

const {
  CONFIDENCE_STATES,
  parseTranscriptMessages,
  normalizeTranscript,
  resolveProjects,
  detectNarrativeEvents,
  generateProjectArcs,
  generateJourneySummary,
  buildNarrativeReconstruction,
  persistNarrativeReconstruction
} = require("../narrativeReconstruction");
const { MAX_BATCH_BYTES, serializedBytes } = require("../firestoreBatch");

function fakeCollectionRef() {
  const docs = new Map();
  return {
    doc(id) {
      if (!docs.has(id)) docs.set(id, { id, snapshot: { exists: false, data: () => null } });
      return docs.get(id);
    },
    async get() {
      return { docs: [...docs.values()].map((entry) => ({ id: entry.id, ref: entry, data: () => entry.snapshot.data() })) };
    }
  };
}

function fakeDb() {
  const commits = [];
  return {
    commits,
    batch() {
      const operations = [];
      return {
        operations,
        set(ref, data, options) { operations.push({ type: "set", ref, data, options }); },
        delete(ref) { operations.push({ type: "delete", ref }); },
        async commit() { commits.push(operations.slice()); }
      };
    }
  };
}

function fakeProjectBase() {
  const collections = new Map();
  const refs = new Map();
  return {
    collection(name) {
      if (!collections.has(name)) {
        if (name === "state") {
          collections.set(name, {
            doc(id) {
              if (!refs.has(id)) {
                refs.set(id, {
                  id,
                  ref: { id, set: jest.fn(async () => null) }
                });
              }
              return refs.get(id).ref;
            }
          });
        } else {
          collections.set(name, fakeCollectionRef());
        }
      }
      return collections.get(name);
    }
  };
}

function conversation(id, title, createdAt, content, overrides = {}) {
  return {
    id,
    data: {
      type: "conversation",
      sourceId: "archive-1",
      conversationId: id,
      title,
      createdAt,
      updatedAt: createdAt,
      extractedContent: content,
      checksum: `checksum-${id}`,
      ...overrides
    }
  };
}

describe("Narrative Reconstruction Engine", () => {
  test("normalizes transcripts with participants, timestamps, evidence, and attachments", () => {
    const transcript = normalizeTranscript(conversation(
      "conv-1",
      "Project Meridian kickoff",
      "2026-06-03T09:15:00.000Z",
      "User: Start Project Meridian.\n\nAssistant: Architecture approved.",
      { attachmentIds: ["artifact-release"] }
    ));

    expect(transcript.transcriptId).toMatch(/^tr_/);
    expect(transcript.participants).toEqual(["User", "Assistant"]);
    expect(transcript.messages).toHaveLength(2);
    expect(transcript.attachmentIds).toEqual(["artifact-release"]);
    expect(transcript.evidenceIds).toEqual(["conv-1"]);
    expect(transcript.sourceReferences[0].checksum).toBe("checksum-conv-1");
    expect(transcript.confidenceState).toBe(CONFIDENCE_STATES.CONFIRMED);
  });

  test("message parsing preserves roles and marks conversation-level timestamps as inferred", () => {
    const messages = parseTranscriptMessages(
      "Alice: We are blocked.\nBob: Recovery completed.",
      "2026-06-04T08:30:00.000Z"
    );
    expect(messages.map((message) => message.participant)).toEqual(["Alice", "Bob"]);
    expect(messages.every((message) => message.timestampState === CONFIDENCE_STATES.INFERRED)).toBe(true);
  });

  test("renamed conversations resolve to one stable project identity", () => {
    const transcripts = [
      normalizeTranscript(conversation("a", "Project Meridian kickoff", "2026-06-03", "User: Project Meridian started.")),
      normalizeTranscript(conversation("b", "Meridian release recovery", "2026-06-04", "User: Project Meridian recovery completed."))
    ];
    const projects = resolveProjects(transcripts);
    expect(projects).toHaveLength(1);
    expect(projects[0].projectIdentityId).toMatch(/^proj_/);
    expect(projects[0].conversationIds).toEqual(["a", "b"]);
  });

  test("detects typed events with complete traceability and evidence states", () => {
    const result = buildNarrativeReconstruction([
      conversation(
        "conv-1",
        "Project Meridian",
        "2026-06-03T09:15:00.000Z",
        "User: Project Meridian started.\nAssistant: Decision: use the preserved archive.\nUser: Deployment failed.",
        { attachmentIds: ["release.zip"] }
      ),
      conversation(
        "conv-2",
        "Project Meridian recovery",
        "2026-06-04T08:30:00.000Z",
        "User: Recovery completed and the release shipped."
      )
    ]);

    expect(result.events.map((event) => event.eventType)).toEqual(expect.arrayContaining([
      "project_start", "architectural_decision", "setback", "recovery", "release", "completion"
    ]));
    for (const event of result.events) {
      expect(event.supportingEvidenceIds.length).toBeGreaterThan(0);
      expect(event.supportingConversationIds.length).toBeGreaterThan(0);
      expect(event.supportingArtifactIds.length).toBeGreaterThan(0);
      expect(["confirmed", "inferred", "unresolved"]).toContain(event.confidenceState);
    }
  });

  test("project arcs and overall journey retain event and evidence links", () => {
    const reconstruction = buildNarrativeReconstruction([
      conversation("conv-1", "Project Meridian", "2026-06-03", "User: Project Meridian started. Decision: build the first release."),
      conversation("conv-2", "Project Meridian", "2026-06-04", "User: A blocker caused a setback. Recovery completed.")
    ]);
    const arcs = generateProjectArcs(reconstruction.projects, reconstruction.events);
    const journey = generateJourneySummary(reconstruction.projects, reconstruction.events, arcs);

    expect(arcs[0].eventIds.length).toBeGreaterThan(0);
    expect(arcs[0].evidenceIds).toEqual(expect.arrayContaining(["conv-1", "conv-2"]));
    expect(journey.projectIdentityIds).toEqual([reconstruction.projects[0].projectIdentityId]);
    expect(journey.eventIds.length).toBe(reconstruction.events.length);
    expect(journey.summary).toContain("identified project");
  });

  test("insufficient timestamps remain unresolved rather than confirmed", () => {
    const reconstruction = buildNarrativeReconstruction([
      conversation("conv-undated", "Unresolved work", null, "User: A milestone was reached.")
    ]);
    expect(reconstruction.transcripts[0].confidenceState).toBe(CONFIDENCE_STATES.UNRESOLVED);
    expect(reconstruction.events[0].confidenceState).toBe(CONFIDENCE_STATES.UNRESOLVED);
  });

  test("persist splits large transcript payloads into byte-bounded batches", async () => {
    const db = fakeDb();
    const projectBase = fakeProjectBase();
    const transcripts = Array.from({ length: 120 }, (_, index) => ({
      transcriptId: `tr_${String(index).padStart(4, "0")}`,
      schemaVersion: 1,
      sourceId: "archive-1",
      conversationId: `conv-${index}`,
      title: `Conversation ${index}`,
      text: `User: ${"a".repeat(40000)}\nAssistant: ${"b".repeat(40000)}\nUser: ${"c".repeat(40000)}`,
      messages: [],
      evidenceIds: [`conv-${index}`],
      sourceReferences: [{ sourceId: "archive-1", artifactId: `conv-${index}` }]
    }));
    const reconstruction = {
      schemaVersion: 1,
      transcripts,
      projects: [],
      events: [],
      arcs: [],
      journey: { title: "Overall project journey", summary: "test", confidenceState: "unresolved" }
    };

    await persistNarrativeReconstruction({ db, projectBase, reconstruction });

    const transcriptCommits = db.commits.filter((commit) =>
      commit.some((op) => op.type === "set" && op.ref.id.startsWith("tr_"))
    );
    expect(transcriptCommits.length).toBeGreaterThan(1);
    for (const commit of transcriptCommits) {
      const commitBytes = commit.reduce((sum, op) => sum + serializedBytes(op.data), 0);
      expect(commitBytes).toBeLessThanOrEqual(MAX_BATCH_BYTES);
    }
    const committedTranscriptIds = db.commits.flatMap((commit) =>
      commit.filter((op) => op.type === "set" && op.ref.id.startsWith("tr_")).map((op) => op.ref.id)
    );
    expect(committedTranscriptIds).toHaveLength(120);
  });

  test("persist writes all transcript documents across batches", async () => {
    const db = fakeDb();
    const projectBase = fakeProjectBase();
    const transcripts = Array.from({ length: 40 }, (_, index) => ({
      transcriptId: `tr_small_${String(index).padStart(3, "0")}`,
      schemaVersion: 1,
      sourceId: "archive-1",
      conversationId: `conv-${index}`,
      title: `Conversation ${index}`,
      text: `User: hello ${index}`,
      messages: [],
      evidenceIds: [`conv-${index}`]
    }));
    const reconstruction = {
      schemaVersion: 1,
      transcripts,
      projects: [],
      events: [],
      arcs: [],
      journey: { title: "Overall project journey", summary: "test", confidenceState: "unresolved" }
    };

    await persistNarrativeReconstruction({ db, projectBase, reconstruction });

    const committedTranscriptIds = db.commits.flatMap((commit) =>
      commit.filter((op) => op.type === "set" && op.ref.id.startsWith("tr_")).map((op) => op.ref.id)
    );
    expect(committedTranscriptIds).toHaveLength(40);
  });
});
