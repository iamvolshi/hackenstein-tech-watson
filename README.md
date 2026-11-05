# Scribe

**PEEP sees, RATTER records independently, Curator files it. No
manual entry. All engines together, locally.**

Scribe is the observation environment for chats. PEEP watches what
you are doing on your computer — in LinkedIn and WhatsApp as you
use them — RATTER keeps an independent record of what PEEP saw,
and Curator files it into a K-record. A chat message arriving, a
reply, an appointment mentioned, an invitation, a commitment: that
is the event layer Scribe is for. Posts and feeds are not — Scribe
is chats only, for now.

Everything runs on your own machine, in this one repo. There are no
remote services, no API calls to the original repos, no accounts,
no tokens. The originals stay untouched — they are sources Scribe
copied from, not services it calls.

## The loop

```
You, using a chat in your browser
        │
        ▼
PEEP sees — the Scribe Observer extension watches the chat you have
open, read-only, while you are present. It records the exact message
sent and the exact response, with timestamps, sender, channel,
provenance. Observation only: no interpretation, no control, no
replying. (peep/ + extension/)
        │
        ▼
RATTER records independently — its own hash-chained, tamper-evident,
append-only log, on disk, independent of the model's own account
and of PEEP's store. If the model says one thing and RATTER's log
says another, RATTER's log is the record that stands. (ratter/)
        │
        ▼
The engines run — ARCHE directing: TEMPE stamps it, ERIE retrieves
from the durable record, KATIE registers it under the kernel KID,
ELLE derives lessons. (scribe/engines/)
        │
        ▼
SHERLOCK investigates — the observation joins the Sherlock case
bundle for its chat, as canonical evidence, with the derived
judgments and the open questions (known unknowns) the record
leaves. Sherlock's running system is a Firebase web app and does
not run inside Scribe; the case bundle is what it ingests when
the case is taken there. (sherlock/ + scribe/sherlock_adapter.py)
        │
        ▼
WATSON tells it — the vendored Watson SDK runs one investigation
over the channel's filed evidence (Native SHERLOCK–Watson
Protocol v1.1) and returns a conclusion: a prose summary,
confidence, claims with citations. Deterministic — no model, no
API key. (watson/ + scribe/watson_adapter.py + scribe/watson_bridge.ts)
        │
        ▼
Curator files it — the observation lands in a K-record file in
Curator's format: append-only, hash deduped, never rewritten.
The fact is filed verbatim; anything derived (an appointment, an
invitation, a commitment — and Watson's telling) is filed as a
judgment, labelled derived, never as a fact.
(scribe/curator_file.py + curator/)
```

## What Scribe can see — and what it cannot

**It can see, live:** any chat you have open in your browser, once
you turn observation on for that site. The mechanism is the Scribe
Observer extension (`extension/`): a user-installed Chrome MV3
extension, in the DEVSnitcher pattern (see `devsnitcher/`) —
it reads what is on screen in the tab you are looking at, sends it
to the Scribe bridge on `http://127.0.0.1:8765`, and never clicks,
types, sends, or changes the page. One deliberate exception to
verbatim: the text passes through DEVSnitcher's real redaction code
first (bundled from `devsnitcher/redaction/` — see
`extension/build-redaction.sh`), so tokens and credential-bearing
URLs become `[REDACTED]` before leaving the page. An append-only
record must never become a secret store. You can pause or stop it any
time from the popup. The loop is proven end-to-end on the bundled
demo chat page (`demo/chat.html`, fictional) with zero platform
risk.

**It cannot see, live, by default: LinkedIn and WhatsApp.** Both
platforms prohibit automated copying from their services, even
read-only, even of your own chats, even in your own browser:

- **LinkedIn**, User Agreement §8.2 (effective 3 November 2025):
  > "Develop, support or use software, devices, scripts, robots or
  > any other means or processes (such as crawlers, browser plugins
  > and add-ons or any other technology) to scrape or copy the
  > Services, including profiles and other data from the Services."
  >
  LinkedIn's help page adds that it does not permit "browser
  plug-ins, or browser extensions that scrape, modify the
  appearance of, or automate activity on LinkedIn's website", and
  that members using such tools "risk having their accounts
  restricted or shut down."
  https://www.linkedin.com/legal/user-agreement

