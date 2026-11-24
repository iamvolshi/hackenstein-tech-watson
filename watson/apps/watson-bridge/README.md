# Watson Bridge

Thin TypeScript adapter that tacks Watson on top of the TRIFACTA API for
Hackenstein. It is the TypeScript head on a Python body, a visible stitch,
not a merge.

The TRIFACTA API (Python/FastAPI) answers a question with ERIE plus
K-record provenance. This bridge takes that answer, feeds each cited fact
to Watson as evidence, runs a Watson investigation, and returns Watson's
human-readable conclusion: summary, confidence, claims, and citations, with
every citation carrying its KID so the report traces back to the record.

Watson itself is untouched. The bridge only calls the public Watson SDK
(`@archetron/watson-sdk`).

## Run

From the `watson/` monorepo root:

```bash
npm install        # links the new app into the workspace (once)
npm run build --workspace=@archetron/watson-bridge
npm start --workspace=@archetron/watson-bridge
```

Or from inside `apps/watson-bridge`:

```bash
npm run build
npm start
```

Port comes from `PORT` (default `3000`). No API keys are needed to run the
bridge.

## Endpoints

### `GET /health`

```bash
curl http://localhost:3000/health
```

```json
{"ok": true, "service": "watson-bridge", "protocolVersion": "1.1", "mode": "deterministic"}
```

### `POST /report`

Input: the ERIE answer plus its K-record citations, as returned by the
TRIFACTA API.

```bash
curl -X POST http://localhost:3000/report \
  -H 'content-type: application/json' \
  -d '{
    "question": "Who created the monster?",
    "answer": "Victor Frankenstein created the monster.",
    "citations": [
      {"source": "frankenstein", "content": "Victor Frankenstein created the monster.", "kid": "k-0001"},
      {"source": "frankenstein", "content": "The monster was assembled from stolen body parts.", "kid": "k-0002"}
    ]
  }'
```

Response: Watson's conclusion, with KIDs carried through.

```json
{
  "investigationId": "…",
  "question": "Who created the monster?",
  "answer": "Victor Frankenstein created the monster.",
  "summary": "The available evidence supports the claims that victor Frankenstein created the monster and the monster was assembled from stolen body parts.",
  "confidence": 0.75,
  "claims": [
    {"id": "…", "text": "Victor Frankenstein created the monster.", "status": "supported", "confidence": 1, "supportingEvidence": [{"evidenceId": "…", "offsetStart": 0, "offsetEnd": 42}]}
  ],
  "citations": [
    {"claimId": "…", "evidenceId": "…", "kid": "k-0001", "source": "frankenstein", "offsetStart": 0, "offsetEnd": 42}
  ],
  "evidence": [
    {"evidenceId": "…", "kid": "k-0001", "source": "frankenstein", "content": "Victor Frankenstein created the monster."}
  ],
  "generatedAt": "…",
  "mode": "deterministic"
}
```

Notes:

- Each citation becomes one Watson evidence entry. When a citation carries
  a `kid`, the Watson evidence source is `katie:<kid>`; otherwise the
  citation's own `source` is used. The original source and the KID are both
  preserved in the response's `evidence` map and on every citation.
- An empty `citations` list is valid. It returns a clean empty conclusion
  (`confidence: 0`, no claims, `investigationId: null`) instead of an error.
- Bad input returns `400` with an `error` message. Bodies over 1 MB are
  rejected.

## LLM: not needed for the demo

The bridge runs Watson's deterministic path: the default `EvidenceAnalyzer`
with `SimpleClaimExtractor`. One claim per cited fact, status `supported`,
summary assembled from the claims, confidence from the claim count (0.6 for
one, 0.75 for two, 0.9 for three or more). No model call, no key, fully
replayable.

The `watson-llm-analyzer` package (`LlmAnalyzer`, OpenAI-compatible
provider) is the optional upgrade. Wiring it in would mean constructing the
`WatsonClient` with an `LlmAnalyzer` and supplying a provider API key and
base URL. What it would add: genuinely synthesized prose and claims instead
of one-claim-per-fact, and citation validation against the model output.
What it would cost: a key, a network call per report, and
non-deterministic output. For the Hackenstein demo the deterministic path
suffices; the LLM is a later polish step, not a requirement.

## Tests

```bash
npx jest apps/watson-bridge/tests --runInBand
```

Covers: KID preserved through the evidence mapping, `POST /report` returning
a full conclusion for cited facts, empty citations handled cleanly, and
`/health`.

## Host (Render)

Blueprint: `watson/apps/watson-bridge/render.yaml` (Render > New > Blueprint > this repo, branch `watson-bridge-host`). Build: `npm ci && node apps/watson-bridge/build-for-host.mjs` from `watson/`, which builds the bridge's own packages in dependency order. Start: `node apps/watson-bridge/dist/index.js`. No key, deterministic path only.

CORS: the browser page calls the bridge from another origin. `WATSON_CORS_ORIGINS` (comma-separated) limits who may; unset allows any origin, safe because the bridge holds no key.
