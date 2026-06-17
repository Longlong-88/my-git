// Load test — typical production traffic pattern.
// Usage: k6 run tests/performance/k6-load.js
//   k6 run --env BASE_URL=https://your-server.com tests/performance/k6-load.js
import { check, sleep, group } from "k6";
import http from "k6/http";
import { Trend, Rate } from "k6/metrics";

const overviewDuration = new Trend("overview_duration");
const sessionsDuration = new Trend("sessions_duration");
const errorRate = new Rate("errors");

export const options = {
  stages: [
    { duration: "30s", target: 5 },   // Ramp up to 5 VUs
    { duration: "1m", target: 20 },   // Ramp up to 20 VUs
    { duration: "3m", target: 20 },   // Stay at 20 VUs
    { duration: "30s", target: 0 },   // Ramp down
  ],
  thresholds: {
    http_req_duration: ["p(95)<2000", "p(99)<5000"],
    http_req_failed: ["rate<0.05"],
    overview_duration: ["p(95)<1500"],
    sessions_duration: ["p(95)<2000"],
    errors: ["rate<0.05"],
  },
};

const BASE = __ENV.BASE_URL || "http://localhost:8000";
const API = `${BASE}/api/v1`;

// Test user credentials (must be pre-registered, e.g. via seed_e2e_data.py)
const TEST_EMAIL = __ENV.TEST_EMAIL || "e2e@test.com";
const TEST_PASSWORD = __ENV.TEST_PASSWORD || "TestPass123!";

function getToken() {
  const loginResp = http.post(`${API}/auth/login`, JSON.stringify({
    email: TEST_EMAIL,
    password: TEST_PASSWORD,
  }), { headers: { "Content-Type": "application/json" } });

  if (loginResp.status === 200) {
    return loginResp.json().access_token;
  }

  // If user not registered, try to register first
  const regResp = http.post(`${API}/auth/register`, JSON.stringify({
    email: TEST_EMAIL,
    username: "k6test",
    password: TEST_PASSWORD,
    password_confirm: TEST_PASSWORD,
  }), { headers: { "Content-Type": "application/json" } });

  if (regResp.status === 201 || regResp.status === 409) {
    // 409 = already exists
    const retry = http.post(`${API}/auth/login`, JSON.stringify({
      email: TEST_EMAIL,
      password: TEST_PASSWORD,
    }), { headers: { "Content-Type": "application/json" } });
    if (retry.status === 200) return retry.json().access_token;
  }

  return null;
}

export default function () {
  const token = getToken();
  if (!token) {
    errorRate.add(1);
    return;
  }

  const headers = {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  };

  group("overview", () => {
    const resp = http.get(`${API}/overview`, { headers });
    const ok = check(resp, {
      "overview 200": (r) => r.status === 200,
      "has total_cost_rmb": (r) => r.json("total_cost_rmb") !== undefined,
    });
    overviewDuration.add(resp.timings.duration);
    if (!ok) errorRate.add(1);
  });

  sleep(1);

  group("sessions", () => {
    const resp = http.get(`${API}/sessions?limit=20`, { headers });
    const ok = check(resp, {
      "sessions 200": (r) => r.status === 200,
      "has items array": (r) => Array.isArray(r.json("items")),
    });
    sessionsDuration.add(resp.timings.duration);
    if (!ok) errorRate.add(1);
  });

  sleep(1);

  group("projects", () => {
    const resp = http.get(`${API}/projects`, { headers });
    check(resp, { "projects 200": (r) => r.status === 200 });
  });

  sleep(2);
}
