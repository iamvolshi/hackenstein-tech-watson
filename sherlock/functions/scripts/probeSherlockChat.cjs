process.env.GOOGLE_APPLICATION_CREDENTIALS =
  process.env.GOOGLE_APPLICATION_CREDENTIALS ||
  require("path").join(process.env.APPDATA, "gcloud", "application_default_credentials.json");
process.env.FIREBASE_CONFIG = JSON.stringify({
  projectId: "sherlock-xprize",
  storageBucket: "sherlock-xprize.firebasestorage.app",
  databaseURL: "https://sherlock-xprize.firebaseio.com"
});
const index = require("D:/Sherlock/functions/index.js");
console.log("sherlockChat type:", typeof index.sherlockChat);
(async () => {
  try {
    const result = await index.sherlockChat({
      auth: { uid: "IQHGhxFdOiXcPdcJTZ2uGJSyvOA2" },
      data: { message: "What happened in 2026?", caseId: "pUQBeezQAKUgbfSBlow5", projectId: "pUQBeezQAKUgbfSBlow5" }
    });
    console.log("DIRECT CALL OK:", JSON.stringify(result).slice(0, 500));
  } catch (e) {
    console.log("DIRECT CALL FAILED:", String(e && (e.message || e)).slice(0, 300));
  }
  process.exit(0);
})();
