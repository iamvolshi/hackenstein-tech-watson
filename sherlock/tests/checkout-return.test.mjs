import test from "node:test";
import assert from "node:assert/strict";
import { welcomeModalState } from "../src/authBootstrapModel.js";
import {
  recoveryCheckoutLedgerState,
  recoveryCheckoutReturnIntent,
  watsonCheckoutReturnIntent
} from "../src/checkoutReturnModel.js";

test("unresolved authentication does not open the welcome modal", () => {
  assert.deepEqual(welcomeModalState({
    authResolved: false, user: null, privacyAccepted: false
  }), { pending: true, visible: false });
});

test("accepted privacy dismisses the welcome modal even before authentication", () => {
  assert.equal(welcomeModalState({
    authResolved: true, user: null, privacyAccepted: true
  }).visible, false);
});

test("authenticated Stripe return keeps accepted privacy dismissed", () => {
  assert.equal(welcomeModalState({
    authResolved: true, user: { uid: "user-1" }, privacyAccepted: true
  }).visible, false);
});

test("authenticated users without privacy acceptance are prompted", () => {
  assert.equal(welcomeModalState({
    authResolved: true, user: { uid: "new-user" }, privacyAccepted: false
  }).visible, true);
});

test("successful Archive intent survives a reload after URL cleanup", () => {
  const returned = recoveryCheckoutReturnIntent({
    search: "?view=archive&checkout=success&session_id=cs_live_1",
    saved: { caseId: "case-1", projectId: "case-1", ticketCount: 1 },
    now: 100
  });
  assert.equal(returned.view, "archive");
  assert.equal(returned.checkout, "success");
  assert.equal(returned.sessionId, "cs_live_1");
  assert.deepEqual(recoveryCheckoutReturnIntent({ search: "?view=archive", saved: returned }), returned);
});

test("cancelled checkout restores Archive without claiming success", () => {
  const returned = recoveryCheckoutReturnIntent({
    search: "?view=archive&checkout=cancelled",
    saved: { view: "archive", checkout: "started" }
  });
  assert.equal(returned.view, "archive");
  assert.equal(returned.checkout, "cancelled");
});

test("only the authoritative ledger changes confirmation from pending", () => {
  assert.equal(recoveryCheckoutLedgerState(null), "pending");
  assert.equal(recoveryCheckoutLedgerState({ status: "none" }), "pending");
  assert.equal(recoveryCheckoutLedgerState({ status: "available", availableCapacity: 0 }), "available");
});

test("checkout confirmation waits for the purchased ticket quantity", () => {
  const intent = { ticketCount: 5, availableCapacityBeforePurchase: 0 };
  assert.equal(recoveryCheckoutLedgerState({ status: "available", availableCapacity: 0 }, intent), "pending");
  assert.equal(recoveryCheckoutLedgerState({ status: "available", availableCapacity: 2000 }, intent), "pending");
  assert.equal(recoveryCheckoutLedgerState({ status: "available", availableCapacity: 2500 }, intent), "available");
});

test("WATSON checkout return keeps reports view and success intent", () => {
  const returned = watsonCheckoutReturnIntent({
    search: "?view=reports&checkout=success&session_id=cs_live_w1",
    saved: { view: "reports", checkout: "started", caseId: "case-1", sessionId: "cs_live_w1" },
    now: 100
  });
  assert.equal(returned.view, "reports");
  assert.equal(returned.checkout, "success");
  assert.equal(returned.sessionId, "cs_live_w1");
  assert.deepEqual(watsonCheckoutReturnIntent({ search: "?view=reports", saved: returned }), returned);
});

test("WATSON checkout cancellation stays on reports without claiming success", () => {
  const returned = watsonCheckoutReturnIntent({
    search: "?view=reports&checkout=cancelled",
    saved: { view: "reports", checkout: "started" }
  });
  assert.equal(returned.view, "reports");
  assert.equal(returned.checkout, "cancelled");
});

test("WATSON checkout intent requires the reports view and a terminal checkout value", () => {
  assert.equal(watsonCheckoutReturnIntent({ search: "?checkout=success" }), null);
  assert.equal(watsonCheckoutReturnIntent({ search: "?view=reports&checkout=pending" }), null);
  assert.equal(watsonCheckoutReturnIntent({ search: "", saved: { view: "reports", checkout: "started" } }), null);
});

test("WATSON checkout intent accepts reports workspace in the hash fragment", () => {
  const returned = watsonCheckoutReturnIntent({
    search: "?checkout=success&session_id=cs_live_w2",
    hash: "#workspace=reports",
    now: 100
  });
  assert.equal(returned.view, "reports");
  assert.equal(returned.checkout, "success");
  assert.equal(returned.sessionId, "cs_live_w2");
});

test("WATSON checkout intent supports bare success URL with reports hash", () => {
  const returned = watsonCheckoutReturnIntent({
    search: "?checkout=success&session_id=cs_live_w3",
    hash: "#workspace=reports"
  });
  assert.equal(returned.view, "reports");
  assert.equal(returned.checkout, "success");
});

test("WATSON checkout intent rejects success without reports destination", () => {
  assert.equal(watsonCheckoutReturnIntent({ search: "?checkout=success&session_id=cs_x", hash: "#workspace=evidence" }), null);
  assert.equal(watsonCheckoutReturnIntent({ search: "?checkout=success", hash: "" }), null);
});
