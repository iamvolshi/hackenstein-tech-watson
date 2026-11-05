import assert from "node:assert/strict";
import test from "node:test";
import { npmCommand, runCommand, runStage, executeStage } from "../tools/verification/process-runner.mjs";
import { resolveStages, FAST_STAGES, FULL_EXTRA_STAGES, DEMO_EXTRA_STAGES } from "../tools/verification/stages.mjs";

/* ─── npmCommand ─── */

test("npmCommand returns npm.cmd on Windows, npm elsewhere", () => {
  const result = npmCommand();
  if (process.platform === "win32") {
    assert.equal(result, "npm.cmd");
  } else {
    assert.equal(result, "npm");
  }
});

/* ─── runCommand ─── */

test("runCommand succeeds on a valid command", async () => {
  const result = await runCommand("node", ["-e", "process.exit(0)"]);
  assert.equal(result.exitCode, 0);
});

test("runCommand returns nonzero on a failing command", async () => {
  const result = await runCommand("node", ["-e", "process.exit(42)"]);
  assert.equal(result.exitCode, 42);
});

test("runCommand handles a nonexistent command gracefully", async () => {
  const result = await runCommand("nonexistent-binary-xyz", []);
  assert.ok(result.exitCode !== 0);
});

/* ─── runStage ─── */

test("runStage creates a stage descriptor", () => {
  const stage = runStage({ label: "test", command: "node", args: ["-e", "true"] });
  assert.equal(stage.label, "test");
  assert.equal(stage.command, "node");
  assert.equal(stage.required, true);
});

test("runStage with condition and conditionLabel", () => {
  const stage = runStage({
    label: "conditional",
    command: "node",
    args: [],
    required: false,
    condition: async () => false,
    conditionLabel: "env not set",
  });
  assert.equal(stage.required, false);
  assert.equal(stage.conditionLabel, "env not set");
});

/* ─── executeStage ─── */

test("executeStage returns PASS for a succeeding stage", async () => {
  const stage = runStage({ label: "pass", command: "node", args: ["-e", "process.exit(0)"] });
  const result = await executeStage(stage, process.cwd());
  assert.equal(result.status, "PASS");
  assert.equal(result.exitCode, 0);
  assert.ok(result.elapsed >= 0);
});

test("executeStage returns FAIL for a failing stage", async () => {
  const stage = runStage({ label: "fail", command: "node", args: ["-e", "process.exit(1)"] });
  const result = await executeStage(stage, process.cwd());
  assert.equal(result.status, "FAIL");
  assert.equal(result.exitCode, 1);
});

test("executeStage returns SKIPPED when condition is false", async () => {
  const stage = runStage({
    label: "skipped",
    command: "node",
    args: ["-e", "process.exit(0)"],
    condition: async () => false,
    conditionLabel: "not available",
  });
  const result = await executeStage(stage, process.cwd());
  assert.equal(result.status, "SKIPPED");
  assert.equal(result.reason, "not available");
  assert.equal(result.elapsed, 0);
});

test("executeStage runs command when condition is true", async () => {
  const stage = runStage({
    label: "runs",
    command: "node",
    args: ["-e", "process.exit(0)"],
    condition: async () => true,
  });
  const result = await executeStage(stage, process.cwd());
  assert.equal(result.status, "PASS");
});

/* ─── requiredCondition ─── */

test("executeStage returns FAIL when requiredCondition is false", async () => {
  const stage = runStage({
    label: "required-fail",
    command: "node",
    args: ["-e", "process.exit(0)"],
    requiredCondition: async () => false,
    requiredConditionMessage: "prerequisite missing. Run: npm install",
  });
  const result = await executeStage(stage, process.cwd());
  assert.equal(result.status, "FAIL");
  assert.equal(result.exitCode, 1);
  assert.equal(result.reason, "prerequisite missing. Run: npm install");
  assert.equal(result.elapsed, 0);
});

test("executeStage runs command when requiredCondition is true", async () => {
  const stage = runStage({
    label: "required-pass",
    command: "node",
    args: ["-e", "process.exit(0)"],
    requiredCondition: async () => true,
  });
  const result = await executeStage(stage, process.cwd());
  assert.equal(result.status, "PASS");
});

