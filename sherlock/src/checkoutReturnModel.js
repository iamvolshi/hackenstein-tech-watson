export const CHECKOUT_RETURN_KEY = "sherlock.recoveryCheckoutReturn";
export const PREMIUM_CHECKOUT_RETURN_KEY = "sherlock.premiumCheckoutReturn";
export const WATSON_CHECKOUT_RETURN_KEY = "sherlock.watsonCheckoutReturn";

export function recoveryCheckoutReturnIntent({ search = "", saved = null, now = Date.now() }) {
  const params = new URLSearchParams(search);
  const checkout = params.get("checkout");
  const intent = checkout ? {
    ...(saved || {}),
    view: "archive",
    checkout,
    sessionId: params.get("session_id") || saved?.sessionId || null,
    returnedAt: now
  } : saved;
  return intent?.view === "archive" && ["success", "cancelled"].includes(intent.checkout)
    ? intent
    : null;
}

export function recoveryCheckoutLedgerState(status, intent = {}) {
  if (status?.status !== "available") return "pending";
  const ticketCount = Math.max(0, Math.floor(Number(intent.ticketCount || 0)));
  const baseline = Math.max(0, Number(intent.availableCapacityBeforePurchase || 0));
  const expectedCapacity = baseline + (ticketCount * 500);
  return Number(status.availableCapacity || 0) >= expectedCapacity ? "available" : "pending";
}

export function premiumCheckoutReturnIntent({ search = "", saved = null, now = Date.now() }) {
  const params = new URLSearchParams(search);
  const checkout = params.get("checkout");
  const intent = checkout ? {
    ...(saved || {}),
    checkout,
    sessionId: params.get("session_id") || saved?.sessionId || null,
    returnedAt: now
  } : saved;
  return intent?.checkout === "success" ? intent : null;
}

export function watsonCheckoutReturnIntent({ search = "", saved = null, now = Date.now(), hash = "" }) {
  const params = new URLSearchParams(search);
  const checkout = params.get("checkout");
  const hashHasReports = /workspace=reports/i.test(hash);
  const view = params.get("view") || saved?.view || (hashHasReports ? "reports" : null);
  const intent = checkout ? {
    ...(saved || {}),
    view,
    checkout,
    sessionId: params.get("session_id") || saved?.sessionId || null,
    returnedAt: now
  } : saved;
  return intent?.view === "reports" && ["success", "cancelled"].includes(intent.checkout)
    ? intent
    : null;
}
