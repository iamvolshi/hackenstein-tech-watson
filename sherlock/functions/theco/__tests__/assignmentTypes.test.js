const {
  AGENT_ASSIGNMENT_TYPES,
  VALID_AGENTS,
  VALID_ASSIGNMENT_TYPES,
  typesForAgent,
  agentCanPerform
} = require("../assignmentTypes");

describe("assignmentTypes", () => {
  describe("AGENT_ASSIGNMENT_TYPES", () => {
    test("smith can perform integrity_scan", () => {
      expect(AGENT_ASSIGNMENT_TYPES.smith).toContain("integrity_scan");
      expect(AGENT_ASSIGNMENT_TYPES.smith.length).toBe(1);
    });

    test("47 can perform conversation_structure_search, timeline_anchor_search, project_relationship_scan, session_relationship_scan", () => {
      expect(AGENT_ASSIGNMENT_TYPES["47"]).toContain("conversation_structure_search");
      expect(AGENT_ASSIGNMENT_TYPES["47"]).toContain("timeline_anchor_search");
      expect(AGENT_ASSIGNMENT_TYPES["47"]).toContain("project_relationship_scan");
      expect(AGENT_ASSIGNMENT_TYPES["47"]).toContain("session_relationship_scan");
      expect(AGENT_ASSIGNMENT_TYPES["47"].length).toBe(4);
    });

    test("watson can perform conversation_reconstruction, timeline_reconstruction, project_reconstruction, milestone_reconstruction", () => {
      expect(AGENT_ASSIGNMENT_TYPES.watson).toContain("conversation_reconstruction");
      expect(AGENT_ASSIGNMENT_TYPES.watson).toContain("timeline_reconstruction");
      expect(AGENT_ASSIGNMENT_TYPES.watson).toContain("project_reconstruction");
      expect(AGENT_ASSIGNMENT_TYPES.watson).toContain("milestone_reconstruction");
      expect(AGENT_ASSIGNMENT_TYPES.watson.length).toBe(4);
    });
  });

  describe("VALID_AGENTS", () => {
    test("contains the three stable specialist identifiers", () => {
      expect(VALID_AGENTS).toContain("smith");
      expect(VALID_AGENTS).toContain("evidence_association_specialist");
      expect(VALID_AGENTS).toContain("watson");
      expect(VALID_AGENTS.length).toBe(3);
    });
  });

  describe("typesForAgent", () => {
    test("returns types for smith", () => {
      expect(typesForAgent("smith")).toEqual(["integrity_scan"]);
    });

    test("returns empty array for unknown agent", () => {
      expect(typesForAgent("unknown")).toEqual([]);
    });
  });

  describe("agentCanPerform", () => {
    test("smith can perform integrity_scan", () => {
      expect(agentCanPerform("smith", "integrity_scan")).toBe(true);
    });

    test("smith cannot perform semantic_match", () => {
      expect(agentCanPerform("smith", "semantic_match")).toBe(false);
    });

    test("47 can perform conversation_structure_search", () => {
      expect(agentCanPerform("47", "conversation_structure_search")).toBe(true);
    });

    test("watson can perform milestone_reconstruction", () => {
      expect(agentCanPerform("watson", "milestone_reconstruction")).toBe(true);
    });

    test("watson cannot perform integrity_scan", () => {
      expect(agentCanPerform("watson", "integrity_scan")).toBe(false);
    });
  });
});
