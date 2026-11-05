const { VALID_TASK_STATUSES, VALID_AGENTS, VALID_TASK_TYPES } = require("../taskManager");

describe("taskManager (validation constants)", () => {
  describe("VALID_TASK_STATUSES", () => {
    test("contains all required states", () => {
      expect(VALID_TASK_STATUSES).toContain("pending");
      expect(VALID_TASK_STATUSES).toContain("claimed");
      expect(VALID_TASK_STATUSES).toContain("running");
      expect(VALID_TASK_STATUSES).toContain("waiting");
      expect(VALID_TASK_STATUSES).toContain("complete");
      expect(VALID_TASK_STATUSES).toContain("failed");
      expect(VALID_TASK_STATUSES).toContain("escalated");
    });

    test("has exactly 7 states", () => {
      expect(VALID_TASK_STATUSES.length).toBe(7);
    });
  });

  describe("VALID_AGENTS", () => {
    test("contains smith", () => {
      expect(VALID_AGENTS).toContain("smith");
    });
  });

  describe("VALID_TASK_TYPES", () => {
    test("contains integrity_scan", () => {
      expect(VALID_TASK_TYPES).toContain("integrity_scan");
    });
  });
});

describe("taskManager (module exports)", () => {
  test("exports all required functions", () => {
    const taskManager = require("../taskManager");
    expect(typeof taskManager.createTask).toBe("function");
    expect(typeof taskManager.claimTask).toBe("function");
    expect(typeof taskManager.updateTaskStatus).toBe("function");
    expect(typeof taskManager.getNextPendingTask).toBe("function");
    expect(typeof taskManager.listPendingTasks).toBe("function");
    expect(typeof taskManager.getTask).toBe("function");
  });
});
