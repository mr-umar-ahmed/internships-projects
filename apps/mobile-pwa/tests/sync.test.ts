import assert from "node:assert/strict";
import test from "node:test";
import { parseVoiceVitalsTranscript, syncQueuedVitals } from "../src/sync.js";

test("parseVoiceVitalsTranscript extracts bounded SBP and glucose", () => {
  const parsed = parseVoiceVitalsTranscript("Systolic 142 and glucose 168");
  assert.equal(parsed.systolicBpMmhg, 142);
  assert.equal(parsed.glucoseMgDl, 168);

  const outOfRange = parseVoiceVitalsTranscript("999 9999");
  assert.equal(outOfRange.systolicBpMmhg, null);
  assert.equal(outOfRange.glucoseMgDl, null);
});

test("syncQueuedVitals preserves failed items for retry", async () => {
  const queue = [
    { id: "1", patientId: "p1", systolicBpMmhg: 130, glucoseMgDl: 110, recordedAtIso: "2026-01-01T00:00:00Z" },
    { id: "2", patientId: "p1", systolicBpMmhg: 145, glucoseMgDl: 150, recordedAtIso: "2026-01-02T00:00:00Z" },
  ];
  const res = await syncQueuedVitals(queue, async (item) => item.id === "1");
  assert.deepEqual(res.syncedIds, ["1"]);
  assert.equal(res.remaining.length, 1);
  assert.equal(res.remaining[0].id, "2");
});
