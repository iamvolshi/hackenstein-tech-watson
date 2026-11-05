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
Curator files it — the observation lands in a K-record file in
Curator's format: append-only, hash deduped, never rewritten.
The fact is filed verbatim; anything derived (an appointment, an
invitation, a commitment) is filed as a judgment, labelled derived,
never as a fact. (scribe/curator_file.py + curator/)
```

## What Scribe can see — and what it cannot

**It can see, live:** any chat you have open in your browser, once
you turn observation on for that site. The mechanism is the Scribe
Observer extension (`extension/`): a user-installed Chrome MV3
extension, in the DEVSnitcher pattern (see `vendor/devsnitcher/`) —
it reads what is on screen in the tab you are looking at, sends it
to the Scribe bridge on `http://127.0.0.1:8765`, and never clicks,
types, sends, or changes the page. You can pause or stop it any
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
| `peep/` | PEEP — observation engine: `ChatEvent`, SQLite append-only EventStore, localhost bridge | **Built in Scribe** (no original exists to copy — see below) |
| `ratter/` | RATTER — independent record: hash-chained append-only JSONL, verify, survives restarts | **Built in Scribe** (no original exists to copy) |
| `scribe/` | The loop: pipeline, ARCHE boot, derive, snapshot parsers, Curator filing | **Built in Scribe** |
| `scribe/engines/` | TEMPE, KATIE (+KID), ERIE, ELLE, ARCHE loop | Copied verbatim from `iamvolshi/bots` (`~/workspace/bots/bot/engines/`) |
| `curator/` | Curator — the K-record app | Copy of `iamvolshi/curator` @ `aadbc67` (code only; no `demo/`, no live `records/`) |
| `vendor/devsnitcher/` | DEVSnitcher — the proven MV3 extension pattern | Copy of `ArchePersona/devsnitcher` @ `9b12f57` (reference only) |
| `extension/` | Scribe Observer — MV3 extension, gates, adapters | **Built in Scribe**, on DEVSnitcher's pattern |
| `demo/chat.html` | Fictional demo chat | **Built in Scribe** |
| `fixtures/` | Fictional WhatsApp `.txt` + LinkedIn `.csv` exports | **Built in Scribe** |

**A correction to the survey, stated plainly:** the survey said
real PEEP code lives in `ArchePersona/peep` (62 files, 4,015
tests) and real RATTER in `ArchePersona/ratter` (TypeScript,
in-memory store). Neither repo exists — checked 2026-11-05 via
the GitHub API, as both `ArchePersona` and `iamvolshi`. What
exists: `iamvolshi/PEEP`, `iamvolshi/RATTER` and
`iamvolshi/DEVSnitcher` are all empty shells (zero commits),
and `ArchePersona/devsnitcher` is the only real code of the
three (88/88 tests). So PEEP and RATTER in Scribe are first
real implementations, built here, in the shape the project
always described. RATTER is durable from the start — the
in-memory store the survey described would not have been a
record at all.

**What is real vs socket vs blocked:**

- Real: PEEP observation + store + bridge; RATTER hash-chained
  log + verify; Curator-format filing + dedupe; snapshot parsers;
  TEMPE (Python port), KATIE (Python port, KID + hash chain +
  exit-append), ERIE (minimal port, deterministic retrieval +
  cannot-answer), ELLE (minimal port, `derive()` implemented),
  ARCHE boot (`EngineLoop.boot` + resume + exit-append);
  the extension's observation mechanism, proven on the demo page.
- Socket: ELLE's CognitiveProvider judgment step (no model
  wired — deterministic rules only, no Rule ever forms from a
  model judgment); the Rust engines (KATIE Rust, TEMPE/N-10T,
  chronos — surveyed, not ported; Python now, Rust later).
- Blocked: live LinkedIn / WhatsApp observation by default
  (platform terms, quoted above — gated, user opt-in only);
  live observation of any feed/post (out of scope — chats only).

## How Darren runs it

Prerequisites: Python 3.12+ and Chrome (or any Chromium browser).
No dependencies to install beyond `pytest` for the tests
(`pip install pytest`).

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
`peep.sqlite3`, `ratter.jsonl`, `k-record.jsonl`, plus the engine
loop's own files under `data/engines/`.

## Tests

```bash
python3 -m pytest            # 39 passed
cd curator && node --test    # 293 passed, 2 failed (see below)
```

- Python suite (39 tests): PEEP stores observations verbatim with
  no interpretation; control payloads refused; RATTER tamper-evident
  (edit/delete a line → verification fails) and survives restarts;
  Curator filing dedupes and never rewrites; snapshot parsers on
  fictional fixtures; derive is deterministic; the full loop end to
  end, including a real HTTP round-trip through the bridge; the
  extension gates (manifest has no chat-host permissions, gated
  hosts quoted, content script read-only, popup needs explicit
  acknowledgment).
- Curator copy suite (293 passed, 2 failed): the 2 failures are
  `test/stored-links.test.js` checks that read the live record at
  `curator/records/k-record.jsonl` — live data Scribe deliberately
  does not copy. The pristine clone passes 295/295 with its live
  record present. See `curator/PROVENANCE.md`.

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
license, applied to Scribe. `vendor/devsnitcher/` stays MIT, as
its own `LICENSE` says.
