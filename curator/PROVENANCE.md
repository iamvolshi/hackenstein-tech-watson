# Provenance — the Curator copy in this folder

- **Source:** `iamvolshi/curator`, branch `main`, commit
  `aadbc67` ("Docs: name Glimmer as Meta's open-weights 30B model —
  Judge 3 is the open-weights leg"), cloned 2026-11-05.
- **What was copied:** the code — `bin/`, `checks/`, `cli/`,
  `docs/`, `judge/`, `provider/`, `record/`, `test/`, `worker/`,
  `wrapper/`, plus `README.md`, `LICENSE`, `package.json`,
  `Dockerfile`, `firebase.json`, `.env.example`.
- **What was NOT copied:** `demo/` (27 MB of demo assets) and
  `records/` (live record data — never copied anywhere).
  Consequence, measured: `node --test` in this copy passes
  293/295. The 2 failures are the `test/stored-links.test.js`
  checks that read the live record at `records/k-record.jsonl`
  ("the live record holds no delivery to check") — they cannot
  pass without the live record, by design. The pristine clone
  passes 295/295 with its live record present.
  Nothing in this copy has been edited: it is Curator as it stood
  at `aadbc67`. Scribe writes K-record files in Curator's format
  (see `scribe/curator_file.py`); it does not modify this copy.
- **The original is untouched:** the frozen Curator repo still
  stands on its own. This copy is Scribe's local Curator — the
  "Curator files it" leg of the loop, running here, not somewhere
  else.
- **License:** GNU Affero General Public License v3 (see LICENSE).
  The top-level `LICENSE` in this repo is the same file.
