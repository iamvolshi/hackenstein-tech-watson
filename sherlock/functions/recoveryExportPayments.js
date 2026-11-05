const Stripe = require("stripe");
const { randomUUID } = require("crypto");
const { FieldValue, Timestamp } = require("firebase-admin/firestore");
const { grantTickets, ledgerStatus, TICKET_CAPACITY } = require("./recoveryTicketLedger");

const PRODUCT_TYPE = "recovery_ticket";
const LEGACY_PROJECT_ID = "project_sherlock_live";
const ENTITLEMENT_SCHEMA_VERSION = 1;
const CHECKOUT_LOCK_MS = 30 * 60 * 1000;
const CHECKOUT_SCHEMA_VERSION = 2;
const ENTITLEMENT_STATUSES = new Set(["available", "reserved", "consumed", "refunded", "revoked"]);

function entitlementCollection(db, uid) {
  return db.collection("users").doc(uid).collection("exportEntitlements");
}

function checkoutCollection(db, uid) {
  return db.collection("users").doc(uid).collection("exportCheckoutSessions");
}

function caseCheckoutRef(db, uid, caseId) {
  return db.collection("users").doc(uid).collection("exportCheckoutLocks").doc(caseId);
}

function caseEntitlementRef(db, uid, caseId) {
  return db.collection("users").doc(uid).collection("exportEntitlementCases").doc(caseId);
}

function assertStripeConfiguration({ secretKey, priceId }) {
  if (!/^sk_(test|live)_/.test(String(secretKey || ""))) {
    throw Object.assign(new Error("Stripe secret key is not configured."), { code: "STRIPE_NOT_CONFIGURED" });
  }
  if (!/^price_[A-Za-z0-9]+$/.test(String(priceId || ""))) {
    throw Object.assign(new Error("Recovery Export Price ID is not configured."), { code: "STRIPE_NOT_CONFIGURED" });
  }
}

function validMetadata(metadata, expected = {}) {
  const validRelationship = metadata?.projectId === metadata?.caseId ||
    metadata?.projectId === LEGACY_PROJECT_ID;
  return metadata?.productType === PRODUCT_TYPE &&
    typeof metadata.userId === "string" &&
    typeof metadata.caseId === "string" &&
    validRelationship &&
    (!expected.userId || metadata.userId === expected.userId) &&
    (!expected.caseId || metadata.caseId === expected.caseId) &&
    (!expected.projectId || metadata.projectId === expected.projectId);
}

function checkoutHasExpectedPrice(session, priceId) {
  const items = session?.line_items?.data || [];
  return items.length === 1 &&
    items[0]?.price?.id === priceId &&
    Number(items[0]?.quantity || 0) === Number(session.metadata?.ticketCount || 0);
}

async function entitlementStatus({ db, uid, caseId, projectId, canonicalTotal = 0 }) {
  if (!caseId || (projectId !== caseId && projectId !== LEGACY_PROJECT_ID)) {
    throw Object.assign(new Error("A valid case is required."), { code: "INVALID_CASE" });
  }
  const pointerSnapshot = await caseEntitlementRef(db, uid, caseId).get();
  const pointer = pointerSnapshot.exists ? pointerSnapshot.data() : null;
  const tickets = await ledgerStatus({ db, uid, caseId, canonicalTotal });
  const status = tickets.availableCapacity > 0 ? "available" :
    ENTITLEMENT_STATUSES.has(pointer?.status) ? pointer.status : "none";
  return {
    type: PRODUCT_TYPE,
    caseId,
    projectId,
    status,
    entitlementId: pointer?.entitlementId || null,
    ticketCapacity: TICKET_CAPACITY,
    ...tickets
  };
}

