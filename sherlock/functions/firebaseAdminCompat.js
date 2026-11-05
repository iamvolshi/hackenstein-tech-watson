const { FieldValue } = require("firebase-admin/firestore");

function copyFunctionProperties(source, target) {
  for (const key of Reflect.ownKeys(source)) {
    if (["length", "name", "prototype", "arguments", "caller"].includes(String(key))) continue;
    const descriptor = Object.getOwnPropertyDescriptor(source, key);
    if (!descriptor) continue;
    try {
      Object.defineProperty(target, key, descriptor);
    } catch {
      // Compatibility properties are best-effort; FieldValue is installed below.
    }
  }
}

function installLegacyFirestoreFieldValue(admin) {
  if (!admin || typeof admin.firestore !== "function") {
    throw new TypeError("firebase-admin firestore factory is unavailable");
  }

  const originalFactory = admin.firestore;
  if (originalFactory.FieldValue === FieldValue) return admin;

  const compatibleFactory = function compatibleFirestore(...args) {
    return originalFactory.apply(admin, args);
  };
  copyFunctionProperties(originalFactory, compatibleFactory);
  Object.defineProperty(compatibleFactory, "FieldValue", {
    value: FieldValue,
    configurable: false,
    enumerable: true,
    writable: false,
  });

  const namespaceDescriptor = Object.getOwnPropertyDescriptor(admin, "firestore");
  Object.defineProperty(admin, "firestore", {
    configurable: namespaceDescriptor?.configurable !== false,
    enumerable: namespaceDescriptor?.enumerable ?? true,
    writable: true,
    value: compatibleFactory,
  });

  if (admin.firestore.FieldValue !== FieldValue) {
    throw new Error("Failed to install firebase-admin Firestore FieldValue compatibility");
  }
  return admin;
}

module.exports = { installLegacyFirestoreFieldValue };