/* ─── resolveStages ─── */

test("resolveStages throws on unknown mode", () => {
  assert.throws(() => resolveStages("banana"), /Unknown verification mode: banana/);
});

test("resolveStages returns 12 stages for fast mode", () => {
  const stages = resolveStages("fast");
  assert.equal(stages.length, 12);
  assert.equal(stages[0].label, "Frontend synchronization");
  assert.equal(stages[1].label, "Frontend syntax");
  assert.equal(stages[2].label, "Verification runner tests");
  assert.equal(stages[8].label, "Report materialization tests");
  assert.equal(stages[9].label, "Ingestion activity terminal tests");
  assert.equal(stages[10].label, "TEMPUS living explorer tests");
  assert.equal(stages[11].label, "Ingestion event writer tests");
});

test("resolveStages returns 16 stages for full mode", () => {
  const stages = resolveStages("full");
  assert.equal(stages.length, 16);
  assert.equal(stages[11].label, "Ingestion event writer tests");
  assert.equal(stages[12].label, "Functions dependencies");
  assert.equal(stages[13].label, "Backend Jest suite");
  assert.equal(stages[14].label, "Firestore rules tests");
  assert.equal(stages[15].label, "Playwright browser suite (fast)");
});

test("resolveStages returns 21 stages for demo mode", () => {
  const stages = resolveStages("demo");
  assert.equal(stages.length, 21);
  assert.equal(stages[15].label, "Playwright browser suite (fast)");
  assert.equal(stages[16].label, "Full workflow browser test (slow judge)");
  assert.equal(stages[17].label, "Non-admin smoke test");
  assert.equal(stages[18].label, "Golden investigation certification");
  assert.equal(stages[19].label, "Replay certification");
  assert.equal(stages[20].label, "Recovery inventory audit");
});

test("all fast stages are required", () => {
  for (const stage of FAST_STAGES) {
    assert.equal(stage.required, true, `${stage.label} must be required`);
  }
});

test("all full-extra stages are required", () => {
  for (const stage of FULL_EXTRA_STAGES) {
    assert.equal(stage.required, true, `${stage.label} must be required`);
  }
});

test("demo extra stages: required stages are golden + replay; conditional are smoke + recovery", () => {
  for (const stage of DEMO_EXTRA_STAGES) {
    if (stage.label === "Golden investigation certification" || stage.label === "Replay certification") {
      assert.equal(stage.required, true, `${stage.label} must be required`);
    } else {
      assert.equal(stage.required, false, `${stage.label} must not be required`);
      assert.ok(typeof stage.condition === "function", `${stage.label} must have a condition`);
    }
  }
});

/* ─── Stage ordering ─── */

test("frontend sync is always the first stage", () => {
  for (const mode of ["fast", "full", "demo"]) {
    const stages = resolveStages(mode);
    assert.equal(stages[0].label, "Frontend synchronization", `${mode} must start with frontend sync`);
  }
});

test("full starts with all fast stages", () => {
  const fast = resolveStages("fast");
  const full = resolveStages("full");
  for (let i = 0; i < fast.length; i++) {
    assert.equal(full[i].label, fast[i].label);
  }
});

test("demo starts with all full stages", () => {
  const full = resolveStages("full");
  const demo = resolveStages("demo");
  for (let i = 0; i < full.length; i++) {
    assert.equal(demo[i].label, full[i].label);
  }
});

/* ─── Integration: fast mode runs ─── */

test("fast mode runs the verification runner test itself (self-inclusion check)", async () => {
  const stage = FAST_STAGES.find((s) => s.label === "Verification runner tests");
  assert.ok(stage);
  const result = await executeStage(stage, process.cwd());
  assert.equal(result.status, "PASS", "Self-inclusion test must pass without infinite recursion");
});

/* ─── Source scanning: all root test scripts exist ─── */

test("all referenced test files exist on disk", async () => {
  const fs = await import("node:fs/promises");
  const path = await import("node:path");

  const fast = resolveStages("fast");
  for (const stage of fast) {
    if (stage.command === "node" && stage.args[0] === "--test") {
      const testFile = stage.args[1];
      const fullPath = path.resolve(process.cwd(), testFile);
      await fs.access(fullPath);
    }
  }
});