async function claimCheckoutLock({ db, uid, caseId, projectId, ticketCount, now = Date.now() }) {
  const lockRef = caseCheckoutRef(db, uid, caseId);
  const pointerRef = caseEntitlementRef(db, uid, caseId);
  const nonce = randomUUID();
  return db.runTransaction(async (transaction) => {
    const [pointerSnapshot, lockSnapshot] = await Promise.all([
      transaction.get(pointerRef),
      transaction.get(lockRef)
    ]);
    const lock = lockSnapshot.exists ? lockSnapshot.data() : null;
    if (lock?.status === "open" &&
        Number(lock.expiresAt?.toMillis?.() || 0) > now &&
        lock.url &&
        Number(lock.ticketCount || 0) === ticketCount &&
        Number(lock.checkoutSchemaVersion || 0) === CHECKOUT_SCHEMA_VERSION) {
      return { existing: true, url: lock.url };
    }
    if (lock?.status === "creating" && Number(lock.expiresAt?.toMillis?.() || 0) > now) {
      throw Object.assign(new Error("Checkout is already being prepared."), { code: "CHECKOUT_IN_PROGRESS" });
    }
    transaction.set(lockRef, {
      type: PRODUCT_TYPE, userId: uid, caseId, projectId, nonce,
      ticketCount, checkoutSchemaVersion: CHECKOUT_SCHEMA_VERSION,
      status: "creating", createdAt: Timestamp.fromMillis(now),
      expiresAt: Timestamp.fromMillis(now + CHECKOUT_LOCK_MS),
      schemaVersion: ENTITLEMENT_SCHEMA_VERSION
    });
    return { existing: false, nonce, lockRef };
  });
}

async function createCheckout({ db, uid, caseId, projectId, ticketCount = 1, email, secretKey, priceId, appOrigin }) {
  assertStripeConfiguration({ secretKey, priceId });
  ticketCount = Math.floor(Number(ticketCount || 0));
  if (ticketCount < 1 || ticketCount > 20) throw Object.assign(new Error("Purchase between 1 and 20 Recovery Tickets."), { code: "INVALID_TICKET_COUNT" });
  const claim = await claimCheckoutLock({ db, uid, caseId, projectId, ticketCount });
  if (claim.existing) return { url: claim.url };
  const stripe = new Stripe(secretKey);
  const metadata = { userId: uid, caseId, projectId, productType: PRODUCT_TYPE, ticketCount: String(ticketCount) };
  try {
    const session = await stripe.checkout.sessions.create({
      mode: "payment",
      line_items: [{ price: priceId, quantity: ticketCount }],
      allow_promotion_codes: true,
      custom_text: {
        submit: {
          message: "Each Recovery Ticket exports up to 500 previously undelivered artifacts. Multiple tickets support larger archives; delivered artifacts are not charged again."
        }
      },
      metadata,
      payment_intent_data: { metadata },
      client_reference_id: uid,
      customer_email: email || undefined,
      success_url: `${appOrigin}/app?view=archive&checkout=success&session_id={CHECKOUT_SESSION_ID}`,
      cancel_url: `${appOrigin}/app?view=archive&checkout=cancelled`
    }, { idempotencyKey: `recovery-export-${uid}-${caseId}-${claim.nonce}` });
    if (!session.url) throw new Error("Stripe did not return a hosted Checkout URL.");
    const sessionRef = checkoutCollection(db, uid).doc(session.id);
    await db.runTransaction(async (transaction) => {
      const lock = await transaction.get(claim.lockRef);
      if (!lock.exists || lock.data().nonce !== claim.nonce) {
        throw Object.assign(new Error("Checkout lock changed before completion."), { code: "STALE_CHECKOUT" });
      }
      transaction.set(sessionRef, {
        type: PRODUCT_TYPE, userId: uid, caseId, projectId,
        stripeCheckoutSessionId: session.id, status: "open",
        priceId, ticketCount, artifactCapacity: ticketCount * TICKET_CAPACITY, createdAt: FieldValue.serverTimestamp(),
        checkoutSchemaVersion: CHECKOUT_SCHEMA_VERSION,
        expiresAt: Timestamp.fromMillis(session.expires_at * 1000),
        schemaVersion: ENTITLEMENT_SCHEMA_VERSION
      });
      transaction.update(claim.lockRef, {
        status: "open", sessionId: session.id, url: session.url,
        ticketCount, checkoutSchemaVersion: CHECKOUT_SCHEMA_VERSION,
        expiresAt: Timestamp.fromMillis(session.expires_at * 1000),
        updatedAt: FieldValue.serverTimestamp()
      });
    });
    return { url: session.url };
  } catch (error) {
    await claim.lockRef.delete().catch(() => {});
    throw error;
  }
}

