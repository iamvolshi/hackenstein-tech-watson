const Stripe = require("stripe");
const { FieldValue } = require("firebase-admin/firestore");

const PRODUCT_TYPE = "premium_unlock";

async function createCheckout({ uid, email, secretKey, priceId, appOrigin }) {
  const stripe = new Stripe(secretKey);
  const metadata = { userId: uid, productType: PRODUCT_TYPE };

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
  return { url: session.url, sessionId: session.id };
}

async function fulfillCheckout({ db, stripe, sessionId, eventId, priceId }) {
  const session = await stripe.checkout.sessions.retrieve(sessionId, { expand: ["line_items"] });
  if (session.metadata?.productType && session.metadata.productType !== PRODUCT_TYPE) {
    return { ignored: true, reason: "different_product" };
  }
  if (session.payment_status !== "paid") throw Object.assign(new Error("Checkout is not paid."), { code: "CHECKOUT_NOT_PAID" });

  const hasExpectedPrice = session?.line_items?.data?.some(item => item.price?.id === priceId);
  if (!hasExpectedPrice) throw Object.assign(new Error("Checkout Price ID is invalid."), { code: "WRONG_PRICE" });

  const { userId: uid } = session.metadata;
  if (!uid) throw Object.assign(new Error("Checkout metadata is invalid."), { code: "INVALID_CHECKOUT_METADATA" });

  const eventRef = db.collection("stripeWebhookEvents").doc(eventId);
  const userRef = db.collection("users").doc(uid);

  await db.runTransaction(async (transaction) => {
    const eventSnapshot = await transaction.get(eventRef);
    if (eventSnapshot.exists) return;

    transaction.create(eventRef, {
      type: "checkout.session.completed",
      stripeEventId: eventId,
      stripeCheckoutSessionId: session.id,
      processedAt: FieldValue.serverTimestamp(),
      schemaVersion: 1
    });

    transaction.set(userRef, { tier: "premium" }, { merge: true });
  });

  return { fulfilled: true, uid };
}

async function handleStripeEvent({ db, stripe, event, priceId }) {
  if (event.type === "checkout.session.completed" || event.type === "checkout.session.async_payment_succeeded") {
    return fulfillCheckout({ db, stripe, sessionId: event.data.object.id, eventId: event.id, priceId });
  }
  return { ignored: true, reason: "unsupported_event" };
}

module.exports = { createCheckout, fulfillCheckout, handleStripeEvent };
