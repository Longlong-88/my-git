// Stress test — find breaking point with increasing load.
// Usage: k6 run tests/performance/k6-stress.js
import { check, sleep } from "k6";
import http from "k6/http";

export const options = {
  stages: [
    { duration: "1m", target: 10 },    // Warm up
    { duration: "2m", target: 50 },    // Ramp to medium load
    { duration: "2m", target: 100 },   // Ramp to high load
    { duration: "2m", target: 200 },   // Ramp to stress
    { duration: "2m", target: 300 },   // Ramp to breaking point
    { duration: "1m", target: 0 },     // Cool down
  ],
  thresholds: {
    http_req_duration: ["p(95)<5000", "p(99)<10000"],
    http_req_failed: ["rate<0.10"],
  },
};

const BASE = __ENV.BASE_URL || "http://localhost:8000";

export default function () {
  // Unauthenticated endpoints — health check under load
  const health = http.get(`${BASE}/health`);
  check(health, { "health ok": (r) => r.status === 200 });

  // OpenAPI schema — static but large payload
  const schema = http.get(`${BASE}/openapi.json`);
  check(schema, { "schema ok": (r) => r.status === 200 });

  // API docs page
  const docs = http.get(`${BASE}/docs`);
  check(docs, { "docs ok": (r) => r.status === 200 });

  sleep(1);
}