- **WhatsApp**, Terms of Service ("Harm To WhatsApp Or Our
  Users"):
  > "You must not (or assist others to) directly, indirectly,
  > through automated or other means access, use, copy, adapt,
  > modify, prepare derivative works based upon, distribute ...
  > our Services in impermissible or unauthorized manners."
  >
  WhatsApp's FAQ warns against "any automated extraction of
  information from WhatsApp for any unpermitted purposes" —
  "Using WhatsApp in any of the ways listed below may cause your
  account to be banned."
  https://www.whatsapp.com/legal/terms-of-service

  There is also no sanctioned live route: no personal WhatsApp
  API (Business Platform is business-number only), and LinkedIn's
  Messages API is approved-partners-only with no application
  process.

So the extension ships with both hosts **gated OFF**: the adapters
exist, but observation stays off until you read the platform's own
words in the popup and deliberately switch that site on. The
account at risk is yours, so the choice is yours — never silent,
never default. The gates live in `extension/gates.js`; if a
platform's terms change, that file is where the gate changes.
This is not legal advice; it is the text of the agreements.

**What works today, with no risk, for both:** the platform's own
export, handed to Scribe as a file. WhatsApp: *Settings → Chats →
Export chat*. LinkedIn: *Settings → Data privacy → Get a copy of
your data* (messages). Scribe parses it (`scribe/snapshot.py`)
and files it through the same pipeline, marked
`observer="snapshot"` so the record always shows how it got in.
That is the fallback, not the main path — but it is the only
route for LinkedIn and WhatsApp that does not ask you to bet your
account on it.

**Not built:** no session scraper, no unofficial WhatsApp client,
no LinkedIn automation, no background driving of any site, no
Discord leg in this build. Scribe never logs in as you and never
acts as you.

## What's in this repo

| Path | What it is | Status |
| --- | --- | --- |
| `peep/` | PEEP — execution observation engine | **Verbatim copy of `CenturionOversight/peep` @ `6232ee4`** (Aug 30, 2026) + `scribe/peep_adapter.py` mapping chat observations onto real `PeepEvent`s |
| `ratter/` | RATTER — independent telemetry record | **Verbatim copy of `CenturionOversight/ratter` @ `88329d0`** (Aug 26, 2026) + `scribe/ratter_adapter.py` recording real v1.0.0 envelopes, verified by RATTER's own code |
| `sherlock/` | SHERLOCK — the internal investigator | **Verbatim copy of `CenturionOversight/sherlock` @ `365ed23`** (Aug 30, 2026) + `scribe/sherlock_adapter.py` building the case bundle. One deviation: the live Firebase `apiKey` is redacted in 5 files (see `sherlock/PROVENANCE.md`) — Scribe carries no tokens |
| `watson/` | WATSON — the certified investigation engine + SDK | **Verbatim copy of `CenturionOversight/watson` @ `b2f4107`** (Jul 30, 2026, branch `master`) + `scribe/watson_adapter.py` / `scribe/watson_bridge.ts` driving the Native SHERLOCK–Watson Protocol v1.1 with the deterministic analyzer |
| `scribe/` | The loop: pipeline, ARCHE boot, derive, snapshot parsers, Curator filing, Sherlock case, Watson telling | **Built in Scribe** |
| `scribe/engines/` | TEMPE, KATIE (+KID), ERIE, ELLE, ARCHE loop | Copied verbatim from `iamvolshi/bots` (`~/workspace/bots/bot/engines/`) — except `erie.py` / `elle.py`, which are now adapters over the real engines below |
| `curator/` | Curator — the K-record app | Copy of `iamvolshi/curator` @ `aadbc67` (code only; no `demo/`, no live `records/`) |
| `erie/` | ERIE — the real engine | **Verbatim copy of `volshi-ai/ERIE` @ `801a9c3`** (Oct 4, 2026) + `scribe/engines/erie.py` implementing its `RetrievalAdapter` over the K-record pool |
| `elle/` | ELLE — the real engine | **Verbatim copy of `volshi-ai/ELLE` @ `792b2de`** (Oct 19, 2026) + `scribe/engines/elle.py` driving its `SlowPathCoordinator` |
| `rosie/` | ROSIE — local execution runtime | **Verbatim copy of `CenturionOversight/ROSIE` @ `ed9e75f`** (Sep 14, 2026) + `scribe/rosie_adapter.py` (queue protocol + runtime tools behind the approval policy) |
| `rosie-queue/` | ROSIE's command-queue transport | Protocol copy of `ArchePersona/rosie-queue` @ `87fdbb2` (Oct 22, 2026) — README + structure + one `alive` sample pair; the live command history is deliberately NOT copied |
| `archee/` | ARCHEE — the full ARCHE engine | **Verbatim copy of `volshi-ai/ARCHEE` @ `be7c7f4`** (Aug 18, 2026) + `scribe/archee_adapter.py` booting it (MockProvider, headless). Sits alongside `scribe/arche_boot.py` — see `archee/PROVENANCE.md` for which boot the pipeline uses |
| `devsnitcher/` | DEVSnitcher — the proven MV3 extension | **Verbatim copy of `ArchePersona/devsnitcher` @ `9b12f57`** (Sep 18, 2026), moved from `vendor/` to top level in v0.4 — **live**: its real `redaction/` code runs in the observer (bundled by `extension/build-redaction.sh`) |
| `extension/` | Scribe Observer — MV3 extension, gates, adapters | **Built in Scribe**, running DEVSnitcher's real redaction code |
| `demo/chat.html` | Fictional demo chat | **Built in Scribe** |
| `fixtures/` | Fictional WhatsApp `.txt` + LinkedIn `.csv` exports | **Built in Scribe** |

**A correction to the v0.1 survey, stated plainly:** v0.1 claimed
real PEEP/RATTER code did not exist anywhere, because the builder
checked `ArchePersona` and `iamvolshi` and found only empty shells
there. That was the wrong place to look. The real, complete
PEEP and RATTER live in **`CenturionOversight`** —
`CenturionOversight/peep` (80,495 lines of Python, execution
observation, 36 tool adapters) and `CenturionOversight/ratter`
(10,497 lines of TypeScript, telemetry server + dashboard). Darren
was right and the builder was wrong: they were complete, and the
minimal versions Scribe v0.1 built in a few minutes were not them.
v0.2 removes those minimal versions and vendors the complete
originals verbatim (see `peep/PROVENANCE.md` and
`ratter/PROVENANCE.md`), with thin adapters
(`scribe/peep_adapter.py`, `scribe/ratter_adapter.py`) mapping
Scribe's chat observations onto them. Nothing in the vendored
code is edited. The adapters are the only new Scribe-owned code
on this path — and the only place Scribe's chat shape
(`chat.message` / `chat.reply`, `scribe.chat.observed`) lives,
because neither original has a chat concept of its own.

**v0.4 — the rest of the family:** the same correction applied to
the engines. v0.1–v0.3 ran *minimal ports* of ERIE and ELLE in
`scribe/engines/`; v0.4 deletes both ports and vendors the real
engines verbatim (`erie/` from `volshi-ai/ERIE` @ `801a9c3`,
`elle/` from `volshi-ai/ELLE` @ `792b2de`), with thin adapters at
the same module paths keeping the same contracts (`ErieRetriever`,
`ElleEngine`, same call shapes, same JSONL log format). The loop
runs unchanged and the suite still passes — now on the real
sufficiency gate and the real coordinator. The rest of the family
comes in the same release: ROSIE (`rosie/` runtime +
`rosie-queue/` transport, live history deliberately excluded —
see `rosie-queue/PROVENANCE.md`), ARCHEE (`archee/`, the full
engine, booted headless on the MockProvider — it sits *alongside*
`scribe/arche_boot.py`, it does not replace it; the pipeline
still runs on the loop's boot), and DEVSnitcher promoted from
reference to live (`devsnitcher/`, top level now — its real
redaction code runs in the observer). The one thing that does not
run here: ROSIE's agent path needs Strands + litellm + AWS (15
of its 36 test files cannot even collect without them), and
ARCHEE's CHIMERA web app needs fastapi/uvicorn/httpx (not
installed either). Both are vendored verbatim and reported, not
faked. Measured vendored suites: ERIE 5,869 passed, 28 skipped
(identical to the pristine source — the 12 subprocess tests fail
only when run without PYTHONPATH, an invocation artifact, not a
vendoring defect); ELLE 94 passed; ARCHEE 894 passed, 2 failed
(pre-existing in the pristine source: two public-boot tests
expect the `chimera` persona to be in-dev, the engine reports it
available); DEVSnitcher 88 passed; ROSIE 212 passed, 8 failed on
the runnable subset (the 8 fail identically in the pristine
source: 7 PEEP-visibility tests + 1 Windows-only `cmd /c`
test). ROSIE's read-only tools were smoke-tested in a venv with
pydantic installed (`list_directory`, `inspect_file` work; the
`ask` policy auto-approves nothing).

