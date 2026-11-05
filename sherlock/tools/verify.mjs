import path from "node:path";
import process from "node:process";
import { executeStage } from "./verification/process-runner.mjs";
import { resolveStages } from "./verification/stages.mjs";

const VALID_MODES = ["fast", "full", "demo"];
const rootDir = path.resolve(import.meta.dirname, "..");

const mode = process.argv[2];

if (!mode || !VALID_MODES.includes(mode)) {
  console.error(`Unknown verification mode: ${mode ?? "(none)"}`);
  console.error(`Supported modes: ${VALID_MODES.join(", ")}`);
  process.exit(1);
}

console.log("SHERLOCK VERIFICATION");
console.log(`Mode: ${mode}`);
console.log("");

const stages = resolveStages(mode);
const results = [];
let hasRequiredFailure = false;

for (const stage of stages) {
  const result = await executeStage(stage, rootDir);
  results.push(result);

  const tag = result.status.padEnd(6);
  const elapsed = result.elapsed > 0 ? ` ${(result.elapsed / 1000).toFixed(2)}s` : "";
  const skipNote = result.status === "SKIPPED" ? ` (${result.reason})` : "";

  process.stdout.write(`  [${tag}] ${stage.label}${elapsed}${skipNote}\n`);

  if (result.status === "FAIL" && stage.required) {
    hasRequiredFailure = true;
    console.log("");
    console.log("Command:");
    console.log(`  ${stage.command} ${(stage.args ?? []).join(" ")}`);
    console.log("");
    console.log("Exit code:");
    console.log(`  ${result.exitCode}`);
    console.log("");
    if (result.stderr.trim()) {
      console.log("stderr (last 40 lines):");
      const lines = result.stderr.trim().split("\n");
      for (const line of lines.slice(-40)) {
        console.log(`  ${line}`);
      }
    } else if (result.stdout.trim()) {
      console.log("stdout (last 40 lines):");
      const lines = result.stdout.trim().split("\n");
      for (const line of lines.slice(-40)) {
        console.log(`  ${line}`);
      }
    }
    break;
  }
}

const passed = results.filter((r) => r.status === "PASS").length;
const failed = results.filter((r) => r.status === "FAIL").length;
const skipped = results.filter((r) => r.status === "SKIPPED").length;
const totalTime = results.reduce((sum, r) => sum + r.elapsed, 0);

console.log("");
console.log("─".repeat(60));

if (hasRequiredFailure) {
  console.log("");
  console.log("VERIFICATION FAILED");
  const failedStage = results.find((r) => r.status === "FAIL");
  console.log(`${failedStage.label} failed.`);
  console.log("Production deployment is blocked.");
} else if (mode === "demo" && skipped > 0) {
  console.log("");
  console.log("DEMO VERIFICATION INCOMPLETE");
  console.log("All required checks passed.");
  console.log(`${skipped} environment-dependent demo check(s) were skipped.`);
} else {
  console.log("");
  console.log(`${mode.toUpperCase()} VERIFICATION PASSED`);
  console.log("All required checks completed successfully.");
}

console.log("");
console.log(`Passed:  ${passed}`);
console.log(`Failed:  ${failed}`);
console.log(`Skipped: ${skipped}`);
console.log(`Total:   ${results.length}`);
console.log(`Time:    ${(totalTime / 1000).toFixed(2)}s`);

process.exit(hasRequiredFailure ? 1 : 0);
