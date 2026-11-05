let snapshotCallback = null;
let errorCallback = null;
let queuedDocData = null;
let queuedDocMap = {};
let queuedDocs = [];

export function doc(...args) {
  const last = args[args.length - 1];
  return { id: typeof last === "string" ? last : "mock-doc-id" };
}

export function collection() {
  return {};
}

export function query(q) {
  return q || {};
}

export function orderBy() {
  return {};
}

export function limit(n) {
  return { _limit: n };
}

export function where() {
  return {};
}

export function getDoc(docRef) {
  const id = docRef && docRef.id ? docRef.id : "mock-doc-id";
  const data = queuedDocMap[id] !== undefined ? queuedDocMap[id] : queuedDocData;
  return Promise.resolve({
    exists: () => data !== undefined && data !== null,
    id,
    data: () => data || {}
  });
}

export function getDocs() {
  return Promise.resolve({
    docs: queuedDocs.map((item) => ({
      id: item.id,
      data: () => item.data
    })),
    empty: queuedDocs.length === 0
  });
}

export function onSnapshot(_query, next, error) {
  snapshotCallback = next;
  errorCallback = error || null;
  return function unsubscribe() {
    snapshotCallback = null;
    errorCallback = null;
  };
}

globalThis.__firestoreMock = {
  reset() {
    snapshotCallback = null;
    errorCallback = null;
    queuedDocData = null;
    queuedDocMap = {};
    queuedDocs = [];
  },
  simulateSnapshot(snapshot) {
    if (snapshotCallback) snapshotCallback(snapshot);
  },
  simulateError(err) {
    if (errorCallback) errorCallback(err);
  },
  seedDoc(data) {
    queuedDocData = data;
  },
  seedDocById(id, data) {
    queuedDocMap[id] = data;
  },
  seedDocs(docs) {
    queuedDocs = docs;
  }
};
