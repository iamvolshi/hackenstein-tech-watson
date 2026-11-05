const Stripe = require("stripe");
const { FieldValue } = require("firebase-admin/firestore");

const PRODUCT_TYPE = "watson_report";
const ENTITLEMENT_SCHEMA_VERSION = 1;

function watsonReportRef(db, uid, caseId) {
  return db.collection("users").doc(uid).collection("watsonReports").doc(caseId);
}

function checkoutCollection(db, uid) {
  return db.collection("users").doc(uid).collection("watsonCheckoutSessions");
}

function assertStripeConfiguration({ secretKey, priceId }) {
  if (!/^sk_(test|live)_/.test(String(secretKey || ""))) {
    throw Object.assign(new Error("Stripe secret key is not configured."), { code: "STRIPE_NOT_CONFIGURED" });
  }
  if (!/^price_[A-Za-z0-9]+$/.test(String(priceId || ""))) {
    throw Object.assign(new Error("WATSON Report Price ID is not configured."), { code: "STRIPE_NOT_CONFIGURED" });
  }
}

function validMetadata(metadata, expected = {}) {
  return metadata?.productType === PRODUCT_TYPE &&
    typeof metadata.userId === "string" &&
    typeof metadata.caseId === "string" &&
    typeof metadata.projectId === "string" &&
    (!expected.userId || metadata.userId === expected.userId) &&
    (!expected.caseId || metadata.caseId === expected.caseId) &&
    (!expected.projectId || metadata.projectId === expected.projectId);
}

async function createCheckout({ db, uid, caseId, projectId, email, secretKey, priceId, appOrigin }) {
  assertStripeConfiguration({ secretKey, priceId });
  const stripe = new Stripe(secretKey);
  const metadata = { productType: PRODUCT_TYPE, userId: uid, projectId, caseId };
  const session = await stripe.checkout.sessions.create({
    mode: "payment",
    line_items: [{ price: priceId, quantity: 1 }],
    allow_promotion_codes: true,
    metadata,
    payment_intent_data: { metadata },
    client_reference_id: uid,
    customer_email: email || undefined,
    success_url: `${appOrigin}/app?view=reports&checkout=success&session_id={CHECKOUT_SESSION_ID}`,
    cancel_url: `${appOrigin}/app?view=reports&checkout=cancelled`
  });
  if (!session.url) throw Object.assign(new Error("Stripe did not return a hosted Checkout URL."), { code: "STRIPE_NO_URL" });
  await checkoutCollection(db, uid).doc(session.id).set({
    type: PRODUCT_TYPE, userId: uid, caseId, projectId,
    stripeCheckoutSessionId: session.id, status: "open", priceId,
    createdAt: FieldValue.serverTimestamp(),
    schemaVersion: ENTITLEMENT_SCHEMA_VERSION
  }, { merge: true });
  return { url: session.url, sessionId: session.id };
}

async function fulfillCheckout({ db, stripe, sessionId, eventId, priceId }) {
  const session = await stripe.checkout.sessions.retrieve(sessionId, { expand: ["line_items"] });
  if (session.metadata?.productType && session.metadata.productType !== PRODUCT_TYPE) {
    return { ignored: true, reason: "different_product" };
  }
  if (session.payment_status !== "paid") throw Object.assign(new Error("Checkout is not paid."), { code: "CHECKOUT_NOT_PAID" });
  const hasExpectedPrice = session?.line_items?.data?.some((item) => item.price?.id === priceId);
  if (!hasExpectedPrice) throw Object.assign(new Error("Checkout Price ID is invalid."), { code: "WRONG_PRICE" });
  if (!validMetadata(session.metadata)) throw Object.assign(new Error("Checkout metadata is invalid."), { code: "INVALID_CHECKOUT_METADATA" });
  const { userId: uid, caseId, projectId } = session.metadata;
  const entitlementRef = watsonReportRef(db, uid, caseId);
  const eventRef = db.collection("stripeWebhookEvents").doc(eventId);
  const sessionRef = checkoutCollection(db, uid).doc(session.id);
  await db.runTransaction(async (transaction) => {
    const [eventSnapshot, entitlementSnapshot, checkoutSnapshot] = await Promise.all([
      transaction.get(eventRef),
      transaction.get(entitlementRef),
      transaction.get(sessionRef)
    ]);
    if (eventSnapshot.exists) return;
    const checkout = checkoutSnapshot.data() || {};
    if (checkoutSnapshot.exists &&
        (checkout.priceId !== priceId || checkout.caseId !== caseId || checkout.projectId !== projectId)) {
      throw Object.assign(new Error("Checkout record does not match Stripe metadata."), { code: "FORGED_CHECKOUT" });
    }
    transaction.create(eventRef, {
      type: "checkout.session.completed", stripeEventId: eventId,
      stripeCheckoutSessionId: session.id, processedAt: FieldValue.serverTimestamp(),
      schemaVersion: ENTITLEMENT_SCHEMA_VERSION
    });
    if (entitlementSnapshot.exists) {
      transaction.set(entitlementRef, {
        status: "paid",
        stripeSessionId: session.id,
        stripePaymentIntentId: String(session.payment_intent),
        priceId,
        updatedAt: FieldValue.serverTimestamp()
      }, { merge: true });
      return;
    }
    transaction.set(entitlementRef, {
      type: PRODUCT_TYPE, status: "paid", userId: uid, projectId, caseId,
      stripeSessionId: session.id,
      stripePaymentIntentId: String(session.payment_intent),
      priceId,
      createdAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp(),
      schemaVersion: ENTITLEMENT_SCHEMA_VERSION
    });
    if (checkoutSnapshot.exists) {
      transaction.update(sessionRef, { status: "paid", paidAt: FieldValue.serverTimestamp(), stripeEventId: eventId });
    }
  });
  return { fulfilled: true, uid, entitlementId: entitlementRef.id };
}

async function entitlementStatus({ db, uid, caseId }) {
  const snapshot = await watsonReportRef(db, uid, caseId).get();
  const data = snapshot.exists ? snapshot.data() : null;
  return {
    type: PRODUCT_TYPE,
    caseId,
    status: data?.status === "paid" ? "paid" : "none",
    paid: data?.status === "paid"
  };
}

async function handleStripeEvent({ db, stripe, event, priceId }) {
  if (event.type === "checkout.session.completed" || event.type === "checkout.session.async_payment_succeeded") {
    return fulfillCheckout({ db, stripe, sessionId: event.data.object.id, eventId: event.id, priceId });
  }
  return { ignored: true, reason: "unsupported_event" };
}

module.exports = {
  PRODUCT_TYPE, ENTITLEMENT_SCHEMA_VERSION,
  assertStripeConfiguration, validMetadata,
  watsonReportRef, createCheckout, fulfillCheckout, entitlementStatus, handleStripeEvent
};
