// Build the bridge and only the workspace packages it needs, in dependency
// order, for a host (Render). `npm run build --workspaces` builds every app
// and in glob order, which breaks on a clean checkout; this walks the
// bridge's own dependency closure instead. Run from the watson/ root after
// `npm ci`:  node apps/watson-bridge/build-for-host.mjs
import { execFileSync } from 'node:child_process';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join, resolve } from 'node:path';

const root = resolve(import.meta.dirname, '..', '..');
const dirs = ['packages', 'apps'].flatMap((g) =>
  readdirSync(join(root, g), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => join(root, g, d.name)));
const byName = new Map();
for (const dir of dirs) {
  const file = join(dir, 'package.json');
  if (!existsSync(file)) continue;
  const pkg = JSON.parse(readFileSync(file, 'utf8'));
  byName.set(pkg.name, { dir, deps: Object.keys(pkg.dependencies ?? {}) });
}

const order = [];
const seen = new Set();
function visit(name) {
  if (seen.has(name) || !byName.has(name)) return;
  seen.add(name);
  for (const d of byName.get(name).deps) visit(d);
  order.push(name);
}
visit('@archetron/watson-bridge');

const tsc = join(root, 'node_modules', 'typescript', 'bin', 'tsc');
for (const name of order) {
  console.log(`build ${name}`);
  execFileSync(process.execPath, [tsc, '-p', byName.get(name).dir], { stdio: 'inherit' });
}
console.log(`built ${order.length} packages`);