async function fulfillCheckout({ db, stripe, sessionId, eventId, priceId }) {
  const session = await stripe.checkout.sessions.retrieve(sessionId, { expand: ["line_items"] });
  if (session.metadata?.productType && session.metadata.productType !== PRODUCT_TYPE) {
    return { ignored: true, reason: "different_product" };
  }
  if (session.payment_status !== "paid") throw Object.assign(new Error("Checkout is not paid."), { code: "CHECKOUT_NOT_PAID" });
  if (!validMetadata(session.metadata)) throw Object.assign(new Error("Checkout metadata is invalid."), { code: "INVALID_CHECKOUT_METADATA" });
  if (!checkoutHasExpectedPrice(session, priceId)) throw Object.assign(new Error("Checkout Price ID is invalid."), { code: "WRONG_PRICE" });
  const { userId: uid, caseId, projectId } = session.metadata;
  const ticketCount = Math.floor(Number(session.metadata.ticketCount || 0));
  if (ticketCount < 1 || ticketCount > 20) throw Object.assign(new Error("Ticket quantity is invalid."), { code: "INVALID_TICKET_COUNT" });
  const sessionRef = checkoutCollection(db, uid).doc(session.id);
  const entitlementRef = entitlementCollection(db, uid).doc(`recovery_export_${session.id}`);
  const eventRef = db.collection("stripeWebhookEvents").doc(eventId);
  const mappingRef = db.collection("stripePaymentMappings").doc(String(session.payment_intent));
  await db.runTransaction(async (transaction) => {
    const [eventSnapshot, checkoutSnapshot, caseSnapshot, projectSnapshot, entitlementSnapshot] = await Promise.all([
      transaction.get(eventRef),
      transaction.get(sessionRef),
      transaction.get(db.collection("users").doc(uid).collection("cases").doc(caseId)),
      transaction.get(db.collection("users").doc(uid).collection("projects").doc(projectId)),
      transaction.get(entitlementRef)
    ]);
    if (eventSnapshot.exists) return;
    const checkout = checkoutSnapshot.data() || {};
    if (!checkoutSnapshot.exists || checkout.type !== PRODUCT_TYPE || checkout.userId !== uid ||
        checkout.caseId !== caseId || checkout.projectId !== projectId || checkout.priceId !== priceId) {
      throw Object.assign(new Error("Checkout record does not match Stripe metadata."), { code: "FORGED_CHECKOUT" });
    }
    const caseData = caseSnapshot.data() || {};
    const projectData = projectSnapshot.data() || {};
    const canonicalRelationship = projectId === caseId &&
      projectSnapshot.exists &&
      projectData.ownerId === uid &&
      projectData.caseId === caseId;
    const historicalRelationship = projectId === LEGACY_PROJECT_ID &&
      !("projectId" in caseData) &&
      !("schemaVersion" in caseData);
    if (!caseSnapshot.exists || caseData.owner !== uid ||
        (!canonicalRelationship && !historicalRelationship)) {
      throw Object.assign(new Error("Checkout relationship is invalid."), { code: "FORGED_CASE" });
    }
    transaction.create(eventRef, {
      type: "checkout.session.completed", stripeEventId: eventId,
      stripeCheckoutSessionId: session.id, processedAt: FieldValue.serverTimestamp(),
      schemaVersion: ENTITLEMENT_SCHEMA_VERSION
    });
    if (entitlementSnapshot.exists) {
      if (entitlementSnapshot.data().stripePaymentIntentId !== String(session.payment_intent)) {
        throw Object.assign(new Error("Existing entitlement does not match this payment."), { code: "ENTITLEMENT_COLLISION" });
      }
      return;
    }
    transaction.create(entitlementRef, {
      type: PRODUCT_TYPE, status: "available", userId: uid, caseId, projectId,
      ticketCount, artifactCapacity: ticketCount * TICKET_CAPACITY,
      stripeCheckoutSessionId: session.id,
      stripePaymentIntentId: String(session.payment_intent),
      stripeEventId: eventId, purchasedAt: FieldValue.serverTimestamp(),
      reservedAt: null, consumedAt: null, exportJobId: null,
      schemaVersion: ENTITLEMENT_SCHEMA_VERSION
    });
    transaction.set(caseEntitlementRef(db, uid, caseId), {
      type: PRODUCT_TYPE, status: "available", userId: uid, caseId, projectId,
      entitlementId: entitlementRef.id,
      availableCapacity: FieldValue.increment(ticketCount * TICKET_CAPACITY),
      purchasedTickets: FieldValue.increment(ticketCount),
      updatedAt: FieldValue.serverTimestamp(),
      schemaVersion: ENTITLEMENT_SCHEMA_VERSION
    }, { merge: true });
    await grantTickets({
      transaction, db, uid, caseId, projectId, ticketCount, sourceId: entitlementRef.id
    });
    transaction.set(mappingRef, {
      userId: uid, entitlementId: entitlementRef.id, caseId, projectId,
      schemaVersion: ENTITLEMENT_SCHEMA_VERSION
    });
    transaction.update(sessionRef, { status: "paid", paidAt: FieldValue.serverTimestamp(), stripeEventId: eventId });
    transaction.set(caseCheckoutRef(db, uid, caseId), { status: "fulfilled", updatedAt: FieldValue.serverTimestamp() }, { merge: true });
  });
  return { fulfilled: true, uid, entitlementId: entitlementRef.id, ticketCount, artifactCapacity: ticketCount * TICKET_CAPACITY };
}

