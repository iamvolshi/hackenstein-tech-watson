const admin = require("firebase-admin");
const { FieldValue } = require("firebase-admin/firestore");
const { installLegacyFirestoreFieldValue } = require("../firebaseAdminCompat");

describe("Firebase Admin compatibility bootstrap", () => {
  test("installs the modular FieldValue on the legacy firestore factory", () => {
    installLegacyFirestoreFieldValue(admin);

    expect(admin.firestore.FieldValue).toBe(FieldValue);
    expect(admin.firestore.FieldValue.serverTimestamp).toEqual(expect.any(Function));
  });
});
