import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import {
  EVIDENCE_ASSOCIATION_SPECIALIST_ID,
  normalizeSpecialistId,
  specialistIdentity
} from "../src/specialistIdentity.js";

const root = path.resolve(import.meta.dirname, "..");

test("historical Agent 47 assignments render through the Wiggins identity", () => {
  assert.equal(normalizeSpecialistId("Agent 47"), EVIDENCE_ASSOCIATION_SPECIALIST_ID);
  assert.deepEqual(
    specialistIdentity("47"),
    specialistIdentity(EVIDENCE_ASSOCIATION_SPECIALIST_ID)
  );
  assert.equal(specialistIdentity("agent_47").displayName, "Wiggins");
});

test("Investigation Plan includes the approved Wiggins identity and activity labels", () => {
  const source = fs.readFileSync(path.join(root, "src", "investigationDrawer.js"), "utf8");
  const identity = fs.readFileSync(path.join(root, "src", "specialistIdentity.js"), "utf8");

  assert.match(identity, /Evidence Association Specialist/);
  assert.match(identity, /Identifies related evidence structures, source groupings, and connections between artifacts\./);
  assert.match(source, /normalizeSpecialistId\(finding\.agent\)/);
  assert.match(source, /findings ·/);
  assert.match(source, /attempts<\/small>/);
});

test("specialist terminal and telemetry display Wiggins", () => {
  const ui = fs.readFileSync(path.join(root, "src", "ui.js"), "utf8");
  const telemetry = fs.readFileSync(path.join(root, "src", "dashboard", "telemetry.js"), "utf8");

  assert.match(ui, />WIGGINS</);
  assert.match(ui, />Evidence Association Specialist</);
  assert.match(telemetry, /Wiggins/);
  assert.doesNotMatch(ui, />AGENT 47</i);
});

test("complete hierarchy renders Lestrade, Wiggins, Mycroft, and SHERLOCK", () => {
  const drawer = fs.readFileSync(path.join(root, "src", "investigationDrawer.js"), "utf8");
  const ui = fs.readFileSync(path.join(root, "src", "ui.js"), "utf8");

  assert.equal(specialistIdentity("SMITH").displayName, "Lestrade");
  assert.equal(specialistIdentity("THECO").displayName, "Mycroft");
  assert.equal(specialistIdentity("SHERLOCK").roleTitle, "Investigative Conclusion");
  assert.match(drawer, /"smith", "evidence_association_specialist", "theco", "sherlock"/);
  assert.match(ui, />LESTRADE</);
  assert.match(ui, />MYCROFT</);
  assert.doesNotMatch(ui, />AGENT SMITH</i);
  assert.doesNotMatch(ui, />DR\. WATSON</i);
});
