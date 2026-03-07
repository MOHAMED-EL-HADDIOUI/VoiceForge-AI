import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 100,
  duration: "90s",
  thresholds: {
    http_req_failed: ["rate<0.1"],
    http_req_duration: ["p(95)<2000"],
  },
};

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";

export default function () {
  const response = http.post(
    `${BASE_URL}/v1/conversations/turn`,
    JSON.stringify({ message: "security abuse profile probe" }),
    {
      headers: {
        "Content-Type": "application/json",
        "x-api-key": "k6-abuse-key",
      },
    },
  );
  check(response, {
    "status is expected": (r) => r.status === 200 || r.status === 401 || r.status === 429,
  });
  sleep(0.1);
}
