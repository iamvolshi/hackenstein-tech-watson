const Stripe = require("stripe");
const fs = require("fs");
const path = require("path");
const {
  PRODUCT_TYPE,
  ENTITLEMENT_SCHEMA_VERSION,
  createCheckout,
  fulfillCheckout,
  entitlementStatus,
  handleStripeEvent,
  watsonReportRef
} = require("../watsonReportPayments");

function makeRef(db, pathString) {
  const segments = pathString.split("/").filter(Boolean);
  let node = db._root || { parent: null, key: null, data: null, children: new Map() };
  if (!db._root) db._root = node;
  for (let i = 0; i < segments.length; i++) {
    let child = node.children.get(segments[i]);
    if (!child) { child = { parent: node, key: segments[i], data: null, children: new Map() }; node.children.set(segments[i], child); }
    node = child;
  }
  const ref = {
    id: node.key,
    path: pathString,
    _node: node,
    exists: () => node.data != null,
    get: async () => ({ exists: node.data != null, data: () => node.data }),
    set: async (data) => { node.data = data; },
    update: async (patch) => { node.data = { ...(node.data || {}), ...patch }; },
    collection(sub) {
      return {
        doc(subId) {
          return makeRef(db, `${pathString}/${sub}/${subId}`);
        }
      };
    }
  };
  db._refs = db._refs || new Map();
  db._refs.set(pathString, ref);
  return ref;
}

function makeDb() {
  const db = {
    _root: null,
    _refs: new Map(),
    collection(collectionPath) {
      return {
        doc(id) {
          return makeRef(db, `${collectionPath}/${id}`);
        }
      };
    },
    runTransaction(fn) {
      const transaction = {
        get: async (ref) => ({ exists: ref._node.data != null, data: () => ref._node.data }),
        create: async (ref, data) => { ref._node.data = data; },
        set: async (ref, data) => { ref._node.data = data; },
        update: async (ref, patch) => { ref._node.data = { ...(ref._node.data || {}), ...patch }; }
      };
      return fn(transaction);
    }
  };
  return db;
}

jest.mock("stripe", () => {
  const MockStripe = jest.fn().mockImplementation(() => ({
    checkout: {
      sessions: {
        create: jest.fn().mockResolvedValue({ id: "cs_test", url: "https://checkout.stripe.com/c/pay/cs_test" }),
        retrieve: jest.fn().mockResolvedValue({ payment_status: "unpaid" })
      }
    }
  }));
  MockStripe.webhooks = { generateTestHeaderString: jest.fn(), constructEvent: jest.fn() };
  return MockStripe;
});

