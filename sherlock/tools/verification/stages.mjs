import fs from "node:fs/promises";
import path from "node:path";
import { runStage } from "./process-runner.mjs";

function existsSync(p) {
  return fs.access(p).then(() => true, () => false);
}

export const FAST_STAGES = [
  runStage({
    label: "Frontend synchronization",
    command: "node",
    args: ["tools/sync-frontend.mjs", "--check"],
    required: true,
  }),
  runStage({
    label: "Frontend syntax",
    command: "node",
    args: ["tools/check-frontend-syntax.mjs"],
    required: true,
  }),
  runStage({
    label: "Verification runner tests",
    command: "node",
    args: ["--test", "tests/verification-runner.test.mjs"],
    required: true,
  }),
  runStage({
    label: "Ingestion model tests",
    command: "node",
    args: ["--test", "tests/ingestion-progress.test.mjs"],
    required: true,
  }),
  runStage({
    label: "Investigation model tests",
    command: "node",
    args: ["--test", "tests/investigation-model.test.mjs"],
    required: true,
  }),
  runStage({
    label: "Artifact inventory tests",
    command: "node",
    args: ["--test", "tests/artifact-inventory-model.test.mjs"],
    required: true,
  }),
  runStage({
    label: "Timeline tests",
    command: "node",
    args: ["--test", "tests/investigation-timeline.test.mjs"],
    required: true,
  }),
  runStage({
    label: "Workspace presentation tests",
    command: "node",
    args: ["--test", "tests/workspace-presentation.test.mjs"],
    required: true,
  }),
  runStage({
    label: "Report materialization tests",
    command: "node",
    args: ["--test", "tests/report-materialization.test.mjs", "tests/watson-generation-model.test.mjs", "tests/watson-export-panel-model.test.mjs", "tests/lander-auth-model.test.mjs", "tests/erie-observability-model.test.mjs"],
    required: true,
  }),
  runStage({
    label: "Ingestion activity terminal tests",
    command: "node",
    args: ["--import", "./tests/hooks/register.mjs", "--test", "tests/ingestion-activity-terminal.test.mjs"],
    required: true,
  }),
  runStage({
    label: "TEMPUS living explorer tests",
    command: "node",
    args: ["--import", "./tests/hooks/register.mjs", "--test", "tests/tempus-living-explorer-model.test.mjs", "tests/tempus-living-explorer.test.mjs"],
    required: true,
  }),
  runStage({
    label: "Ingestion event writer tests",
    command: "npx",
    args: ["jest", "--forceExit", "--detectOpenHandles", "functions/__tests__/ingestionEventWriter.test.js"],
    required: true,
    requiredCondition: async (rootDir) => {
      try {
        await fs.access(path.join(rootDir, "functions", "node_modules"));
        return true;
      } catch {
        return false;
      }
    },
    requiredConditionMessage: "Functions dependencies not installed. Run: npm --prefix functions ci",
  }),
];

export const FULL_EXTRA_STAGES = [
  runStage({
    label: "Functions dependencies",
    command: "node",
    args: ["-e", "process.exit(0)"],
    required: true,
    requiredCondition: async (rootDir) => {
      try {
        await fs.access(path.join(rootDir, "functions", "node_modules"));
        return true;
      } catch {
        return false;
      }
    },
    requiredConditionMessage: "Functions dependencies not installed. Run: npm --prefix functions ci",
  }),
  runStage({
    label: "Backend Jest suite",
    command: "npm",
    args: ["--prefix", "functions", "test"],
    cwd: undefined,
    required: true,
  }),
  runStage({
    label: "Firestore rules tests",
    command: "npx",
    args: ["firebase", "emulators:exec", "--only", "firestore", '"npm --prefix functions run test:rules"'],
    required: true,
    timeout: 120_000,
    requiredCondition: async (rootDir) => {
      try {
        const { execFile } = await import("node:child_process");
        await new Promise((resolve, reject) => {
          execFile("npx", ["--yes", "firebase", "--version"], { shell: true, timeout: 30_000 },
            (err, stdout) => err ? reject(err) : resolve(stdout));
        });
        await new Promise((resolve, reject) => {
          execFile("java", ["-version"], { shell: true, timeout: 15_000 },
            (err, stdout, stderr) => err ? reject(err) : resolve(stdout || stderr));
        });
        return true;
      } catch {
        return false;
      }
    },
    requiredConditionMessage:
      "Firestore emulator requires Java and firebase CLI. Install Java (https://adoptium.net) and run: npm install -g firebase-tools",
  }),
  runStage({
    label: "Playwright browser suite (fast)",
    command: "npx",
    args: ["playwright", "test", "--grep-invert", "visible.workflow"],
    required: true,
    timeout: 600_000,
  }),
];

export const DEMO_EXTRA_STAGES = [
  runStage({
    label: "Full workflow browser test (slow judge)",
    command: "npx",
    args: ["playwright", "test", "--grep", "visible.workflow"],
    required: false,
    conditionLabel: "FIREBASE_EMULATOR_HUB not set (emulator not available)",
    condition: async (rootDir) => {
      if (process.env.FIREBASE_SERVICE_ACCOUNT) return true;
      if (process.env.FIREBASE_EMULATOR_HUB) return true;
      return false;
    },
  }),
  runStage({
    label: "Non-admin smoke test",
    command: "npm",
    args: ["--prefix", "functions", "run", "smoke:nonadmin"],
    required: false,
    conditionLabel: "FIREBASE_SERVICE_ACCOUNT or emulator not available",
    condition: async (rootDir) => {
      if (process.env.FIREBASE_SERVICE_ACCOUNT) return true;
      if (process.env.FIREBASE_EMULATOR_HUB) return true;
      return false;
    },
  }),
  runStage({
    label: "Golden investigation certification",
    command: "npm",
    args: ["run", "test:golden"],
    required: true,
  }),
  runStage({
    label: "Replay certification",
    command: "npm",
    args: ["run", "test:replay"],
    required: true,
  }),
  runStage({
    label: "Recovery inventory audit",
    command: "npm",
    args: ["--prefix", "functions", "run", "report:recovery-inventory"],
    required: false,
    conditionLabel: "FIREBASE_SERVICE_ACCOUNT or emulator not available",
    condition: async (rootDir) => {
      if (process.env.FIREBASE_SERVICE_ACCOUNT) return true;
      if (process.env.FIREBASE_EMULATOR_HUB) return true;
      return false;
    },
  }),
];

export function resolveStages(mode) {
  switch (mode) {
    case "fast":
      return FAST_STAGES;
    case "full":
      return [...FAST_STAGES, ...FULL_EXTRA_STAGES];
    case "demo":
      return [...FAST_STAGES, ...FULL_EXTRA_STAGES, ...DEMO_EXTRA_STAGES];
    default:
      throw new Error(`Unknown verification mode: ${mode}`);
  }
}