**What is real vs socket vs blocked:**

- Real: PEEP observation (the complete CenturionOversight engine:
  `PeepEvent` envelope, `EventStore`, 36 tool adapters, browser
  extension, installer — chat observations map onto it as
  `chat.message` / `chat.reply` via the adapter, one conversation
  per session); RATTER record (the complete CenturionOversight
  engine: v1.0.0 telemetry envelopes, hash chain, idempotency, and
  verification all computed by RATTER's own code, run under Bun —
  the durable log is the JSONL file, since RATTER's own stores
  are in-memory); Curator-format filing + dedupe; snapshot
  parsers; TEMPE (Python port), KATIE (Python port, KID + hash
  chain + exit-append), ERIE (the real engine: planner, binder,
  sufficiency gate, readiness packet, explicit cannot-answer —
  adapter over the K-record pool), ELLE (the real engine:
  `SlowPathCoordinator`, gossip, deterministic maturity signals),
  ARCHE boot (`EngineLoop.boot` + resume + exit-append) and
  ARCHEE boot (the full engine, MockProvider, headless); ROSIE
  command queue (issue/poll protocol over `commands/pending/` +
  `commands/done/`); DEVSnitcher redaction live in the observer;
  the extension's observation mechanism, proven on the demo page;
  SHERLOCK case bundle (canonical evidence + derived judgments +
  open questions, one JSON file per data dir — the bundle
  SHERLOCK ingests when the case is taken there); WATSON telling
  (the vendored SDK's deterministic investigation over the
  channel's filed evidence, filed as a derived judgment with its
  claims and citations).
  PEEP's own suite: 4,014 passed, 3 skipped, 2 failed (both
  pre-existing/non-code — a Windows-only native-host test on
  Linux, and a git-status test that reads the enclosing repo
  when vendored). RATTER's own suite: 24 passed, 0 failed.
  WATSON's own suite: 780 passed, 0 failed (115 suites — the
  README claims 109/680; measured is better). SHERLOCK's own
  model suite: 756 passed, 118 failed — the failures are
  pre-existing upstream (verified identical in the pristine
  source clone: case-management panel, versioned Archive CSS,
  tabpanels — tests written against a newer frontend than this
  commit). SHERLOCK's Functions suite: 1,488 passed, 1 failed
  (94 suites; the one failure is a frontend-routing label check,
  same family as the model-suite failures). Its Playwright e2e
  needs browsers and a running app, and is not run here.