describe("WATSON Report payment contract", () => {
  test("product contract constants are fixed", () => {
    expect(PRODUCT_TYPE).toBe("watson_report");
    expect(ENTITLEMENT_SCHEMA_VERSION).toBe(1);
  });

  test("requires valid Stripe secret and WATSON Report Price ID when creating checkout", async () => {
    await expect(createCheckout({
      db: makeDb(), uid: "test", caseId: "case_1", projectId: "proj_1",
      secretKey: "bad-key", priceId: "price_123ABC", appOrigin: "http://localhost"
    })).rejects.toThrow("Stripe secret key is not configured");
    await expect(createCheckout({
      db: makeDb(), uid: "test", caseId: "case_1", projectId: "proj_1",
      secretKey: "sk_test_example", priceId: "not-a-price", appOrigin: "http://localhost"
    })).rejects.toThrow("WATSON Report Price ID is not configured");
  });

  test("entitlement lives at users/{uid}/watsonReports/{caseId}", () => {
    const db = makeDb();
    expect(watsonReportRef(db, "user_a", "case_x").path).toBe("users/user_a/watsonReports/case_x");
  });

  test("createCheckout returns a hosted URL and records an open session", async () => {
    const db = makeDb();
    const result = await createCheckout({
      db, uid: "user_a", caseId: "case_x", projectId: "proj_p",
      secretKey: "sk_test_placeholder", priceId: "price_abc", appOrigin: "https://sherlock-xprize.web.app"
    });
    expect(result).toEqual({ url: "https://checkout.stripe.com/c/pay/cs_test", sessionId: "cs_test" });
    const created = Stripe.mock.results[0].value.checkout.sessions.create.mock.calls[0][0];
    expect(created.metadata).toEqual({ productType: "watson_report", userId: "user_a", projectId: "proj_p", caseId: "case_x" });
    expect(created.mode).toBe("payment");
    expect(created.line_items).toEqual([{ price: "price_abc", quantity: 1 }]);
    expect(created.allow_promotion_codes).toBe(true);
    expect(created.success_url).toBe("https://sherlock-xprize.web.app/app?view=reports&checkout=success&session_id={CHECKOUT_SESSION_ID}");
    expect(created.cancel_url).toBe("https://sherlock-xprize.web.app/app?view=reports&checkout=cancelled");
    expect(db._refs.get("users/user_a/watsonCheckoutSessions/cs_test")._node.data).toMatchObject({
      type: "watson_report", userId: "user_a", caseId: "case_x", projectId: "proj_p",
      stripeCheckoutSessionId: "cs_test", status: "open", priceId: "price_abc"
    });
  });

  test("fulfillCheckout rejects unpurchased session", async () => {
    const stripe = new Stripe("sk_test_placeholder");
    stripe.checkout.sessions.retrieve.mockResolvedValue({ payment_status: "unpaid" });
    await expect(fulfillCheckout({
      db: makeDb(), stripe, sessionId: "cs_test", eventId: "evt_1", priceId: "price_expected"
    })).rejects.toThrow("Checkout is not paid");
  });

  test("fulfillCheckout rejects wrong Price ID", async () => {
    const stripe = new Stripe("sk_test_placeholder");
    stripe.checkout.sessions.retrieve.mockResolvedValue({
      payment_status: "paid",
      line_items: { data: [{ price: { id: "price_wrong" } }] }
    });
    await expect(fulfillCheckout({
      db: makeDb(), stripe, sessionId: "cs_test", eventId: "evt_2", priceId: "price_expected"
    })).rejects.toThrow("Price ID");
  });

  test("fulfillCheckout skips sessions belonging to another product", async () => {
    const stripe = new Stripe("sk_test_placeholder");
    stripe.checkout.sessions.retrieve.mockResolvedValue({
      payment_status: "paid",
      line_items: { data: [{ price: { id: "price_test" } }] },
      metadata: { productType: "recovery_ticket", userId: "user_a", caseId: "case_x", projectId: "proj_p" }
    });
    const db = makeDb();
    await expect(fulfillCheckout({
      db, stripe, sessionId: "cs_test", eventId: "evt_foreign", priceId: "price_test"
    })).resolves.toEqual({ ignored: true, reason: "different_product" });
    expect(db._refs.has("users/user_a/watsonReports/case_x")).toBe(false);
  });

  test("fulfillCheckout skips premium sessions without writing entitlement", async () => {
    const stripe = new Stripe("sk_test_placeholder");
    stripe.checkout.sessions.retrieve.mockResolvedValue({
      payment_status: "paid",
      line_items: { data: [{ price: { id: "price_test" } }] },
      metadata: { productType: "premium_unlock", userId: "user_a" }
    });
    const db = makeDb();
    await expect(fulfillCheckout({
      db, stripe, sessionId: "cs_test", eventId: "evt_premium", priceId: "price_test"
    })).resolves.toEqual({ ignored: true, reason: "different_product" });
    expect(db._refs.has("stripeWebhookEvents/evt_premium")).toBe(false);
  });

  test("fulfillCheckout rejects invalid metadata", async () => {
    const stripe = new Stripe("sk_test_placeholder");
    stripe.checkout.sessions.retrieve.mockResolvedValue({
      payment_status: "paid",
      line_items: { data: [{ price: { id: "price_test" } }] },
      metadata: { productType: "watson_report", userId: "user_a" }
    });
    await expect(fulfillCheckout({
      db: makeDb(), stripe, sessionId: "cs_test", eventId: "evt_3", priceId: "price_test"
    })).rejects.toThrow("metadata");
  });

  test("fulfillCheckout writes a paid entitlement transaction", async () => {
    const stripe = new Stripe("sk_test_placeholder");
    stripe.checkout.sessions.retrieve.mockResolvedValue({
      id: "cs_test",
      payment_status: "paid",
      payment_intent: "pi_test",
      line_items: { data: [{ price: { id: "price_test" } }] },
      metadata: { productType: "watson_report", userId: "user_a", projectId: "proj_p", caseId: "case_x" }
    });
    const db = makeDb();
    const result = await fulfillCheckout({
      db, stripe, sessionId: "cs_test", eventId: "evt_10", priceId: "price_test"
    });
    expect(result).toEqual({ fulfilled: true, uid: "user_a", entitlementId: "case_x" });
    expect(db._refs.get("stripeWebhookEvents/evt_10")._node.data).toMatchObject({
      type: "checkout.session.completed", stripeEventId: "evt_10", stripeCheckoutSessionId: "cs_test"
    });
    expect(db._refs.get("users/user_a/watsonReports/case_x")._node.data).toMatchObject({
      type: "watson_report", status: "paid", userId: "user_a", projectId: "proj_p", caseId: "case_x",
      stripeSessionId: "cs_test", stripePaymentIntentId: "pi_test", priceId: "price_test"
    });
  });

  test("fulfillCheckout is idempotent for an already processed event", async () => {
    const stripe = new Stripe("sk_test_placeholder");
    stripe.checkout.sessions.retrieve.mockResolvedValue({
      payment_status: "paid",
      payment_intent: "pi_test",
      line_items: { data: [{ price: { id: "price_test" } }] },
      metadata: { productType: "watson_report", userId: "user_a", projectId: "proj_p", caseId: "case_x" }
    });
    const db = makeDb();
    const eventRef = makeRef(db, "stripeWebhookEvents/evt_dup");
    eventRef._node.data = { processedAt: true };
    const result = await fulfillCheckout({
      db, stripe, sessionId: "cs_test", eventId: "evt_dup", priceId: "price_test"
    });
    expect(result).toEqual({ fulfilled: true, uid: "user_a", entitlementId: "case_x" });
    expect(db._refs.get("users/user_a/watsonReports/case_x")._node.data).toBeNull();
  });

  test("entitlementStatus reports none when no entitlement exists", async () => {
    const db = makeDb();
    await expect(entitlementStatus({ db, uid: "user_a", caseId: "case_x" })).resolves.toEqual({
      type: "watson_report", caseId: "case_x", status: "none", paid: false
    });
  });

  test("entitlementStatus reports paid when entitlement is paid", async () => {
    const db = makeDb();
    makeRef(db, "users/user_a/watsonReports/case_x")._node.data = { status: "paid" };
    await expect(entitlementStatus({ db, uid: "user_a", caseId: "case_x" })).resolves.toEqual({
      type: "watson_report", caseId: "case_x", status: "paid", paid: true
    });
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

  test("Checkout creation path requires valid config and uses WATSON copy", () => {
    const source = fs.readFileSync(path.resolve(__dirname, "../watsonReportPayments.js"), "utf8");
    expect(source).toContain("allow_promotion_codes: true");
    expect(source).toContain("line_items: [{ price: priceId, quantity: 1 }]");
    expect(source).toContain("const metadata = { productType: PRODUCT_TYPE, userId: uid, projectId, caseId }");
    expect(source).toContain("success_url: `${appOrigin}/app?view=reports&checkout=success&session_id={CHECKOUT_SESSION_ID}`");
  });
});
