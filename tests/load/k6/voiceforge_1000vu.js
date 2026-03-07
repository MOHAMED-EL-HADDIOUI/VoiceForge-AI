import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  scenarios: {
    steady_1000_users: {
      executor: "constant-vus",
      vus: 1000,
      duration: "5m"
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.05"],
    http_req_duration: ["p(95)<2000", "p(99)<5000"]
  }
};

const BASE_URL = __ENV.VOICEFORGE_BASE_URL || "http://localhost:8080";

export default function run() {
  const payload = JSON.stringify({
    message: `k6 load message ${__VU}-${__ITER}`
  });
  const response = http.post(`${BASE_URL}/v1/conversations/turn`, payload, {
    headers: { "Content-Type": "application/json" },
    timeout: "20s"
  });
  check(response, {
    "status 200": (res) => res.status === 200,
    "has conversation_id": (res) => {
      try {
        return Boolean(res.json("conversation_id"));
      } catch (error) {
        return false;
      }
    }
  });
  sleep(1);
}