async function markRefunded({ db, paymentIntentId, eventId }) {
  const eventRef = db.collection("stripeWebhookEvents").doc(eventId);
  const mappingRef = db.collection("stripePaymentMappings").doc(String(paymentIntentId));
  await db.runTransaction(async (transaction) => {
    const [eventSnapshot, mappingSnapshot] = await Promise.all([
      transaction.get(eventRef), transaction.get(mappingRef)
    ]);
    if (eventSnapshot.exists) return;
    if (!mappingSnapshot.exists) throw Object.assign(new Error("Payment mapping was not found."), { code: "PAYMENT_NOT_FOUND" });
    const mapping = mappingSnapshot.data();
    const entitlementRef = entitlementCollection(db, mapping.userId).doc(mapping.entitlementId);
    const entitlementSnapshot = await transaction.get(entitlementRef);
    if (!entitlementSnapshot.exists) throw Object.assign(new Error("Entitlement was not found."), { code: "ENTITLEMENT_NOT_FOUND" });
    transaction.create(eventRef, {
      type: "charge.refunded", stripeEventId: eventId,
      processedAt: FieldValue.serverTimestamp(), schemaVersion: ENTITLEMENT_SCHEMA_VERSION
    });
    transaction.update(entitlementRef, {
      status: "refunded", refundedAt: FieldValue.serverTimestamp(),
      refundEventId: eventId
    });
    transaction.set(caseEntitlementRef(db, mapping.userId, mapping.caseId), {
      status: "refunded", updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });
  });
  return { refunded: true };
}

async function handleStripeEvent({ db, stripe, event, priceId }) {
  if (event.type === "checkout.session.completed" || event.type === "checkout.session.async_payment_succeeded") {
    return fulfillCheckout({ db, stripe, sessionId: event.data.object.id, eventId: event.id, priceId });
  }
  if (event.type === "charge.refunded") {
    return markRefunded({ db, paymentIntentId: event.data.object.payment_intent, eventId: event.id });
  }
  if (event.type === "checkout.session.async_payment_failed") {
    return { ignored: true, reason: "payment_failed" };
  }
  return { ignored: true, reason: "unsupported_event" };
}

module.exports = {
  PRODUCT_TYPE, LEGACY_PROJECT_ID, ENTITLEMENT_SCHEMA_VERSION, CHECKOUT_SCHEMA_VERSION, ENTITLEMENT_STATUSES,
  assertStripeConfiguration, validMetadata, checkoutHasExpectedPrice,
  entitlementStatus, claimCheckoutLock, createCheckout,
  fulfillCheckout, markRefunded, handleStripeEvent
};
