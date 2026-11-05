import { copyFile, mkdir, readFile, readdir, unlink } from "node:fs/promises";
import path from "node:path";
import process from "node:process";

const root = path.resolve(import.meta.dirname, "..");
const checkOnly = process.argv.includes("--check");
const clean = process.argv.includes("--clean");

const mappings = [
  ["src/index.html", "public/app.html"],
  ["src/styles.css", "public/styles.css"]
];

async function collectSourceFiles(directory, relative = "") {
  const entries = await readdir(path.join(directory, relative), { withFileTypes: true });
  for (const entry of entries) {
    const child = path.join(relative, entry.name);
    if (entry.isDirectory()) {
      await collectSourceFiles(directory, child);
    } else if (
      entry.isFile()
      && (entry.name.endsWith(".js") || entry.name.endsWith(".css"))
      && entry.name !== "firebaseConfig.local.js"
      && child !== "styles.css"
    ) {
      const portable = child.replaceAll(path.sep, "/");
      const destination = portable.startsWith("styles/")
        ? `public/${portable}`
        : `public/src/${portable}`;
      mappings.push([`src/${portable}`, destination]);
    }
  }
}

await collectSourceFiles(path.join(root, "src"));

const mismatches = [];

for (const [sourceName, destinationName] of mappings) {
  const sourcePath = path.join(root, sourceName);
  const destinationPath = path.join(root, destinationName);
  const source = await readFile(sourcePath);

  if (checkOnly) {
    let destination;
    try {
      destination = await readFile(destinationPath);
    } catch {
      mismatches.push(`${destinationName} is missing`);
      continue;
    }
    if (!source.equals(destination)) {
      mismatches.push(`${destinationName} differs from ${sourceName}`);
    }
    continue;
  }

  await mkdir(path.dirname(destinationPath), { recursive: true });
  await copyFile(sourcePath, destinationPath);
  console.log(`${sourceName} -> ${destinationName}`);
}

if (mismatches.length) {
  console.error("Frontend mirror verification failed:");
  for (const mismatch of mismatches) console.error(`- ${mismatch}`);
  process.exitCode = 1;
} else if (checkOnly) {
  console.log(`Frontend mirror verification passed (${mappings.length} files).`);
}

/* ─── Clean stale files from public/ ─── */
const STALE_PATTERNS = [
  "index.backup.html",
  "src/index.html",
  "test-production.mjs"
];

if (clean && !checkOnly) {
  const publicDir = path.join(root, "public");
  for (const stale of STALE_PATTERNS) {
    const stalePath = path.join(publicDir, stale);
    try {
      await unlink(stalePath);
      console.log(`Removed stale: ${stale}`);
    } catch {
    }
  }
}

/* ─── Hard assertion checks on generated app.html ─── */
const deployHtml = path.join(root, "public/app.html");
const deployContent = await readFile(deployHtml, "utf8");

const assertions = [
  { mustContain: false, text: "Technical Activity", failMsg: "contains legacy 'Technical Activity'" },
  { mustContain: false, text: "operations-rail", failMsg: "contains legacy 'operations-rail'" },
  { mustContain: true,  text: "workspace-ingestion", failMsg: "missing required 'workspace-ingestion'" },
  { mustContain: true,  text: "chronos-persistent-root", failMsg: "missing required 'chronos-persistent-root'" }
];

const failures = [];
for (const { mustContain, text, failMsg } of assertions) {
  const found = deployContent.includes(text);
  if (mustContain && !found) failures.push(failMsg);
  if (!mustContain && found) failures.push(failMsg);
}

if (failures.length) {
  console.error("Deployment assertion failed on public/app.html:");
  for (const f of failures) console.error(`- ${f}`);
  process.exitCode = 1;
} else {
    console.log("Deployment assertions passed (app.html: workspace-ingestion, chronos-persistent-root present; Technical Activity, operations-rail absent).");
}
