# Scribe Observer — the browser extension

PEEP's eyes, on your computer. It watches the chat you have open
and sends what is on screen — sender, text, time — to the Scribe
bridge on `http://127.0.0.1:8765`. Read-only: it never clicks,
types, sends, or changes the page. It reads no cookies, no
localStorage, no passwords. You can stop it any time from the popup;
stopping deletes nothing already recorded.

## Install (load unpacked, 2 minutes)

1. Open Chrome (or any Chromium browser) and go to
   `chrome://extensions`.
2. Turn on **Developer mode** (top right).
3. **Load unpacked** and pick this `extension/` folder.
4. Start Scribe first (see the main README): `python3 -m scribe.run_bridge`
   — the popup shows "Bridge: DOWN" until it is running.
5. Open the demo chat at `http://127.0.0.1:8000/demo/chat.html`
   and click **Start observing** in the popup. Messages appear in
   `data/ratter.jsonl` and `data/k-record.jsonl`.

## Where it may look (the gates)

- **Demo page (localhost):** always allowed. It is Scribe's own
  page, with fictional chat.
- **Any other site:** off until you turn it on, per site.
- **WhatsApp Web (`web.whatsapp.com`) and LinkedIn
  (`linkedin.com`): GATED.** The adapters exist, but observation
  stays off until you read the platform's own terms in the popup
  and tick "I have read the terms above and I accept the risk."

Why gated — LinkedIn User Agreement §8.2 (effective 3 Nov 2025):

> "Develop, support or use software, devices, scripts, robots or
> any other means or processes (such as crawlers, browser plugins
> and add-ons or any other technology) to scrape or copy the
> Services, including profiles and other data from the Services."

LinkedIn's help page adds that members using such tools "risk
having their accounts restricted or shut down."

WhatsApp's Terms ("Harm To WhatsApp Or Our Users") prohibit
copying its services "through automated or other means ... in
impermissible or unauthorized manners", and its FAQ warns that
automated extraction of information "violates our Terms of
Service" and "may cause your account to be banned."

The lawful route that works today for both is the platform's own
export, handed to Scribe as a file — see `scribe/snapshot.py` and
the main README. This is not legal advice; it is the text of the
agreements. The gates live in `gates.js` — if a platform's terms
change, that file is where the gate changes.

## Two ways to capture

- **Passive observation:** Start observing; new messages are sent
  to the bridge as they arrive, while you are present in the tab.
- **SNITCH:** click "SNITCH — capture this chat now" to capture
  what is on screen right now. This is the DEVSnitcher pattern
  (user-triggered, user-present) — see `devsnitcher/`, the proven
  extension this observer is built on. Since v0.4 DEVSnitcher is
  live, not just a pattern: its real `redaction/` code runs in the
  observer (bundled by `build-redaction.sh` into
  `content/devsnitcher-redaction.js`), so tokens and
  credential-bearing URLs become `[REDACTED]` before the text
  leaves the page. An append-only record must never become a
  secret store.

## If the bridge is down

Observations are dropped, not queued. Scribe never invents a
backfill: start the bridge, and the messages you are looking at
are still on screen — press SNITCH to capture them.
