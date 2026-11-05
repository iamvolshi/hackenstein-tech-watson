import { fileURLToPath, pathToFileURL } from "node:url";
import path from "node:path";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const mockDir = path.resolve(__dirname, "..", "__mocks__");

export function resolve(specifier, context, next) {
  if (specifier === "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js") {
    return {
      url: pathToFileURL(path.join(mockDir, "firebase-firestore.mjs")).href,
      shortCircuit: true,
    };
  }
  if (specifier === "./firebaseClient.js" && context.parentURL) {
    return {
      url: pathToFileURL(path.join(mockDir, "firebase-client.mjs")).href,
      shortCircuit: true,
    };
  }
  return next(specifier, context);
}
