import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const source = fs.readFileSync(new URL("../src/styles/artifact-inventory.css", import.meta.url), "utf8");
const production = fs.readFileSync(new URL("../public/styles/artifact-inventory.css", import.meta.url), "utf8");
const sourceBundle = fs.readFileSync(new URL("../src/styles.css", import.meta.url), "utf8");
const productionBundle = fs.readFileSync(new URL("../public/styles.css", import.meta.url), "utf8");
const sourceHtml = fs.readFileSync(new URL("../src/index.html", import.meta.url), "utf8");
const productionHtml = fs.readFileSync(new URL("../public/app.html", import.meta.url), "utf8");
const firebaseConfig = JSON.parse(fs.readFileSync(new URL("../firebase.json", import.meta.url), "utf8"));

test("Archive typography uses the compact SHERLOCK interface scale", () => {
  assert.match(source, /\.artifact-inventory\{font-size:\.75rem;line-height:1\.5\}/);
  assert.match(source, /\.inventory-header h2\{font-size:clamp\(1\.05rem,2vw,1\.35rem\);font-weight:500/);
  assert.match(source, /\.inventory-stat strong\{font-size:1rem;font-weight:500/);
  assert.match(source, /\.inventory-card h3\{font-size:\.75rem;font-weight:500/);
  assert.match(source, /\.inventory-primary,\.inventory-secondary[^}]+font-size:\.68rem;font-weight:500/);
});

test("Archive production and source typography remain synchronized", () => {
  assert.equal(production, source);
});

test("live app path loads versioned Archive CSS and CSS responses are revalidated", () => {
  assert.match(sourceBundle, /artifact-inventory\.css\?v=20260718-archive-layout-3/);
  assert.equal(productionBundle, sourceBundle);
  assert.match(sourceHtml, /styles\.css\?v=20260718-archive-layout-3/);
  assert.match(productionHtml, /styles\.css\?v=20260718-archive-layout-3/);
  const cssHeader = firebaseConfig.hosting.headers.find((entry) => entry.source === "**/*.css");
  assert.equal(cssHeader.headers[0].value, "no-cache");
});

test("Recovery Tickets remain compact inside the Archive flex pane", () => {
  assert.match(source, /#view-artifact-inventory\{overflow:auto\}/);
  assert.match(source, /#artifact-inventory-root\{width:100%;min-width:0\}/);
  assert.match(source, /\.inventory-export\{display:grid;grid-template-columns:minmax\(0,1fr\) auto/);
  assert.match(source, /\.inventory-export>\.inventory-summary\{grid-column:1\/-1;grid-row:2;grid-template-columns:repeat\(6,minmax\(0,1fr\)\);min-width:0;margin:0\}/);
  assert.match(source, /\.inventory-export>\.inventory-export-actions\{grid-column:2;grid-row:1\}/);
});

test("no later Archive rule restores oversized heading or metric values", () => {
  const compactRuleOffset = source.lastIndexOf(".artifact-inventory{font-size:.75rem");
  assert.ok(compactRuleOffset > source.indexOf("font-size:clamp(1.35rem,3vw,2.2rem)"));
  assert.ok(compactRuleOffset > source.indexOf(".inventory-stat strong{display:block;font-size:1.45rem"));
  assert.equal(source.slice(compactRuleOffset).includes("2.2rem"), false);
  assert.equal(source.slice(compactRuleOffset).includes("1.45rem"), false);
});
