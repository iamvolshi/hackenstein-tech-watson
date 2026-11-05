import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = path.resolve(import.meta.dirname, "..");
const read = (...parts) => fs.readFileSync(path.join(root, ...parts), "utf8");

test("Chronograph presents narrative project, type, confidence, and evidence metadata", () => {
  const source = read("src", "dashboardSync.js");
  assert.match(source, /data\.project \? `Project/);
  assert.match(source, /data\.eventType/);
  assert.match(source, /Evidence state/);
  assert.match(source, /supporting evidence item/);
});

test("Chronograph narrative events open their original supporting artifact", () => {
  const source = read("src", "dashboardSync.js");
  const cards = read("src", "dashboard", "cards.js");
  assert.match(cards, /data-open-evidence-id/);
  assert.match(source, /data-open-evidence-id/);
  assert.match(source, /view-vaults/);
});
