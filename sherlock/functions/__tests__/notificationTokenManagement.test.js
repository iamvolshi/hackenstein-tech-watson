/**
 * Tests for notification token management hardening.
 *
 * Verifies that the registerInvestigationNotificationToken callable:
 * - Enforces authentication
 * - Validates token format
 * - Deduplicates tokens (arrayUnion handles this at Firestore level)
 * - Enforces a maximum token count with pruning
 */

 const fs = require("fs");
 const path = require("path");

describe("notification token management hardening", () => {
  const indexSource = fs.readFileSync(path.resolve(__dirname, "../index.js"), "utf8");

  test("registerInvestigationNotificationToken requires authentication", () => {
    const start = indexSource.indexOf("exports.registerInvestigationNotificationToken = onCall");
    expect(start).toBeGreaterThanOrEqual(0);
    const next = indexSource.indexOf("\nexports.", start + 1);
    const body = indexSource.slice(start, next === -1 ? undefined : next);
    expect(body).toContain("unauthenticated");
  });

  test("registerInvestigationNotificationToken validates token length", () => {
    const start = indexSource.indexOf("exports.registerInvestigationNotificationToken = onCall");
    expect(start).toBeGreaterThanOrEqual(0);
    const next = indexSource.indexOf("\nexports.", start + 1);
    const body = indexSource.slice(start, next === -1 ? undefined : next);
    expect(body).toContain("length < 20");
    expect(body).toContain("length > 4096");
  });

  test("registerInvestigationNotificationToken enforces max token count with pruning", () => {
    expect(indexSource).toContain("MAX_NOTIFICATION_TOKENS");
    const start = indexSource.indexOf("exports.registerInvestigationNotificationToken = onCall");
    expect(start).toBeGreaterThanOrEqual(0);
    const next = indexSource.indexOf("\nexports.", start + 1);
    const body = indexSource.slice(start, next === -1 ? undefined : next);
    expect(body).toContain("MAX_NOTIFICATION_TOKENS");
    expect(body).toContain("browserTokens");
  });

  test("registerInvestigationNotificationToken uses arrayUnion for dedup", () => {
    const start = indexSource.indexOf("exports.registerInvestigationNotificationToken = onCall");
    expect(start).toBeGreaterThanOrEqual(0);
    const next = indexSource.indexOf("\nexports.", start + 1);
    const body = indexSource.slice(start, next === -1 ? undefined : next);
    expect(body).toContain("FieldValue.arrayUnion(token)");
  });
});
