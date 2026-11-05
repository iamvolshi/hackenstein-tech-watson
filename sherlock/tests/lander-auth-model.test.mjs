import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

// The model is a classic browser script (UMD-ish): load the real file in a
// sandbox with CommonJS shims so the tested artifact is the deployed source.
const source = readFileSync(new URL("../src/landerAuthModel.js", import.meta.url), "utf8");
const sandbox = { module: { exports: {} }, exports: {} };
vm.runInNewContext(source, sandbox);
const {
  AUTH_RESOLVING,
  AUTH_AUTHENTICATED,
  AUTH_UNAUTHENTICATED,
  createLanderAuthState
} = sandbox.module.exports;

const FILE = { name: "evidence.zip" };
const FILE_B = { name: "evidence-b.zip" };

test("auth state begins unresolved, never assumed signed-out", () => {
  const state = createLanderAuthState();
  assert.equal(state.getStatus(), AUTH_RESOLVING);
  const decision = state.receiveFile(FILE);
  // Unresolved auth must NOT be treated as signed out.
  assert.equal(decision.action, "hold");
  assert.equal(state.hasPendingFile(), true);
});

test("an existing session resolves authenticated immediately on lander boot", () => {
  const state = createLanderAuthState();
  state.setStatus(AUTH_AUTHENTICATED);
  assert.equal(state.getStatus(), AUTH_AUTHENTICATED);
  const decision = state.receiveFile(FILE);
  assert.equal(decision.action, "ingest");
  // No pending intent: an authenticated file ingests immediately.
  assert.equal(state.hasPendingFile(), false);
});

test("no session resolves unauthenticated: file retained as pending intent", () => {
  const state = createLanderAuthState();
  state.setStatus(AUTH_UNAUTHENTICATED);
  assert.equal(state.getStatus(), AUTH_UNAUTHENTICATED);
  const decision = state.receiveFile(FILE);
  assert.equal(decision.action, "login");
  // THE CONTRACT CHANGE: the File survives authentication — it is pending,
  // never discarded, never uploaded.
  assert.equal(state.hasPendingFile(), true);
  assert.equal(state.getPendingFile(), FILE);
});

test("session recognized without any upload interaction", () => {
  const state = createLanderAuthState();
  // No receiveFile ever happened; auth simply resolves.
  state.setStatus(AUTH_AUTHENTICATED);
  const resolved = state.resolve();
  assert.equal(resolved.action, "ingest");
  assert.equal(resolved.file, null);
  assert.equal(resolved.enterWorkspace, false);
});

test("file dropped while auth resolves is held, then ingested on authenticated", () => {
  const state = createLanderAuthState();
  const held = state.receiveFile(FILE);
  assert.equal(held.action, "hold");
  state.setStatus(AUTH_AUTHENTICATED);
  const resolved = state.resolve();
  assert.equal(resolved.action, "ingest");
  assert.equal(resolved.file, FILE);
  assert.equal(state.hasPendingFile(), false);
});

test("resolving -> unauthenticated RETAINS the file and requests login", () => {
  const state = createLanderAuthState();
  const held = state.receiveFile(FILE);
  assert.equal(held.action, "hold");
  state.setStatus(AUTH_UNAUTHENTICATED);
  const resolved = state.resolve();
  assert.equal(resolved.action, "login");
  // THE CONTRACT CHANGE: Firebase resolving to unauthenticated NEVER discards
  // the pending File. It stays for the login continuation.
  assert.equal(resolved.file, FILE);
  assert.equal(state.hasPendingFile(), true);
});

test("resolving -> unauthenticated -> authenticated: file ingests exactly once", () => {
  const state = createLanderAuthState();
  state.receiveFile(FILE);
  state.setStatus(AUTH_UNAUTHENTICATED);
  assert.equal(state.resolve().action, "login");
  assert.equal(state.hasPendingFile(), true);
  // User completes login.
  state.setStatus(AUTH_AUTHENTICATED);
  const resolved = state.resolve();
  assert.equal(resolved.action, "ingest");
  assert.equal(resolved.file, FILE);
  assert.equal(state.hasPendingFile(), false);
});

test("repeated authenticated callbacks release the file at most once", () => {
  const state = createLanderAuthState();
  state.setStatus(AUTH_UNAUTHENTICATED);
  state.receiveFile(FILE);
  state.setStatus(AUTH_AUTHENTICATED);
  const first = state.resolve();
  assert.equal(first.action, "ingest");
  assert.equal(first.file, FILE);
  // Second auth/profile callback: no pending file remains.
  const second = state.resolve();
  assert.equal(second.action, "ingest");
  assert.equal(second.file, null);
});

test("consumePendingFile is atomic: one intent -> one release", () => {
  const state = createLanderAuthState();
  state.setStatus(AUTH_UNAUTHENTICATED);
  state.receiveFile(FILE);
  assert.equal(state.consumePendingFile(), FILE);
  assert.equal(state.consumePendingFile(), null);
  assert.equal(state.hasPendingFile(), false);
});

test("clearPendingFile abandons intent without ingestion", () => {
  const state = createLanderAuthState();
  state.setStatus(AUTH_UNAUTHENTICATED);
  state.receiveFile(FILE);
  state.clearPendingFile();
  assert.equal(state.hasPendingFile(), false);
  state.setStatus(AUTH_AUTHENTICATED);
  assert.equal(state.resolve().file, null);
});

test("latest explicit file intent replaces a previous pending file", () => {
  const state = createLanderAuthState();
  state.setStatus(AUTH_UNAUTHENTICATED);
  state.receiveFile(FILE);
  state.receiveFile(FILE_B);
  assert.equal(state.getPendingFile(), FILE_B);
  state.setStatus(AUTH_AUTHENTICATED);
  assert.equal(state.resolve().file, FILE_B);
});

test("enter-workspace request while resolving is deferred, then honored", () => {
  const state = createLanderAuthState();
  const decision = state.requestEnterWorkspace();
  assert.equal(decision.action, "wait");
  state.setStatus(AUTH_AUTHENTICATED);
  const resolved = state.resolve();
  assert.equal(resolved.action, "ingest");
  assert.equal(resolved.enterWorkspace, true);
});

test("enter-workspace while unauthenticated requests login immediately", () => {
  const state = createLanderAuthState();
  state.setStatus(AUTH_UNAUTHENTICATED);
  assert.equal(state.requestEnterWorkspace().action, "login");
});

test("enter-workspace while authenticated proceeds immediately", () => {
  const state = createLanderAuthState();
  state.setStatus(AUTH_AUTHENTICATED);
  assert.equal(state.requestEnterWorkspace().action, "enter");
});

test("invalid status input falls back to resolving", () => {
  const state = createLanderAuthState();
  state.setStatus("bogus");
  assert.equal(state.getStatus(), AUTH_RESOLVING);
});
