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
- **Any other site:** off until you turn it on, per site, in the
  popup — a plain switch. WhatsApp Web (`web.whatsapp.com`) and
  LinkedIn (`linkedin.com`) are the hosts the extension knows how
  to observe; they stay off until you switch them on.

PEEP looks into the browser: it reads what is already there — what
you typed into the boxes, and the replies arriving on the event bus
on the way back. Nothing leaves the machine. That is not scraping,
and it is not automated copying from a server. The old per-site
"observation acknowledgment" quoting platform terms and blessing a
ban risk was the wrong framing and is struck (Darren, 2026-11-05);
it is not in the popup, the gates, or anywhere else.

The lawful route that works for any platform is still its own
export, handed to Scribe as a file — see `scribe/snapshot.py` and
the main README. The gates live in `gates.js`.

## Three ways to capture

- **Typed input (capture "typed"):** the primary capture for
  outbound messages. When you send what you typed (Enter,
  send button, form submit), the text is read out of the
  composer box at that moment.
- **Event bus (capture "bus"):** replies arriving on the page's
  fetch / XHR / WebSocket responses. A MAIN-world hook
  (`content/page-bus.js`) sees the response payloads and
  forwards chat-shaped messages to the observer; the DOM scan
  stays as the fallback, and a reply seen by both files once.
- **Message list (capture "dom"):** the fallback. New rows on
  screen are sent to the bridge as they arrive, while you are
  present in the tab.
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
