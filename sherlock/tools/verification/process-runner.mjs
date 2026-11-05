import { execFile } from "node:child_process";
import path from "node:path";
import process from "node:process";

const isWindows = process.platform === "win32";

export function npmCommand() {
  return isWindows ? "npm.cmd" : "npm";
}

export function runCommand(command, args, { cwd, timeout = 300_000 } = {}) {
  return new Promise((resolve) => {
    execFile(
      command,
      args,
      { cwd, shell: isWindows, timeout, encoding: "utf8", maxBuffer: 10 * 1024 * 1024 },
      (error, stdout, stderr) => {
        resolve({
          exitCode: error ? (error.code ?? 1) : 0,
          stdout: stdout ?? "",
          stderr: stderr ?? "",
        });
      }
    );
  });
}

export function runStage({
  label,
  command,
  args,
  cwd,
  timeout,
  required = true,
  condition,
  conditionLabel,
  requiredCondition,
  requiredConditionMessage,
}) {
  return {
    label,
    command,
    args,
    cwd,
    timeout,
    required,
    condition,
    conditionLabel: conditionLabel ?? "environment check",
    requiredCondition,
    requiredConditionMessage: requiredConditionMessage ?? "prerequisite not met",
  };
}

export async function executeStage(stage, rootDir) {
  if (stage.requiredCondition) {
    const met = await stage.requiredCondition(rootDir);
    if (!met) {
      return {
        label: stage.label,
        status: "FAIL",
        reason: stage.requiredConditionMessage,
        exitCode: 1,
        stdout: "",
        stderr: stage.requiredConditionMessage,
        elapsed: 0,
      };
    }
  }

  if (stage.condition) {
    const met = await stage.condition(rootDir);
    if (!met) {
      return {
        label: stage.label,
        status: "SKIPPED",
        reason: stage.conditionLabel,
        exitCode: 0,
        stdout: "",
        stderr: "",
        elapsed: 0,
      };
    }
  }

  const cmd = stage.command === "npm" ? npmCommand() : stage.command;
  const start = performance.now();
  const result = await runCommand(cmd, stage.args, { cwd: stage.cwd ?? rootDir, timeout: stage.timeout });
  const elapsed = performance.now() - start;

  return {
    label: stage.label,
    status: result.exitCode === 0 ? "PASS" : "FAIL",
    exitCode: result.exitCode,
    stdout: result.stdout,
    stderr: result.stderr,
    elapsed,
  };
}
