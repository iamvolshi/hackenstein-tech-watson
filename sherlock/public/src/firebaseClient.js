import { initializeApp } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-app.js";
import { connectAuthEmulator, getAuth, GoogleAuthProvider } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-auth.js";
import { connectFirestoreEmulator, getFirestore } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { connectStorageEmulator, getStorage } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-storage.js";
import { connectFunctionsEmulator, getFunctions } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-functions.js";

const firebaseConfigModule = await import("./firebaseConfig.js")
    .catch(() => import("./firebaseConfig.example.js"));

const useEmulators = globalThis.__SHERLOCK_USE_FIREBASE_EMULATORS__ === true;
const runtimeConfig = useEmulators
    ? {
        ...firebaseConfigModule.firebaseConfig,
        projectId: "demo-sherlock",
        authDomain: "demo-sherlock.firebaseapp.com",
        storageBucket: "demo-sherlock.appspot.com",
      }
    : firebaseConfigModule.firebaseConfig;

export const firebaseConfig = runtimeConfig;
export const app = initializeApp(runtimeConfig);
export const auth = getAuth(app);
export const db = getFirestore(app);
export const storage = getStorage(app);
export const functions = getFunctions(app);
export const googleProvider = new GoogleAuthProvider();

if (useEmulators) {
    connectAuthEmulator(auth, "http://127.0.0.1:9099", { disableWarnings: true });
    connectFirestoreEmulator(db, "127.0.0.1", 8080);
    connectStorageEmulator(storage, "127.0.0.1", 9199);
    connectFunctionsEmulator(functions, "127.0.0.1", 5001);
}
