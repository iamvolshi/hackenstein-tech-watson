// Scribe Observer — popup. Shows the gates, takes the user's choice.
//
// Nothing here enables a gated host by itself: enabling WhatsApp or
// LinkedIn requires the user to tick "I have read the terms above
// and I accept the risk" — the choice, and the account, are theirs.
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
  for (const [host, gate] of Object.entries(gates.gated)) {
    const div = el("div");
    div.className = "gate";
    const enabled = gates.enabled.includes(host);
    div.appendChild(el("h2", `${gate.platform} — ${host} ${enabled ? "(enabled)" : "(OFF — gated)"}`));
    const quote = el("blockquote", gate.quote);
    div.appendChild(quote);
    const risk = el("p", gate.risk);
    risk.className = "risk";
    div.appendChild(risk);
    if (!enabled) {
      const label = el("label");
      const box_ = document.createElement("input");
      box_.type = "checkbox";
      box_.id = `ack-${host}`;
      label.appendChild(box_);
      label.appendChild(document.createTextNode(" I have read the terms above and I accept the risk."));
      div.appendChild(label);
      const btn = el("button", `Enable ${gate.platform} observation`);
      btn.disabled = true;
      box_.addEventListener("change", () => { btn.disabled = !box_.checked; });
      btn.addEventListener("click", async () => {
        await send("scribe-enable-host", { host });
        refresh();
      });
      div.appendChild(btn);
    } else {
      const btn = el("button", `Disable ${gate.platform} observation`);
      btn.addEventListener("click", async () => {
        await send("scribe-disable-host", { host });
        refresh();
      });
      div.appendChild(btn);
    }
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
