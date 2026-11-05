/**
 * Tests for storage path and project configuration consistency.
 *
 * Verifies:
 * - Storage rules use canonical "sources" path (plural)
 * - No stale "source" singular path in storage rules
 * - Project config uses canonical "sherlock-xprize"
 */

const fs = require("fs");
const path = require("path");

describe("storage path consistency", () => {
  const rulesPath = path.resolve(__dirname, "../../storage.rules");
  let rules;

  beforeAll(() => {
    rules = fs.readFileSync(rulesPath, "utf-8");
  });

  test("uses canonical 'sources' (plural) path under projects", () => {
    expect(rules).toMatch(/projects\/\{projectId\}\/sources\/\{sourceId\}/);
  });

  test("does not use singular 'source' path under projects", () => {
    expect(rules).not.toMatch(/projects\/\{projectId\}\/source\/\{sourceId\}/);
  });

  test("does not use legacy cases/source path", () => {
    expect(rules).not.toMatch(/cases\/\{caseId\}\/source\/\{sourceId\}/);
  });
});

describe("project configuration consistency", () => {
  const configPath = path.resolve(__dirname, "../../src/config.js");
  let config;

  beforeAll(() => {
    config = fs.readFileSync(configPath, "utf-8");
  });

  test("uses canonical Firebase project ID 'sherlock-xprize'", () => {
    expect(config).toContain('projectId: "sherlock-xprize"');
  });

  test("does not use legacy 'project_sherlock_live' as projectId", () => {
    expect(config).not.toContain("project_sherlock_live");
  });
});
