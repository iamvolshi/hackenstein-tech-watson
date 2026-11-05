// The Web SDK uses the classic emulator bucket name. Firebase Functions does
// not always expose FIREBASE_STORAGE_BUCKET locally, and deriving the newer
// production suffix from GCLOUD_PROJECT points Admin at a different bucket.
if (
  process.env.FUNCTIONS_EMULATOR === "true"
  && !process.env.FIREBASE_STORAGE_BUCKET
  && process.env.GCLOUD_PROJECT
) {
  process.env.FIREBASE_STORAGE_BUCKET = `${process.env.GCLOUD_PROJECT}.appspot.com`;
}

const admin = require("firebase-admin");
const { installLegacyFirestoreFieldValue } = require("./firebaseAdminCompat");

// Install the supported modular FieldValue export on a stable legacy
// admin.firestore factory before loading modules that still use that namespace.
installLegacyFirestoreFieldValue(admin);

const functions = require("./index");

// The ingestion worker creates canonical artifacts before it marks a source as
// text_extracted. Route that transition through the trigger that treats those
// artifacts as Chronos input rather than incorrectly classifying first ingestion
// as re-ingestion.
functions.onSourceTextExtracted = require("./chronosSourceTrigger").onSourceTextExtracted;

module.exports = functions;
