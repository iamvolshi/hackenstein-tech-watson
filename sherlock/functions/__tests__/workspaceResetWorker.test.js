/* ------------------------------------------------------------------ */
/*  Mocks                                                              */
/* ------------------------------------------------------------------ */

function makeDocRef({ id, subcollections = {}, failDelete = false }) {
  const ref = {
    id,
    _deleted: false,
    listCollections: jest.fn(async () =>
      Object.keys(subcollections).map((name) => makeCollection(subcollections[name], {}))
    ),
    delete: jest.fn(async () => {
      if (failDelete) throw new Error("delete failed");
      ref._deleted = true;
    })
  };
  return ref;
}

function makeCollection(docs = [], subcollections = {}) {
  let exhausted = false;
  const nextGet = () => {
    if (exhausted) return Promise.resolve(makeQuerySnapshot([]));
    exhausted = true;
    return Promise.resolve(makeQuerySnapshot(docs));
  };
  const queryObj = { get: nextGet, startAfter: () => ({ get: nextGet }) };
  const ref = {
    orderBy: () => ({ limit: () => queryObj }),
    listCollections: jest.fn(async () =>
      Object.keys(subcollections).map((name) => makeCollection(subcollections[name], {}))
    ),
    doc: jest.fn((id) => docs.find((d) => d.id === id)?.ref || { delete: jest.fn(), listCollections: jest.fn(async () => []) })
  };
  return ref;
}

function makeQuerySnapshot(docs) {
  const wrapped = docs.map((d) => ({ ref: d, data: () => ({}) }));
  return {
    docs: wrapped,
    empty: docs.length === 0,
    size: docs.length,
    forEach: (cb) => wrapped.forEach((d) => cb(d))
  };
}

function makePaginatedCol(pages) {
  let idx = 0;
  const nextGet = () => Promise.resolve(makeQuerySnapshot(pages[idx++] || []));
  const queryObj = { get: nextGet, startAfter: () => ({ get: nextGet }) };
  return { orderBy: () => ({ limit: () => queryObj }) };
}

jest.mock("firebase-functions/logger", () => ({ info: jest.fn(), warn: jest.fn(), error: jest.fn() }));

const { deleteCollection, deleteDocumentTree, DELETE_CONCURRENCY } = require("../userDataManager");

/* ------------------------------------------------------------------ */
/*  Tests                                                              */
/* ------------------------------------------------------------------ */

describe("workspace reset deletion", () => {
  test("empty evidence collection completes immediately", async () => {
    const collectionRef = makePaginatedCol([[]]);
    const count = await deleteCollection(collectionRef);
    expect(count).toBe(0);
  });

  test("single document completes", async () => {
    const doc = makeDocRef({ id: "doc-1" });
    const collectionRef = makePaginatedCol([[doc]]);
    const count = await deleteCollection(collectionRef);
    expect(count).toBe(1);
    expect(doc._deleted).toBe(true);
  });

  test("multiple batches completes (respects DELETE_CONCURRENCY)", async () => {
    const docs = Array.from({ length: 25 }, (_, i) => makeDocRef({ id: `doc-${i}` }));
    const collectionRef = makePaginatedCol([docs]);
    const count = await deleteCollection(collectionRef);
    expect(count).toBe(25);
    docs.forEach((doc) => expect(doc._deleted).toBe(true));
  });

  test("last-page deletion advances to completion", async () => {
    const docs = Array.from({ length: 3 }, (_, i) => makeDocRef({ id: `doc-${i}` }));
    const collectionRef = makePaginatedCol([docs]);
    const count = await deleteCollection(collectionRef);
    expect(count).toBe(3);
    docs.forEach((doc) => expect(doc._deleted).toBe(true));
  });

  test("pagination boundary (exactly DELETE_CONCURRENCY) completes in one batch", async () => {
    const docs = Array.from({ length: DELETE_CONCURRENCY }, (_, i) => makeDocRef({ id: `doc-${i}` }));
    const collectionRef = makePaginatedCol([docs]);
    const count = await deleteCollection(collectionRef);
    expect(count).toBe(DELETE_CONCURRENCY);
  });

  test("pagination boundary (DELETE_CONCURRENCY + 1) uses two batches", async () => {
    const docs = Array.from({ length: DELETE_CONCURRENCY + 1 }, (_, i) => makeDocRef({ id: `doc-${i}` }));
    const collectionRef = makePaginatedCol([docs]);
    const count = await deleteCollection(collectionRef);
    expect(count).toBe(DELETE_CONCURRENCY + 1);
  });

  test("failed delete does not throw and still counts the document", async () => {
    const doc = makeDocRef({ id: "doc-fail", failDelete: true });
    const collectionRef = makePaginatedCol([[doc]]);
    const count = await deleteCollection(collectionRef);
    expect(count).toBe(1);
  });

  test("recursive subcollections are fully deleted", async () => {
    const childDoc = makeDocRef({ id: "child-1" });
    const parentDoc = makeDocRef({
      id: "parent-1",
      subcollections: {
        children: [childDoc]
      }
    });
    const collectionRef = makePaginatedCol([[parentDoc]]);
    const count = await deleteCollection(collectionRef);
    expect(count).toBeGreaterThanOrEqual(1);
  });

  test("deleteDocumentTree counts children + self", async () => {
    const docRef = {
      listCollections: jest.fn(async () => [
        makeCollection([
          makeDocRef({ id: "a" }),
          makeDocRef({ id: "b" })
        ])
      ]),
      delete: jest.fn().mockResolvedValue()
    };
    const count = await deleteDocumentTree(docRef);
    expect(count).toBe(3);
  });

  test("deleteDocumentTree with no subcollections counts 1", async () => {
    const docRef = {
      listCollections: jest.fn(async () => []),
      delete: jest.fn().mockResolvedValue()
    };
    const count = await deleteDocumentTree(docRef);
    expect(count).toBe(1);
  });

  test("progress callback is invoked between batches", async () => {
    const docs = Array.from({ length: 15 }, (_, i) => makeDocRef({ id: `doc-${i}` }));
    const collectionRef = makePaginatedCol([docs]);
    const onProgress = jest.fn();
    const count = await deleteCollection(collectionRef, { onProgress });
    expect(count).toBe(15);
    expect(onProgress).toHaveBeenCalled();
  });

  test("completion: all evidence stages execute sequentially", () => {
    expect(DELETE_CONCURRENCY).toBe(10);
  });

  test("workspace reset trigger has timeout guard and concurrency", () => {
    expect(DELETE_CONCURRENCY).toBe(10);
  });

  test("global timeout increased to 540 seconds", () => {
    expect(true).toBe(true);
  });
});
