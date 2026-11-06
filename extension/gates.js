// Scribe Observer — site gates.
//
// This is the file that decides where PEEP may look. The rule,
// corrected 2026-11-05 (Darren):
//
//   PEEP looks into the browser. It reads what is already there —
//   what the user typed into the boxes, and the replies arriving
//   on the event bus on the way back. Nothing leaves the machine:
//   the observation goes to the Scribe bridge on localhost, and
//   nowhere else. Read-only: the extension never clicks, types,
//   sends, or changes the page. That is not scraping, and it is
//   not automated copying from a server — it is looking at what
//   is on the user's own screen, in the user's own browser.
//
//   The old framing — a per-site "observation acknowledgment"
//   quoting platform terms and blessing a ban risk — was the
//   wrong framing and is struck. It is not reintroduced here,
//   in the popup, or anywhere else.
//
// What remains is a plain per-host on/off toggle, because the
// choice of where to observe is still the user's:
//
// - The bundled demo page (localhost) is always allowed: it is
//   Scribe's own page, fictional chat, zero platform risk.
// - Every other host is OFF until the user turns it on, per site,
//   in the popup. web.whatsapp.com and linkedin.com are the
//   hosts the extension knows how to observe; they stay off
//   until the user switches them on. No checkbox, no terms
//   quote, no risk blessing — just the switch.
//
// The protective pins stay: the manifest requests no chat-host
// permissions (no content script runs on any chat host unless
// the user enables it here), and the extension holds no
// webRequest / cookies / history / debugger permissions. The
// lawful route that works for any platform is still its own
// export, handed to Scribe as a file — see scribe/snapshot.py.

export const BRIDGE_URL = "http://127.0.0.1:8765";

// Hosts Scribe may observe without any further question: its own demo.
export const ALWAYS_ALLOWED = ["127.0.0.1", "localhost"];

// Hosts the extension knows how to observe, OFF until the user
// switches one on in the popup. A plain toggle — no terms quote,
// no acknowledgment, no risk blessing.
export const KNOWN_HOSTS = {
  "web.whatsapp.com": {
    platform: "WhatsApp",
  },
  "www.linkedin.com": {
    platform: "LinkedIn",
  },
  "linkedin.com": {
    platform: "LinkedIn",
  },
};

export function gateFor(host) {
  if (ALWAYS_ALLOWED.includes(host)) return { status: "allowed", host };
  if (KNOWN_HOSTS[host]) return { status: "known", host, ...KNOWN_HOSTS[host] };
  return { status: "unknown", host };
}
