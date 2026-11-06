// Scribe Observer — popup. Shows the hosts, takes the user's choice.
//
// Each known host is a plain on/off switch: the user chooses where
// PEEP may look. No terms quote, no acknowledgment checkbox, no
// risk blessing — that framing was struck (Darren, 2026-11-05).
// PEEP looks into the browser; it reads what is already there.
function send(type, data) {
  return new Promise((resolve) => {
    chrome.runtime.sendMessage({ type, ...(data || {}) }, (r) => resolve(r || {}));
  });
}

function el(tag, text) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  return n;
}

async function refresh() {
  const health = await send("scribe-bridge-health");
  const bridge = document.getElementById("bridge");
  bridge.textContent = health.up ? "up (Scribe running)" : "DOWN — start Scribe first: python3 -m scribe.run_bridge";
  bridge.className = health.up ? "ok" : "down";

  const gates = await send("scribe-gates");
  const toggle = document.getElementById("toggle");
  toggle.textContent = gates.observing ? "Observing — click to pause" : "Start observing";

  const box = document.getElementById("gates");
  box.innerHTML = "";
  for (const [host, gate] of Object.entries(gates.known)) {
    const div = el("div");
    div.className = "gate";
    const enabled = gates.enabled.includes(host);
    div.appendChild(el("h2", `${gate.platform} — ${host} ${enabled ? "(enabled)" : "(off)"}`));
    const btn = el("button", enabled ? `Disable ${gate.platform} observation` : `Enable ${gate.platform} observation`);
    btn.addEventListener("click", async () => {
      await send(enabled ? "scribe-disable-host" : "scribe-enable-host", { host });
      refresh();
    });
    div.appendChild(btn);
    box.appendChild(div);
  }
}

document.getElementById("toggle").addEventListener("click", async () => {
  const gates = await send("scribe-gates");
  await send("scribe-set-observing", { on: !gates.observing });
  refresh();
});
document.getElementById("stop").addEventListener("click", async () => {
  await send("scribe-set-observing", { on: false });
  refresh();
});
document.getElementById("snitch").addEventListener("click", async () => {
  await send("scribe-snitch");
});

refresh();
