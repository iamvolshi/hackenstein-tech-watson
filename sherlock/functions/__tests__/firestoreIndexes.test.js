const fs = require("fs");
const path = require("path");

function loadIndexes() {
  const indexesPath = path.join(__dirname, "..", "..", "firestore.indexes.json");
  return JSON.parse(fs.readFileSync(indexesPath, "utf8"));
}

function hasField(index, fieldPath, order) {
  return index.fields.some((field) => field.fieldPath === fieldPath && field.order === order);
}

function findCompositeIndex(config, collectionGroup, fields) {
  return config.indexes.find((candidate) =>
    candidate.collectionGroup === collectionGroup &&
    candidate.queryScope === "COLLECTION" &&
    fields.every(([fieldPath, order]) => hasField(candidate, fieldPath, order))
  );
}

describe("Firestore indexes", () => {
  test("includes THECO assignment dispatch query index", () => {
    const config = loadIndexes();
    const index = findCompositeIndex(config, "assignments", [
      ["planId", "ASCENDING"],
      ["createdAt", "ASCENDING"],
    ]);

    expect(index).toBeTruthy();
  });

  test("includes WATSON findings lookup query index", () => {
    const config = loadIndexes();
    const index = findCompositeIndex(config, "findings", [
      ["agent", "ASCENDING"],
      ["createdAt", "DESCENDING"],
    ]);

    expect(index).toBeTruthy();
  });
});
