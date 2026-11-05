const admin = require("firebase-admin");
if (!admin.apps.length) admin.initializeApp();

async function main() {
  const bucket = admin.storage().bucket("sherlock-xprize.firebasestorage.app");
  const filePath = "users/EiFeMJFG8YR5BwqvxzQYXQ94lXo1/projects/project_sherlock_live/sources/1783742502157-ChatGPT_chat.zip/1783742502157_ChatGPT_chat.zip";

  const tmpDir = require("os").tmpdir();
  const tmpZip = require("path").join(tmpDir, "chat_export.zip");
  const fs = require("fs");

  await bucket.file(filePath).download({ destination: tmpZip });
  console.log("Downloaded ZIP, size:", fs.statSync(tmpZip).size);

  // Use PowerShell script to extract conversations.json from the ZIP
  const { execSync } = require("child_process");
  const psScriptPath = require("path").join(__dirname, "inspect_conversations.ps1");

  try {
    const psResult = execSync(
      `powershell -NoProfile -ExecutionPolicy Bypass -File "${psScriptPath}" -zipPath "${tmpZip}" -outDir "${tmpDir}"`,
      { encoding: "utf8", maxBuffer: 50 * 1024 * 1024, timeout: 60000 }
    );
    console.log("PS output:", psResult.trim());
  } catch (e) {
    console.error("PS error:", e.message);
    console.error("Stdout:", e.stdout?.toString().trim());
    console.error("Stderr:", e.stderr?.toString().trim());
    fs.unlinkSync(tmpZip);
    return;
  }

  // Read the extracted JSON
  const tmpOut = require("path").join(tmpDir, "conversations.json");
  if (!fs.existsSync(tmpOut)) {
    console.error("Failed to extract conversations.json");
    fs.unlinkSync(tmpZip);
    return;
  }
  const content = fs.readFileSync(tmpOut, "utf-8").replace(/^\uFEFF/, "");
  const convs = JSON.parse(content);
  console.log("\nconversations length:", convs.length);

  // Fix: build children arrays from parent references, then traverse
  for (const c of convs) {
    const t = (c.title || "").toLowerCase();
    if (!t.includes("brunel") && !t.includes("memory")) continue;

    console.log("\n=== Conversation:", c.title, "===");
    console.log("mapping keys count:", Object.keys(c.mapping).length);

    // Fix: normalize children arrays
    for (const [nodeId, node] of Object.entries(c.mapping)) {
      if (!Array.isArray(node.children)) node.children = [];
      if (node.parent && c.mapping[node.parent]) {
        const parent = c.mapping[node.parent];
        if (!Array.isArray(parent.children)) parent.children = [];
        if (!parent.children.includes(nodeId) && !parent.children.some((x) => typeof x === 'object' && x.id === nodeId)) {
          parent.children.push(nodeId);
        }
      }
    }

    // Find root node
    const roots = Object.entries(c.mapping).filter(([, n]) => n.parent === null);
    console.log("  root nodes:", roots.length);

    // DFS traversal (same logic as worker.js but with fixed children)
    const messages = [];
    const visited = new Set();
    const stack = roots.length > 0 ? [roots[0][0]] : [];

    while (stack.length > 0 && messages.length < 200) {
      const nodeId = stack.pop();
      if (visited.has(nodeId)) continue;
      visited.add(nodeId);
      const node = c.mapping[nodeId];
      if (!node) continue;
      if (node.message && node.message.author && node.message.content) {
        const role = node.message.author.role;
        const parts = node.message.content.parts;
        const content = Array.isArray(parts) ? parts.join(" ") : (typeof parts === "string" ? parts : "");
        const timestamp = node.message.create_time;
        if (role && content.trim()) {
          messages.push({ role, content: content.trim().slice(0, 200), timestamp });
        }
      }
      if (Array.isArray(node.children)) {
        for (let ci = node.children.length - 1; ci >= 0; ci--) {
          if (!visited.has(node.children[ci])) stack.push(node.children[ci]);
        }
      }
    }

    console.log("  messages extracted:", messages.length);
    if (messages.length > 0) {
      messages.slice(0, 6).forEach((m, i) => console.log("    [" + i + "] " + m.role + ": " + m.content.slice(0, 120)));
    }

    // Check for "BRUNEL memory" or "memory" in message content
    for (const m of messages) {
      const lower = m.content.toLowerCase();
      if (lower.includes("brunel") && lower.includes("memory")) {
        console.log("  *** FOUND 'brunel memory' in:", JSON.stringify(m.content.slice(0, 300)));
      }
    }
  }

  fs.unlinkSync(tmpOut);
  fs.unlinkSync(tmpZip);
  console.log("\nDone.");
}

main().catch((e) => {
  console.error("Fatal:", e);
  try { fs.unlinkSync(require("path").join(require("os").tmpdir(), "chat_export.zip")); } catch {}
});
