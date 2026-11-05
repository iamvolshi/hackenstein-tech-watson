const { isEligible, dependenciesSatisfied } = require("../dispatchEngine");

describe("dispatchEngine (unit tests)", () => {
  describe("dependenciesSatisfied", () => {
    test("returns true when no dependencies", () => {
      const assignment = { assignmentId: "a1", dependsOn: [] };
      const all = [assignment];
      expect(dependenciesSatisfied(assignment, all)).toBe(true);
    });

    test("returns true when all deps are complete", () => {
      const all = [
        { assignmentId: "a1", status: "complete" },
        { assignmentId: "a2", status: "pending", dependsOn: ["a1"] }
      ];
      expect(dependenciesSatisfied(all[1], all)).toBe(true);
    });

    test("returns false when a dep is not complete", () => {
      const all = [
        { assignmentId: "a1", status: "running" },
        { assignmentId: "a2", status: "waiting", dependsOn: ["a1"] }
      ];
      expect(dependenciesSatisfied(all[1], all)).toBe(false);
    });

    test("returns false when a dep does not exist", () => {
      const all = [
        { assignmentId: "a2", status: "waiting", dependsOn: ["nonexistent"] }
      ];
      expect(dependenciesSatisfied(all[0], all)).toBe(false);
    });

    test("handles multiple dependencies", () => {
      const all = [
        { assignmentId: "a1", status: "complete" },
        { assignmentId: "a2", status: "complete" },
        { assignmentId: "a3", status: "waiting", dependsOn: ["a1", "a2"] }
      ];
      expect(dependenciesSatisfied(all[2], all)).toBe(true);
    });

    test("returns false when only one of two deps is complete", () => {
      const all = [
        { assignmentId: "a1", status: "complete" },
        { assignmentId: "a2", status: "running" },
        { assignmentId: "a3", status: "waiting", dependsOn: ["a1", "a2"] }
      ];
      expect(dependenciesSatisfied(all[2], all)).toBe(false);
    });
  });

  describe("isEligible", () => {
    test("returns true for pending assignment with no deps", () => {
      const asgn = { assignmentId: "a1", status: "pending", taskId: null, dependsOn: [] };
      expect(isEligible(asgn, [asgn])).toBe(true);
    });

    test("returns false for already dispatched assignment", () => {
      const asgn = { assignmentId: "a1", status: "dispatched", taskId: "task_1", dependsOn: [] };
      expect(isEligible(asgn, [asgn])).toBe(false);
    });

    test("returns false for assignment with existing taskId", () => {
      const asgn = { assignmentId: "a1", status: "pending", taskId: "task_1", dependsOn: [] };
      expect(isEligible(asgn, [asgn])).toBe(false);
    });

    test("returns false for assignment with incomplete deps", () => {
      const all = [
        { assignmentId: "a1", status: "running" },
        { assignmentId: "a2", status: "waiting", taskId: null, dependsOn: ["a1"] }
      ];
      expect(isEligible(all[1], all)).toBe(false);
    });

    test("returns true for waiting assignment whose deps completed", () => {
      const all = [
        { assignmentId: "a1", status: "complete" },
        { assignmentId: "a2", status: "waiting", taskId: null, dependsOn: ["a1"] }
      ];
      expect(isEligible(all[1], all)).toBe(true);
    });

    test("returns false for complete assignment", () => {
      const asgn = { assignmentId: "a1", status: "complete", taskId: "task_1", dependsOn: [] };
      expect(isEligible(asgn, [asgn])).toBe(false);
    });

    test("returns false for failed assignment", () => {
      const asgn = { assignmentId: "a1", status: "failed", taskId: "task_1", dependsOn: [] };
      expect(isEligible(asgn, [asgn])).toBe(false);
    });

    test("returns false for escalated assignment", () => {
      const asgn = { assignmentId: "a1", status: "escalated", taskId: "task_1", dependsOn: [] };
      expect(isEligible(asgn, [asgn])).toBe(false);
    });
  });
});
