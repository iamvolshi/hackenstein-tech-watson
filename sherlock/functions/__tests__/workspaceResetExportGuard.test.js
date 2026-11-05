const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "../..");

function read(relPath) {
  return fs.readFileSync(path.join(ROOT, relPath), "utf8");
}

const { ACTIVE_RUN_STATUSES } = require("../recoveryTicketLedger");

describe("workspace reset recovery export guard", () => {
  test("guard queries active export runs from the ticket ledger runs subcollection", () => {
    const indexSource = read("functions/index.js");
    expect(indexSource).toContain('ACTIVE_RUN_STATUSES');
    expect(indexSource).toContain('exportTicketLedgers');
    expect(indexSource).toContain('.collection("runs")');
    expect(indexSource).toContain('.where("status", "in"');
    expect(indexSource).toContain('!runsSnap.empty');
    expect(indexSource).toContain('PAID_EXPORT_PENDING');
  });

  test("guard no longer reads the stale exportEntitlementCases pointer", () => {
    const indexSource = read("functions/index.js");
    const guardBlock = indexSource.slice(
      indexSource.indexOf("if (deleteAll) {", indexSource.indexOf("DELETE_USER_DATA_REQUESTED")),
      indexSource.indexOf("try {", indexSource.indexOf("if (deleteAll) {", indexSource.indexOf("DELETE_USER_DATA_REQUESTED")))
    );
    expect(guardBlock).not.toContain("exportEntitlementCases");
  });

  test("ACTIVE_RUN_STATUSES includes reserved, running, and queued", () => {
    expect(ACTIVE_RUN_STATUSES.has("reserved")).toBe(true);
    expect(ACTIVE_RUN_STATUSES.has("running")).toBe(true);
    expect(ACTIVE_RUN_STATUSES.has("queued")).toBe(true);
  });

  test("ACTIVE_RUN_STATUSES does not include terminal statuses", () => {
    expect(ACTIVE_RUN_STATUSES.has("complete")).toBe(false);
    expect(ACTIVE_RUN_STATUSES.has("complete_with_warnings")).toBe(false);
    expect(ACTIVE_RUN_STATUSES.has("failed")).toBe(false);
    expect(ACTIVE_RUN_STATUSES.has("timed_out")).toBe(false);
    expect(ACTIVE_RUN_STATUSES.has("cancelled")).toBe(false);
  });

  test("packageArchive updates the pointer to consumed after successful export", () => {
    const archiveSource = read("functions/archiveExport.js");
    expect(archiveSource).toContain('status: "consumed"');
    expect(archiveSource).toContain('pointerSnap.data().status === "available"');
    expect(archiveSource).toContain('pointerRef.update');
  });

  test("exportEntitlementCases pointer is no longer the sole guard for workspace reset", () => {
    const indexSource = read("functions/index.js");
    const guardStart = indexSource.indexOf("if (deleteAll) {", indexSource.indexOf("DELETE_USER_DATA_REQUESTED"));
    const guardEnd = indexSource.indexOf("try {", guardStart);
    const guardBlock = indexSource.slice(guardStart, guardEnd);

    expect(guardBlock).toContain('ACTIVE_RUN_STATUSES');
    expect(guardBlock).toContain('.collection("runs")');
    expect(guardBlock).toContain('!runsSnap.empty');
  });

  test("exportTicketLedgers is preserved during workspace reset", () => {
    const managerSource = read("functions/userDataManager.js");
    const source = fs.readFileSync(path.resolve(__dirname, "../userDataManager.js"), "utf8");
    expect(source).not.toContain("exportTicketLedgers");
  });
});
