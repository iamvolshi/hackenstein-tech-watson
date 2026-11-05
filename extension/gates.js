// Scribe Observer — site gates.
//
// This is the file that decides where PEEP may look. The rule:
//
// - The bundled demo page (localhost) is always allowed: it is
//   Scribe's own page, fictional chat, zero platform risk.
// - Every other host is OFF until the user turns it on, per site,
//   in the popup.
// - web.whatsapp.com and linkedin.com are GATED: the extension
//   knows how to observe them, but it will not do so until the
//   user has read the platform's own words (quoted below) and
//   deliberately switched that site on. The account at risk is the
//   user's, so the choice is the user's — never silent, never
//   default.
//
// LinkedIn User Agreement §8.2 (effective 3 November 2025):
//   "Develop, support or use software, devices, scripts, robots or
//   any other means or processes (such as crawlers, browser plugins
//   and add-ons or any other technology) to scrape or copy the
//   Services, including profiles and other data from the Services."
// LinkedIn's help page adds that it does not permit "browser
// plug-ins, or browser extensions that scrape, modify the
// appearance of, or automate activity on LinkedIn's website", and
// that members using such tools "risk having their accounts
// restricted or shut down."
// Source: https://www.linkedin.com/legal/user-agreement
//
// WhatsApp Terms of Service ("Harm To WhatsApp Or Our Users"):
//   "You must not (or assist others to) directly, indirectly,
//   through automated or other means access, use, copy, adapt,
//   modify, prepare derivative works based upon, distribute ...
//   our Services in impermissible or unauthorized manners."
// WhatsApp's own FAQ: "Avoid any automated extraction of
// information from WhatsApp for any unpermitted purposes" —
// "Using WhatsApp in any of the ways listed below may cause your
// account to be banned."
// Source: https://www.whatsapp.com/legal/terms-of-service
//         https://faq.whatsapp.com/361005896189245/
//
// Neither platform offers a sanctioned live route for personal
// chats (no personal WhatsApp API; LinkedIn Messages API is
// approved-partners-only with no application process). The lawful
// route that works today for both is the platform's own export,
// handed to Scribe as a file — see scribe/snapshot.py.
//
// This is not legal advice. It is the text of the agreements.
// If a platform's terms change, this file is where the gate changes.

export const BRIDGE_URL = "http://127.0.0.1:8765";

// Hosts Scribe may observe without any further question: its own demo.
export const ALWAYS_ALLOWED = ["127.0.0.1", "localhost"];

// Hosts that are built in but gated: adapter code exists, observation
// is OFF until the user enables the host after reading the quote.
export const GATED_HOSTS = {
  "web.whatsapp.com": {
    platform: "WhatsApp",
    quote:
      "WhatsApp ToS: you must not \"through automated or other means " +
      "access, use, copy ... our Services in impermissible or " +
      "unauthorized manners\" — and its FAQ warns automated extraction " +
      "of information \"violates our Terms of Service\" and \"may cause " +
      "your account to be banned\".",
    risk: "Account ban risk. The lawful route is WhatsApp's own export (Settings > Chats > Export chat), handed to Scribe as a file.",
  },
  "www.linkedin.com": {
    platform: "LinkedIn",
    quote:
      "LinkedIn User Agreement §8.2: you will not \"Develop, support or " +
      "use software, devices, scripts, robots or any other means or " +
      "processes (such as crawlers, browser plugins and add-ons or any " +
      "other technology) to scrape or copy the Services, including " +
      "profiles and other data from the Services.\" LinkedIn's help " +
      "page: members using such tools \"risk having their accounts " +
      "restricted or shut down\".",
    risk: "Account restriction / shutdown risk. The lawful route is LinkedIn's own \"Download your data\" export, handed to Scribe as a file.",
  },
  "linkedin.com": {
    platform: "LinkedIn",
    quote:
      "LinkedIn User Agreement §8.2: you will not \"Develop, support or " +
      "use software, devices, scripts, robots or any other means or " +
      "processes (such as crawlers, browser plugins and add-ons or any " +
      "other technology) to scrape or copy the Services, including " +
      "profiles and other data from the Services.\"",
    risk: "Account restriction / shutdown risk. The lawful route is LinkedIn's own \"Download your data\" export, handed to Scribe as a file.",
  },
};

export function gateFor(host) {
  if (ALWAYS_ALLOWED.includes(host)) return { status: "allowed", host };
  if (GATED_HOSTS[host]) return { status: "gated", host, ...GATED_HOSTS[host] };
  return { status: "unknown", host };
}
