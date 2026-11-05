const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "../..");

function read(relPath) {
  return fs.readFileSync(path.join(ROOT, relPath), "utf8");
}

describe("workspace reset lifecycle", () => {
  test("delete callable acknowledges full reset instead of waiting for deletion", () => {
    const indexSource = read("functions/index.js");
    expect(indexSource).toContain("accepted: true");
    expect(indexSource).toContain("operationId");
    expect(indexSource).toContain('status: "requested"');
    expect(indexSource).toContain("exports.onWorkspaceResetRequested");
  });

  test("backend reset worker publishes terminal status", () => {
    const indexSource = read("functions/index.js");
    expect(indexSource).toContain('status: "running"');
    expect(indexSource).toContain('status: "complete"');
    expect(indexSource).toContain('status: "failed"');
    expect(indexSource).toContain("WORKSPACE_RESET_COMPLETE");
  });

  test("backend reset status includes staged progress contract", () => {
    const indexSource = read("functions/index.js");
    const managerSource = read("functions/userDataManager.js");
    expect(indexSource).toContain("RESET_TOTAL_STAGES");
    expect(indexSource).toContain("stageCounts");
    expect(indexSource).toContain("completedStageIds");
    expect(indexSource).toContain("onProgress: writeResetProgress");
    expect(indexSource).toContain("completedAt: FieldValue.delete()");
    expect(indexSource).toContain("failedAt: FieldValue.delete()");
    expect(indexSource).toContain("error: FieldValue.delete()");
    [
      "removing_evidence",
      "removing_investigations",
      "removing_specialist_telemetry",
      "removing_chronos_summaries",
      "resetting_mission_control"
    ].forEach((stage) => expect(managerSource).toContain(stage));
  });

  test("frontend overlay follows reset status and verifies empty collections", () => {
    const dashboardSource = read("public/src/dashboardSync.js");
    expect(dashboardSource).toContain("monitorWorkspaceReset");
    expect(dashboardSource).toContain("verifyWorkspaceCollectionsEmpty");
    expect(dashboardSource).toContain("verifyFrontendWorkspaceSummaryEmpty");
    expect(dashboardSource).toContain("operationOverlay.updateFromStatus");
    expect(dashboardSource).toContain("data.success && data.accepted && data.operationId");
    expect(dashboardSource).toContain("workspaceReset");
  });

  test("operation overlay renders real progress, stale waiting, reverse watch, and elapsed time", () => {
    const overlaySource = read("public/src/chronosOperationOverlay.js");
    const cssSource = read("public/styles/chronos.css");
    expect(overlaySource).toContain("updateFromStatus");
    expect(overlaySource).toContain("stageDeletedDocs");
    expect(overlaySource).toContain("Still waiting for the reset worker");
    expect(overlaySource).toContain("Workspace cleared in");
    expect(overlaySource).toContain("watchDirection");
    expect(cssSource).toContain('data-watch-direction="reverse"');
    expect(cssSource).toContain("chronos-operation-timer");
  });

  test("ingestion overlay remains forward and shows real elapsed time", () => {
    const importSource = read("public/src/chronosImportOverlay.js");
    const progressSource = read("public/src/ingestionProgress.js");
    expect(importSource).not.toContain('data-watch-direction="reverse"');
    expect(importSource).toContain("Completed in");
    expect(importSource).toContain("Elapsed");
    expect(progressSource).toContain("startedAt");
    expect(progressSource).toContain("completedAt");
    expect(importSource).not.toContain("MIN_STAGE_MS");
  });

  test("reset failure copy is not the old interrupted timeout language", () => {
    const overlaySource = read("public/src/chronosOperationOverlay.js");
    expect(overlaySource).toContain("RESET FAILED");
    expect(overlaySource).not.toContain("RESET INTERRUPTED");
  });

  test("chronos import overlay listens for workspace reset and clears DOM state", () => {
    const importSource = read("public/src/chronosImportOverlay.js");
    const dashboardSource = read("public/src/dashboardSync.js");

    expect(importSource).toContain('window.addEventListener("sherlock:workspace-reset"');
    expect(importSource).toContain("function reset()");
    expect(importSource).toContain("function clearChronosDom()");
    expect(importSource).toContain("localUploads.clear()");
    expect(importSource).toContain("dismissed.clear()");
    expect(importSource).toContain("stagebar.innerHTML = \"\"");
    expect(importSource).toContain("statusCardsGrid.innerHTML = \"\"");

    expect(dashboardSource).toContain('new CustomEvent("sherlock:workspace-reset"');
    expect(dashboardSource).toContain("sessionStorage.removeItem(\"sherlock.dismissedIngestions\")");
  });

  test("living explorer rebuilds on workspace reset and clears its replay flag", () => {
    const livingSource = read("public/src/tempusLivingExplorer.js");
    const modelSource = read("public/src/tempusLivingExplorerModel.js");

    expect(livingSource).toContain('window.addEventListener("sherlock:workspace-reset"');
    expect(livingSource).toContain("function reset()");
    expect(livingSource).toContain("storageDelete");
    expect(livingSource).toContain("buildYear(true)");
    expect(modelSource).toContain("export function buildStorageKey");

    expect(livingSource).toContain('window.addEventListener("sherlock:chronos-state"');
    expect(livingSource).toContain("monthKeyFromDate");
    expect(livingSource).toContain("renderFinished");
  });
});
