const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { getMessaging } = require("firebase-admin/messaging");
const { logger } = require("firebase-functions");

const COMPLETE = new Set(["complete"]);

function completionReady(investigation, synthesis) {
  return COMPLETE.has(String(investigation?.status || "").toLowerCase())
    && Boolean(synthesis)
    && !["failed", "cancelled"].includes(String(synthesis.status || "complete").toLowerCase())
    && investigation?.progressivePhase === "completed";
}

function reportTitle(investigation, synthesis) {
  return String(investigation?.title || synthesis?.title || investigation?.question || "SHERLOCK Investigation").slice(0, 160);
}

function reportUrl(investigationId) {
  return `https://sherlock-xprize.web.app/app?view=reports&report=${encodeURIComponent(investigationId)}`;
}

async function sendPush(tokens, payload, messaging = getMessaging()) {
  const clean = [...new Set((tokens || []).filter((token) => typeof token === "string" && token.length <= 4096))].slice(0, 20);
  if (!clean.length) return { attempted: 0, succeeded: 0 };
  const result = await messaging.sendEachForMulticast({ tokens: clean, ...payload });
  return { attempted: clean.length, succeeded: result.successCount };
}

async function sendEmail({ apiKey, from, to, title, completedAt, summary, url, downloadLinks = [] }) {
  if (!apiKey || !to) return { attempted: false };
  const response = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${apiKey}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      from,
      to: [to],
      subject: `SHERLOCK Investigation Complete: ${title}`,
      html: `<h1>SHERLOCK Investigation Complete</h1><h2>${escapeHtml(title)}</h2><p>Completed ${escapeHtml(completedAt)}</p><p>${escapeHtml(summary || "Your report is ready.")}</p><p><a href="${url}">Open completed report</a></p>${downloadLinks.filter((link) => typeof link === "string" && link.startsWith("https://")).slice(0, 10).map((link, index) => `<p><a href="${escapeHtml(link)}">Download ${index + 1}</a></p>`).join("")}`
    })
  });
  if (!response.ok) throw new Error(`Email provider returned ${response.status}.`);
  return { attempted: true };
}

function escapeHtml(value) {
  return String(value || "").replace(/[&<>"']/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[character]);
}

async function coordinateCompletion({ investigationId, resendApiKey, emailFrom, db = getFirestore(), messaging }) {
  const investigationRef = db.collection("investigations").doc(investigationId);
  const synthesisRef = investigationRef.collection("synthesis").doc("latest");
  const [investigationSnapshot, synthesisSnapshot] = await Promise.all([investigationRef.get(), synthesisRef.get()]);
  if (!investigationSnapshot.exists || !synthesisSnapshot.exists) return { created: false, reason: "report_not_ready" };
  const investigation = investigationSnapshot.data();
  const synthesis = synthesisSnapshot.data();
  if (!completionReady(investigation, synthesis)) return { created: false, reason: "not_successful" };
  if (!investigation.userId) return { created: false, reason: "owner_missing" };

  const eventId = `completion_${investigationId}`;
  const created = await db.runTransaction(async (transaction) => {
    const current = await transaction.get(investigationRef);
    if (current.data()?.completionNotification?.eventId === eventId) return false;
    transaction.update(investigationRef, {
      completionNotification: {
        eventId,
        readyAt: FieldValue.serverTimestamp(),
        viewedAt: null,
        browserDeliveredAt: null,
        emailDeliveredAt: null
      },
      updatedAt: FieldValue.serverTimestamp()
    });
    return true;
  });
  if (!created) return { created: false, reason: "already_created" };

  const preferenceSnapshot = await db.collection("notificationPreferences").doc(investigation.userId).get();
  const preferences = preferenceSnapshot.exists ? preferenceSnapshot.data() : {};
  const title = reportTitle(investigation, synthesis);
  const url = reportUrl(investigationId);
  const completedAt = investigation.completedAt?.toDate?.().toISOString?.() || new Date().toISOString();
  const patch = {};
  if (preferences.browserEnabled) {
    try {
      const push = await sendPush(preferences.browserTokens, {
        notification: { title: "SHERLOCK Investigation Complete", body: `${title} is ready.` },
        webpush: { fcmOptions: { link: url }, notification: { actions: [{ action: "open", title: "Open Report" }] } },
        data: { investigationId, url }
      }, messaging);
      if (push.succeeded) patch["completionNotification.browserDeliveredAt"] = FieldValue.serverTimestamp();
    } catch (error) { logger.warn("INVESTIGATION_PUSH_FAILED", { investigationId, error: error.message }); }
  }
  if (preferences.emailEnabled && preferences.email) {
    try {
      await sendEmail({ apiKey: resendApiKey, from: emailFrom, to: preferences.email, title, completedAt, summary: synthesis.summary, url, downloadLinks: synthesis.downloadLinks || synthesis.exportLinks || [] });
      patch["completionNotification.emailDeliveredAt"] = FieldValue.serverTimestamp();
    } catch (error) { logger.warn("INVESTIGATION_EMAIL_FAILED", { investigationId, error: error.message }); }
  }
  if (Object.keys(patch).length) await investigationRef.update(patch);
  return { created: true, eventId };
}

module.exports = { completionReady, coordinateCompletion, reportTitle, reportUrl, sendEmail, sendPush };
