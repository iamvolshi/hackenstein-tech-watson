/**
 * Recover conversation message content from the source ZIP.
 *
 * Run from functions/ directory:
 *   node migrateConversationContent.js
 *
 * Steps:
 *   1. Download the source ZIP from Firebase Storage
 *   2. Extract conversations.json (handles split files)
 *   3. Re-extract messages using the fixed extractMessagesFromMapping
 *   4. Update scanResults.extractedContent with full message text
 *   5. Update artifact documents with correct preview/charCount/messageCount
 */

const admin = require("firebase-admin");
const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const path = require("path");
const os = require("os");
const fs = require("fs");
const { execSync } = require("child_process");

if (!admin.apps.length) admin.initializeApp();
const db = getFirestore();

const UID = "EiFeMJFG8YR5BwqvxzQYXQ94lXo1";
const PROJECT = "project_sherlock_live";
const SOURCE_ID = "1783742502157-ChatGPT_chat.zip";
const BUCKET_NAME = "sherlock-xprize.firebasestorage.app";
const STORAGE_PATH = `users/${UID}/projects/${PROJECT}/sources/${SOURCE_ID}/1783742502157_ChatGPT_chat.zip`;
const MAX_MESSAGES = 200;
const MAX_EXTRACTED_CHARS = 10_000_000;
const FIRESTORE_DOC_LIMIT = 1_048_576;

/* ── Replicate worker.js extraction logic with fix ── */

function extractMessagesFromMapping(mapping, maxMessages) {
  if (!mapping || typeof mapping !== "object") return [];
  for (const [nodeId, node] of Object.entries(mapping)) {
    if (!Array.isArray(node.children)) node.children = [];
    if (node.parent && mapping[node.parent]) {
      const parent = mapping[node.parent];
      if (!Array.isArray(parent.children)) parent.children = [];
      if (!parent.children.includes(nodeId)) parent.children.push(nodeId);
    }
  }
  const rootEntry = Object.entries(mapping).find(([, node]) => node.parent === null);
  if (!rootEntry) return [];
  const messages = [];
  const visited = new Set();
  const stack = [rootEntry[0]];
  while (stack.length > 0 && messages.length < maxMessages) {
    const nodeId = stack.pop();
    if (visited.has(nodeId)) continue;
    visited.add(nodeId);
    const node = mapping[nodeId];
    if (!node) continue;
    if (node.message && node.message.author && node.message.content) {
      const role = node.message.author.role;
      const parts = node.message.content.parts;
      const content = Array.isArray(parts) ? parts.join(" ") : (typeof parts === "string" ? parts : "");
      const timestamp = node.message.create_time;
      if (role && content.trim()) {
        messages.push({ role, content: content.trim(), timestamp: node.message.create_time });
      }
    }
    if (Array.isArray(node.children)) {
      for (let i = node.children.length - 1; i >= 0; i--) {
        if (!visited.has(node.children[i])) stack.push(node.children[i]);
      }
    }
  }
  return messages;
}

function truncatePreview(text, maxLen) {
  if (!text) return "";
  if (text.length <= maxLen) return text;
  return text.slice(0, maxLen) + "...";
}

/* ── Main ── */

