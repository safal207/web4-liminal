import assert from "node:assert/strict";
import { ReferenceCaPU } from "../.upstream/CaPU/src/reference-runtime.mjs";

const p = JSON.parse(process.argv[2]);
const plans = [];
const capu = new ReferenceCaPU({
  executor: { execute(plan) {
    plans.push(plan);
    return { status: "OK", reason_code: "SIMULATED", artifacts: [] };
  } }
});
const params = { resource: p.resource, environment: p.environment, actor: p.actor };
const result = capu.submit({
  envelope: { cause_id: p.envelope_id, correlation_id: p.cause,
    received_at: "2026-01-01T00:00:01Z", source: "web4-demo", ttl_ms: 60000 },
  vcml_record: { cause_id: p.cause, thread_id: p.resource, intent: p.intent,
    params, parent_cause_id: p.parent }
});
const verdict = result.decision.decision;
if (verdict === "ACCEPT") {
  assert.equal(result.commit.status, "OK");
  assert.equal(result.execution.reason_code, "SIMULATED");
  assert.equal(plans.length, 1);
  assert.equal(plans[0].effect_type, "deployment_rollback");
  assert.equal(plans[0].idempotency_key, "idem-" + p.cause);
  assert.deepEqual(plans[0].parameters, params);
  console.log("SIMULATED");
} else {
  assert.equal(plans.length, 0);
  assert.ok(["REJECT", "HOLD"].includes(verdict));
  console.log(verdict);
}
