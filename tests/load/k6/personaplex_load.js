import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  scenarios: {
    ramp_up: {
      executor: "ramping-vus",
      startVUs: 1,
      stages: [
        { duration: "2m", target: 25 },
        { duration: "3m", target: 50 },
        { duration: "5m", target: 100 },
        { duration: "2m", target: 0 },
      ],
      gracefulRampDown: "30s",
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(50)<500", "p(95)<1000", "p(99)<2000"],
  },
};

const BASE_URL = __ENV.VOICEFORGE_MODEL_BASE_URL || "http://localhost:8001";
const API_KEY = __ENV.VOICEFORGE_API_KEY || "";

function buildHeaders(stream = false) {
  const headers = {
    "Content-Type": "application/json",
  };
  if (API_KEY) {
    headers["x-api-key"] = API_KEY;
  }
  if (stream) {
    headers["X-Priority"] = "high";
  }
  return headers;
}

function buildPayload(stream = false) {
  return JSON.stringify({
    model: "personaplex-7b-v1",
    messages: [
      { role: "system", content: "You are concise." },
      { role: "user", content: `Explain token batching in one paragraph. vu=${__VU} iter=${__ITER}` },
    ],
    stream,
    temperature: 0.2,
    max_tokens: 128,
    top_p: 0.95,
  });
}

export default function run() {
  const shouldStream = __ITER % 3 === 0;

  const response = http.post(`${BASE_URL}/v1/chat/completions`, buildPayload(shouldStream), {
    headers: buildHeaders(shouldStream),
    timeout: "60s",
    tags: { endpoint: shouldStream ? "chat_completions_stream" : "chat_completions" },
  });

  check(response, {
    "status is 200": (res) => res.status === 200,
    "has completion body": (res) => {
      if (shouldStream) {
        return res.body.includes("chat.completion.chunk") && res.body.includes("[DONE]");
      }
      try {
        return Boolean(res.json("choices.0.message.content"));
      } catch (error) {
        return false;
      }
    },
  });

  sleep(Math.random() * 0.5);
}
