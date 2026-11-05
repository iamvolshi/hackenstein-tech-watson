import { test } from "node:test";
import assert from "node:assert/strict";
import {
  WATSON_STAGE_LABELS,
  watsonStageLabel,
  watsonActiveStatus,
  watsonElapsedLabel,
  watsonLastUpdateLabel,
  watsonIsStale
} from "../src/watsonGenerationModel.js";

test("maps every generation status to a readable stage label", () => {
  assert.equal(watsonStageLabel("requested"), "REQUESTED");
  assert.equal(watsonStageLabel("queued"), "QUEUED");
  assert.equal(watsonStageLabel("generating"), "BUILDING REPORT");
  assert.equal(watsonStageLabel("writing_export"), "WRITING EXPORT");
  assert.equal(watsonStageLabel("complete"), "READY");
  assert.equal(watsonStageLabel("failed"), "FAILED");
  assert.equal(watsonStageLabel("none"), "NOT ACTIVATED");
  assert.equal(watsonStageLabel("GENERATING"), "BUILDING REPORT");
});

test("treats active stages as in-progress", () => {
  for (const status of ["requested", "queued", "generating", "writing_export"]) {
    assert.equal(watsonActiveStatus(status), true, status);
  }
  assert.equal(watsonActiveStatus("complete"), false);
  assert.equal(watsonActiveStatus("failed"), false);
});

test("computes elapsed time from a start timestamp", () => {
  const start = Date.now() - 4 * 60000 - 12 * 1000;
  assert.equal(watsonElapsedLabel(start, Date.now()), "04:12");
  assert.equal(watsonElapsedLabel(null), "00:00");
});

test("renders last-update age labels", () => {
  const now = Date.now();
  assert.equal(watsonLastUpdateLabel(now - 5000, now), "just now");
  assert.equal(watsonLastUpdateLabel(now - 5 * 60000, now), "5 minutes ago");
  assert.equal(watsonLastUpdateLabel(now - 2 * 3600000, now), "2 hours ago");
});

test("flags a generation as stale after the threshold without updates", () => {
  const now = Date.now();
  assert.equal(watsonIsStale(now - 6 * 60000, now), true);
  assert.equal(watsonIsStale(now - 60000, now), false);
  assert.equal(watsonIsStale(null, now), true);
});

test("labels are the canonical contract set", () => {
  assert.deepEqual(Object.keys(WATSON_STAGE_LABELS).sort(), [
    "complete", "completed", "failed", "generating", "none", "queued", "requested", "writing_export"
  ].sort());
});