- Socket: ELLE's CognitiveProvider judgment step (no model
  wired — deterministic rules only, no Rule ever forms from a
  model judgment); WATSON's `LlmAnalyzer` (model-backed analysis
  with an OpenAI provider — Scribe has no provider and no API
  key, so the deterministic analyzer runs and the LLM path stays
  a socket); the Rust engines (KATIE Rust, TEMPE/N-10T,
  chronos — surveyed, not ported; Python now, Rust later);
  RATTER's HTTP ingest route, dashboard, live stream, approvals
  and alerting (not wired to Scribe — the route's closed event
  whitelist rejects chat observations, and its store is
  in-memory, so Scribe records through the file format and
  RATTER's verify code instead); RATTER's chain is per-session
  natively, per-log-file in Scribe; the envelope signature is
  HMAC with RATTER's own demo secret — a tamper seal, not an
  identity.
- Blocked: live LinkedIn / WhatsApp observation by default
  (platform terms, quoted above — gated, user opt-in only);
  live observation of any feed/post (out of scope — chats only).

## How Darren runs it

Prerequisites: Python 3.12+, Bun (`https://bun.sh` — the RATTER
and WATSON bridges run vendored TypeScript under Bun, no build
step), Node 22+ and Chrome (or any Chromium browser). No
dependencies to install beyond `pytest` for the tests
(`pip install pytest`).

Watson's SDK needs its workspace packages built once (the SDK's
imports resolve to each package's `dist/` entry point):

```bash
cd watson && npm install && npm run build && cd ..
```

Two pre-existing upstream defects in the Watson tree, both
documented in `watson/PROVENANCE.md`: `examples/reference-consumer`
pins `@archetron/watson-protocol: 1.0.0` while the workspace
package is 1.1.0 (move that directory aside for the install,
then move it back), and the source ships committed
`tsconfig.tsbuildinfo` files that make `tsc` skip emitting
(delete them — they are build state, gitignored — then rebuild).

```bash
git clone https://github.com/iamvolshi/scribe.git
cd scribe

# 1. Start Scribe: the bridge + the whole loop, data under data/
python3 -m scribe.run_bridge
#    Bridge: http://127.0.0.1:8765 (loopback only)

# 2. In another terminal, serve the demo chat page:
python3 -m http.server 8000

# 3. In Chrome: chrome://extensions → Developer mode → Load unpacked
#    → pick the extension/ folder. Open http://127.0.0.1:8000/demo/chat.html,
#    click the Scribe Observer icon → Start observing.
#    Messages appear in data/ratter.jsonl and data/k-record.jsonl.

# 4. Check the record:
python3 -c "from scribe.pipeline import ScribePipeline; print(ScribePipeline('data').verify_all())"

# 5. Snapshot fallback (a file you hand in):
python3 -c "
from scribe.pipeline import ScribePipeline
p = ScribePipeline('data')
print(p.file_snapshot('fixtures/sample-whatsapp.txt', 'whatsapp'))
print(p.file_snapshot('fixtures/sample-linkedin.csv', 'linkedin'))
p.shutdown()"
```

Data lands under `data/` (gitignored, never committed):
`peep.sqlite3`, `ratter.jsonl`, `k-record.jsonl`,
`sherlock-case.json`, plus the engine loop's own files under
`data/engines/`.

## Tests

```bash
python3 -m pytest            # 65 passed
cd curator && node --test    # 293 passed, 2 failed (see below)
cd watson && npm test        # 780 passed, 0 failed (115 suites)
cd sherlock && node --test tests/*.test.mjs  # 756 passed, 118 failed (pre-existing, see below)
```

- Python suite (65 tests): PEEP stores observations verbatim with
  no interpretation (now on the real PEEP engine, via the
  adapter); control payloads refused; RATTER tamper-evident
  (edit/delete a line → verification fails) and survives restarts
  (now real v1.0.0 envelopes, verified by RATTER's own code);
  Curator filing dedupes and never rewrites; snapshot parsers on
  fictional fixtures; ERIE retrieves or cannot-answers through
  the real engine and ELLE derives through the real coordinator
  (preference on first sight, repetition on the third turn);
  ROSIE queue round-trips and ARCHEE boots and turns on the
  MockProvider; DEVSnitcher redaction redacts tokens and
  credential-bearing URLs and the observer calls it before
  sending; SHERLOCK case
  bundle appends canonical evidence, dedupes, and lists known
  unknowns; WATSON telling is deterministic prose with claims and
  citations, filed as a derived judgment; the full loop end to
  end, including a real HTTP round-trip through the bridge and a
  restart-and-resume round-trip; the extension gates (manifest
  has no chat-host permissions, gated hosts quoted, content
  script read-only, popup needs explicit acknowledgment).
  PEEP's own suite (run inside the vendored copy): 4,014 passed,
  3 skipped, 2 failed — both failures pre-existing/non-code (see
  above). RATTER's own suite: 24 passed, 0 failed. WATSON's own
  suite: 780 passed, 0 failed (115 suites). SHERLOCK's own model
  suite: 756 passed, 118 failed — pre-existing upstream,
  verified identical in the pristine source clone.
- Curator copy suite (293 passed, 2 failed): the 2 failures are
  `test/stored-links.test.js` checks that read the live record at
  `curator/records/k-record.jsonl` — live data Scribe deliberately
  does not copy. The pristine clone passes 295/295 with its live
  record present. See `curator/PROVENANCE.md`.

**If you ran Scribe v0.1:** start with a fresh data dir. The old
minimal PEEP wrote a different `peep.sqlite3` table shape, and the
adapter does not migrate it; a new data dir is unaffected.

## The ONE thing Darren needs to do himself

**Decide, per platform, whether to flip the gate.** Scribe works
today, with zero risk, on the demo page and on official exports.
For live LinkedIn or WhatsApp observation, the extension will not
do it until Darren reads the quoted terms in the popup and ticks
"I have read the terms above and I accept the risk" for that
site. Nobody else can make that call for him — the account at
risk is his.

## License

GNU Affero General Public License v3 (see `LICENSE`) — Curator's
license, applied to Scribe. `devsnitcher/` stays MIT, as
its own `LICENSE` says.
