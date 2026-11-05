import { execFile } from "node:child_process";
import path from "node:path";
import process from "node:process";

const root = path.resolve(import.meta.dirname, "..");

function run(command, args, opts = {}) {
  return new Promise((resolve, reject) => {
    execFile(command, args, { cwd: root, shell: true, ...opts }, (err, stdout, stderr) => {
      if (err) {
        console.error(stderr || stdout);
        reject(err);
      } else {
        console.log(stdout);
        resolve({ stdout, stderr });
      }
    });
  });
}

console.log("SHERLOCK DEPLOYMENT GATE\n");
console.log("Running verify:fast before deployment...\n");

try {
  await run("node", ["tools/verify.mjs", "fast"]);
} catch {
  console.error("\nVerification failed. Deployment blocked.");
  process.exit(1);
}

console.log("\nDeploying to Firebase Hosting...\n");
await run("npx", ["firebase", "deploy", "--only", "hosting"]);
console.log("\nDeploy complete.");
