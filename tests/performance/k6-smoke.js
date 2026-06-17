// Smoke test — quick health check after deploy.
// Usage: k6 run tests/performance/k6-smoke.js
import { check, sleep } from "k6";
import http from "k6/http";

export const options = {
  vus: 2,
  duration: "30s",
  thresholds: {
    http_req_duration: ["p(95)<1000"],  // 95% < 1s
    http_req_failed: ["rate<0.01"],       // < 1% errors
  },
};

const BASE = __ENV.BASE_URL || "http://localhost:8000";

export default function () {
  // Health check (unauthenticated)
  const health = http.get(`${BASE}/health`);
  check(health, { "health returns 200": (r) => r.status === 200 });

  // OpenAPI schema (unauthenticated)
  const schema = http.get(`${BASE}/openapi.json`);
  check(schema, { "openapi returns 200": (r) => r.status === 200 });

  sleep(1);
}
