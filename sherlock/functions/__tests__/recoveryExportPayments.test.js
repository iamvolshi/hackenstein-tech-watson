const Stripe = require("stripe");
const fs = require("fs");
const path = require("path");
const {
  PRODUCT_TYPE,
  LEGACY_PROJECT_ID,
  CHECKOUT_SCHEMA_VERSION,
  ENTITLEMENT_STATUSES,
  assertStripeConfiguration,
  validMetadata,
  checkoutHasExpectedPrice,
  handleStripeEvent
} = require("../recoveryExportPayments");

describe("Recovery Export payment contract", () => {
  test("is a durable Recovery Ticket entitlement, not a time window", () => {
    expect(PRODUCT_TYPE).toBe("recovery_ticket");
    expect([...ENTITLEMENT_STATUSES]).toEqual([
      "available", "reserved", "consumed", "refunded", "revoked"
    ]);
    expect(ENTITLEMENT_STATUSES.has("active_30_days")).toBe(false);
  });

  test("requires configured Stripe secret and exact Price ID shapes", () => {
    expect(() => assertStripeConfiguration({
      secretKey: "sk_test_example",
      priceId: "price_123ABC"
    })).not.toThrow();
    expect(() => assertStripeConfiguration({
      secretKey: "pk_test_public",
      priceId: "price_123ABC"
    })).toThrow("secret key");
    expect(() => assertStripeConfiguration({
      secretKey: "sk_test_example",
      priceId: "prod_wrong"
    })).toThrow("Price ID");
  });

  test("rejects forged or cross-case metadata", () => {
    const metadata = {
      productType: PRODUCT_TYPE,
      userId: "owner",
      caseId: "case-1",
      projectId: "case-1"
    };
    expect(validMetadata(metadata, {
      userId: "owner", caseId: "case-1", projectId: "case-1"
    })).toBe(true);
    expect(validMetadata({ ...metadata, userId: "other" }, { userId: "owner" })).toBe(false);
    expect(validMetadata({ ...metadata, projectId: "case-2" })).toBe(false);
    expect(validMetadata({ ...metadata, productType: "premium" })).toBe(false);
  });

  test("accepts only the documented historical project fallback", () => {
    const metadata = {
      productType: PRODUCT_TYPE,
      userId: "owner",
      caseId: "historical-case",
      projectId: LEGACY_PROJECT_ID
    };
    expect(validMetadata(metadata)).toBe(true);
    expect(validMetadata({ ...metadata, projectId: "another-shared-project" })).toBe(false);
  });

  test("accepts the exact metadata-bound ticket quantity", () => {
    const session = {
      metadata: { ticketCount: "1" },
      line_items: { data: [{ price: { id: "price_expected" }, quantity: 1 }] }
    };
    expect(checkoutHasExpectedPrice(session, "price_expected")).toBe(true);
    expect(checkoutHasExpectedPrice(session, "price_wrong")).toBe(false);
    expect(checkoutHasExpectedPrice({
      metadata: { ticketCount: "2" },
      line_items: { data: [{ price: { id: "price_expected" }, quantity: 2 }] }
    }, "price_expected")).toBe(true);
    expect(checkoutHasExpectedPrice({
      metadata: { ticketCount: "5" },
      line_items: { data: [{ price: { id: "price_expected" }, quantity: 2 }] }
    }, "price_expected")).toBe(false);
  });

  test("Checkout enables promotion codes and uses current Recovery Ticket copy", () => {
    const source = fs.readFileSync(path.resolve(__dirname, "../recoveryExportPayments.js"), "utf8");
    expect(source).toContain("allow_promotion_codes: true");
    expect(CHECKOUT_SCHEMA_VERSION).toBe(2);
    expect(source).toContain("Number(lock.checkoutSchemaVersion || 0) === CHECKOUT_SCHEMA_VERSION");
    expect(source).toContain("Number(lock.ticketCount || 0) === ticketCount");
    expect(source).toContain("up to 500 previously undelivered artifacts");
    expect(source).toContain("delivered artifacts are not charged again");
    expect(source).not.toMatch(/30-day|30 day/i);
    expect(source).toContain("line_items: [{ price: priceId, quantity: ticketCount }]");
    expect(source).toContain("const metadata = { userId: uid, caseId, projectId, productType: PRODUCT_TYPE, ticketCount: String(ticketCount) }");
  });

  test("no alternate Checkout Session creation path omits promotion codes", () => {
    const functionsRoot = path.resolve(__dirname, "..");
    const files = fs.readdirSync(functionsRoot).filter((name) => name.endsWith(".js"));
    const creators = files.filter((name) => fs.readFileSync(path.join(functionsRoot, name), "utf8").includes("checkout.sessions.create"));
    expect(creators).toEqual(["premiumUnlockPayments.js", "recoveryExportPayments.js", "watsonReportPayments.js"]);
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

  test("fulfillCheckout skips sessions belonging to another product", async () => {
    const { fulfillCheckout } = require("../recoveryExportPayments");
    const stripe = new Stripe("sk_test_placeholder");
    stripe.checkout = {
      sessions: { retrieve: jest.fn().mockResolvedValue({
        payment_status: "paid",
        line_items: { data: [{ price: { id: "price_test" } }] },
        metadata: { productType: "watson_report", userId: "user_a", caseId: "case_x", projectId: "proj_p" }
      }) }
    };
    await expect(fulfillCheckout({
      db: {}, stripe, sessionId: "cs_test", eventId: "evt_foreign", priceId: "price_test"
    })).resolves.toEqual({ ignored: true, reason: "different_product" });
  });

  test("unsupported and failed asynchronous events never fulfill", async () => {
    const db = {};
    const stripe = {};
    await expect(handleStripeEvent({
      db, stripe,
      event: { id: "evt_1", type: "checkout.session.async_payment_failed", data: { object: {} } },
      priceId: "price_expected"
    })).resolves.toEqual({ ignored: true, reason: "payment_failed" });
    await expect(handleStripeEvent({
      db, stripe,
      event: { id: "evt_2", type: "customer.created", data: { object: {} } },
      priceId: "price_expected"
    })).resolves.toEqual({ ignored: true, reason: "unsupported_event" });
  });
});