async function main() {
  // 1. Download ZIP
  const tmpZip = path.join(os.tmpdir(), "chat_export_migrate.zip");
  const tmpDir = os.tmpdir();
  console.log("Downloading ZIP from Firebase Storage...");
  const bucket = admin.storage().bucket(BUCKET_NAME);
  await bucket.file(STORAGE_PATH).download({ destination: tmpZip });
  console.log(`Downloaded ${fs.statSync(tmpZip).size} bytes`);

  // 2. Extract conversations.json via PowerShell
  const psScriptPath = path.join(__dirname, "inspect_conversations.ps1");
  console.log("Extracting conversations.json from ZIP...");
  execSync(
    `powershell -NoProfile -ExecutionPolicy Bypass -File "${psScriptPath}" -zipPath "${tmpZip}" -outDir "${tmpDir}"`,
    { encoding: "utf8", maxBuffer: 50 * 1024 * 1024, timeout: 60000 }
  );
  fs.unlinkSync(tmpZip);

  const convJsonPath = path.join(tmpDir, "conversations.json");
  if (!fs.existsSync(convJsonPath)) {
    console.error("Failed to extract conversations.json");
    return;
  }

  const raw = fs.readFileSync(convJsonPath, "utf-8").replace(/^\uFEFF/, "");
  const conversations = JSON.parse(raw);
  console.log(`Loaded ${conversations.length} conversations`);

  // 3. Re-extract and build content + artifact updates
  const contentParts = [];
  let totalChars = 0;
  const artifactUpdates = [];
  for (let i = 0; i < conversations.length; i++) {
    const conv = conversations[i];
    if (!conv || typeof conv !== "object") continue;

    const title = (conv.title || "Untitled").substring(0, 200);
    const messages = extractMessagesFromMapping(conv.mapping, MAX_MESSAGES);

    // Build full text for scanResults (may truncate at max)
    let convText = `=== Conversation: "${title}" ===\nStarted: ${new Date((conv.create_time || 0) * 1000).toISOString()}\n\n`;
    for (const msg of messages) {
      const roleLabel = msg.role === "user" ? "User" : "Assistant";
      convText += `${roleLabel}: ${(msg.content || "").substring(0, 5000)}\n\n`;
    }

    if (totalChars + convText.length > MAX_EXTRACTED_CHARS) {
      const remaining = MAX_EXTRACTED_CHARS - totalChars;
      if (remaining > 0) contentParts.push(convText.substring(0, remaining));
      break;
    }
    contentParts.push(convText);
    totalChars += convText.length;

    // Build artifact preview + searchable content
    const messageTexts = messages.map((m) => `${m.role}: ${m.content}`).join("\n\n");
    const charCount = messageTexts.length;
    const messageCount = messages.length;
    const preview = truncatePreview(messages.length > 0 ? `User: ${messages[0].content}` : messageTexts, 500);
    const searchableContent = messageTexts.slice(0, 3000);

    artifactUpdates.push({
      conversationIndex: i,
      artifactId: `${SOURCE_ID}_conversation_${i}`,
      charCount,
      messageCount,
      preview,
      searchableContent,
      title
    });
  }

  const extractedContent = contentParts.join("\n---\n\n");
  console.log(`\nRebuilt extractedContent: ${extractedContent.length} chars`);
  console.log(`Artifacts to update: ${artifactUpdates.length}`);

  // 4. Update scanResults with truncated content (keep under 1MB document limit)
  if (Buffer.byteLength(extractedContent, "utf-8") > FIRESTORE_DOC_LIMIT - 10240) {
    console.log("Skipping scanResults update; content too large for Firestore document.");
    console.log("Search will use artifact searchableContent fields instead.");
  } else {
    const scanRef = db.collection("users").doc(UID)
      .collection("projects").doc(PROJECT)
      .collection("scanResults").doc(SOURCE_ID);
    const scanData = (await scanRef.get()).data() || {};
    await scanRef.set({
      ...scanData,
      extractedContent,
      rawMetadata: {
        ...(scanData.rawMetadata || {}),
        charCount: extractedContent.length,
        lineCount: extractedContent.split("\n").length,
        wordCount: extractedContent.split(/\s+/).filter(Boolean).length,
        summary: `Extracted ${extractedContent.length.toLocaleString()} characters.`
      },
      processedAt: FieldValue.serverTimestamp()
    }, { merge: true });
    console.log("ScanResults document updated.");
  }

  // 5. Update artifact documents in batches
  const artifactsRef = db.collection("users").doc(UID)
    .collection("projects").doc(PROJECT)
    .collection("artifacts");

  let updated = 0;
  for (let i = 0; i < artifactUpdates.length; i += 500) {
    const batch = db.batch();
    const slice = artifactUpdates.slice(i, i + 500);
    for (const update of slice) {
      const ref = artifactsRef.doc(update.artifactId);
      batch.set(ref, {
        charCount: update.charCount,
        messageCount: update.messageCount,
        preview: update.preview,
        searchableContent: update.searchableContent
      }, { merge: true });
    }
    await batch.commit();
    updated += slice.length;
    console.log(`  Updated ${updated}/${artifactUpdates.length} artifacts`);
  }

  // 6. Report
  console.log(`\n=== Migration Complete ===`);
  console.log(`Conversations processed: ${artifactUpdates.length}`);
  console.log(`Total content chars: ${extractedContent.length}`);
  console.log(`Artifacts updated: ${updated}`);

  // Summary
  const withContent = artifactUpdates.filter((a) => a.charCount > 0).length;
  const withoutContent = artifactUpdates.filter((a) => a.charCount === 0).length;
  console.log(`Artifacts WITH content: ${withContent}`);
  console.log(`Artifacts WITHOUT content: ${withoutContent}`);

  if (withContent > 0) {
    const top = artifactUpdates.filter((a) => a.charCount > 0).sort((a, b) => b.messageCount - a.messageCount);
    console.log(`\nTop 5 conversations by message count:`);
    top.slice(0, 5).forEach((a) => {
      console.log(`  ${a.title}: ${a.messageCount} msgs, ${a.charCount} chars`);
    });
  }

  fs.unlinkSync(convJsonPath);
}

main().catch((e) => {
  console.error("Fatal:", e.message, e.stack);
  process.exit(1);
});
