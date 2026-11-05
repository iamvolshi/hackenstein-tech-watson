const Stripe = require("stripe");
const fs = require("fs");
const path = require("path");
const { createCheckout, fulfillCheckout, handleStripeEvent } = require("../premiumUnlockPayments");

describe("Premium Unlock payment contract", () => {
  test("requires valid Stripe secret and Price ID when creating checkout", () => {
    expect(() => createCheckout({
      uid: "test", secretKey: "sk_test_example",
      priceId: "price_123ABC", appOrigin: "http://localhost"
    })).rejects.toThrow();
  });

  test("fulfillCheckout rejects unpurchased session", async () => {
    const stripe = new Stripe("sk_test_placeholder");
    stripe.checkout = { sessions: { retrieve: jest.fn().mockResolvedValue({ payment_status: "unpaid" }) } };
    await expect(fulfillCheckout({
      db: {}, stripe, sessionId: "cs_test", eventId: "evt_1", priceId: "price_test"
    })).rejects.toThrow("Checkout is not paid");
  });

  test("fulfillCheckout rejects wrong Price ID", async () => {
    const stripe = new Stripe("sk_test_placeholder");
    stripe.checkout = {
      sessions: { retrieve: jest.fn().mockResolvedValue({
        payment_status: "paid",
        line_items: { data: [{ price: { id: "price_wrong" } }] }
      }) }
    };
    await expect(fulfillCheckout({
      db: {}, stripe, sessionId: "cs_test", eventId: "evt_2", priceId: "price_expected"
    })).rejects.toThrow("Price ID");
  });

  test("fulfillCheckout rejects missing userId in metadata", async () => {
    const stripe = new Stripe("sk_test_placeholder");
    stripe.checkout = {
      sessions: { retrieve: jest.fn().mockResolvedValue({
        payment_status: "paid",
        line_items: { data: [{ price: { id: "price_test" } }] },
        metadata: { productType: "premium_unlock" }
      }) }
    };
    await expect(fulfillCheckout({
      db: {}, stripe, sessionId: "cs_test", eventId: "evt_3", priceId: "price_test"
    })).rejects.toThrow("metadata");
  });

  test("fulfillCheckout rejects null metadata", async () => {
    const stripe = new Stripe("sk_test_placeholder");
    stripe.checkout = {
      sessions: { retrieve: jest.fn().mockResolvedValue({
        payment_status: "paid",
        line_items: { data: [{ price: { id: "price_test" } }] },
        metadata: null
      }) }
    };
    await expect(fulfillCheckout({
      db: {}, stripe, sessionId: "cs_test", eventId: "evt_4", priceId: "price_test"
    })).rejects.toThrow();
  });

  test("fulfillCheckout skips sessions belonging to another product", async () => {
    const stripe = new Stripe("sk_test_placeholder");
    stripe.checkout = {
      sessions: { retrieve: jest.fn().mockResolvedValue({
        payment_status: "paid",
        line_items: { data: [{ price: { id: "price_test" } }] },
        metadata: { productType: "watson_report", userId: "user_a", caseId: "case_x", projectId: "proj_p" }
      }) }
    };
    await expect(fulfillCheckout({
      db: {}, stripe, sessionId: "cs_test", eventId: "evt_5", priceId: "price_test"
    })).resolves.toEqual({ ignored: true, reason: "different_product" });
  });

  test("Checkout enables promotion codes and uses current Premium Unlock copy", () => {
    const source = fs.readFileSync(path.resolve(__dirname, "../premiumUnlockPayments.js"), "utf8");
    expect(source).toContain("allow_promotion_codes: true");
    expect(source).toContain("line_items: [{ price: priceId, quantity: 1 }]");
    expect(source).toContain("const metadata = { userId: uid, productType: PRODUCT_TYPE }");
    expect(source).toContain("success_url: `${appOrigin}/app?view=reports&checkout=success&session_id={CHECKOUT_SESSION_ID}`");
  });

  test("Stripe signature verification accepts the raw signed body and rejects tampering", () => {
    const secret = "whsec_test_secret";
    const payload = JSON.stringify({
      id: "evt_test", object: "event", type: "checkout.session.completed",
      data: { object: { id: "cs_test" } }
    });
    const header = Stripe.webhooks.generateTestHeaderString({ payload, secret });
    expect(Stripe.webhooks.constructEvent(payload, header, secret).id).toBe("evt_test");
    expect(() => Stripe.webhooks.constructEvent(`${payload} `, header, secret)).toThrow();
  });

  test("unsupported and failed asynchronous events never fulfill", async () => {
    const db = {};
    const stripe = {};
    await expect(handleStripeEvent({
      db, stripe,
      event: { id: "evt_a", type: "checkout.session.async_payment_failed", data: { object: {} } },
      priceId: "price_expected"
    })).resolves.toEqual({ ignored: true, reason: "unsupported_event" });
    await expect(handleStripeEvent({
      db, stripe,
      event: { id: "evt_b", type: "customer.created", data: { object: {} } },
      priceId: "price_expected"
    })).resolves.toEqual({ ignored: true, reason: "unsupported_event" });
  });
});
