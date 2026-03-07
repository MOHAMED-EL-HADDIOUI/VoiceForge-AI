import http from "k6/http";
import { check, sleep } from "k6";
import { SharedArray } from "k6/data";

export const options = {
  scenarios: {
    warmup: {
      executor: "ramping-vus",
      startVUs: 20,
      stages: [
        { duration: "2m", target: 200 },
        { duration: "3m", target: 200 },
      ],
      gracefulRampDown: "20s",
    },
    enterprise_burst: {
      executor: "ramping-arrival-rate",
      startRate: 50,
      timeUnit: "1s",
      preAllocatedVUs: 300,
      maxVUs: 1200,
      stages: [
        { duration: "2m", target: 250 },
        { duration: "6m", target: 750 },
        { duration: "4m", target: 1000 },
        { duration: "3m", target: 550 },
      ],
    },
    sustained_load: {
      executor: "constant-arrival-rate",
      rate: 350,
      timeUnit: "1s",
      duration: "10m",
      preAllocatedVUs: 500,
      maxVUs: 1300,
      startTime: "2m",
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.03"],
    http_req_duration: ["p(95)<1000", "p(99)<1800"],
  },
};

const BASE_URL = __ENV.VOICEFORGE_BASE_URL || "http://localhost:8080";
const API_KEY = __ENV.VOICEFORGE_API_KEY || "";
const ORG_ID = __ENV.VOICEFORGE_ORG_ID || "";

const prompts = new SharedArray("prompts", function loadPrompts() {
  return [
    "Summarize this customer call and list follow-up actions.",
    "Switch to concise mode and prepare a call recap email.",
    "Detect urgency from the caller tone and route escalation if needed.",
    "Extract account identifiers and produce a compliance-safe transcript.",
    "Generate coaching feedback for the support agent from this interaction.",
    "Create a short executive summary with risk and sentiment markers.",
    "Return a structured JSON payload with issue_type and resolution_hint.",
    "Translate the conversation into Spanish and keep timestamps.",
  ];
});

const modelSets = [
  { conversation: "personaplex-7b-v1", asr: "qwen3-asr-1.7b", tts: "voxtral-mini-realtime" },
  { conversation: "personaplex-7b-lite", asr: "qwen3-asr-1.7b", tts: "voxtral-mini-realtime" },
  { conversation: "personaplex-7b-fallback", asr: "qwen3-asr-fallback", tts: "voxtral-fallback" },
];

const switchingStrategies = ["gradual", "immediate", "next_turn", "ab_test"];

function pick(arr) {
  return arr[Math.floor(Math.random() * arr.length)];
}

function buildHeaders() {
  const headers = { "Content-Type": "application/json" };
  if (API_KEY) {
    headers["x-api-key"] = API_KEY;
  }
  if (ORG_ID) {
    headers["x-org-id"] = ORG_ID;
  }
  return headers;
}

function buildPayload() {
  const conversationReuse = Math.random() < 0.65;
  const conversationId = conversationReuse
    ? `enterprise-${__VU}-${Math.floor(__ITER / 3)}`
    : `burst-${__VU}-${__ITER}`;

  return JSON.stringify({
    conversation_id: conversationId,
    message: `${pick(prompts)} #vu=${__VU} iter=${__ITER}`,
    preferred_models: pick(modelSets),
    switching_strategy: pick(switchingStrategies),
    metadata: {
      scenario: __ENV.K6_SCENARIO || "realistic_voice_workload",
      lane: conversationReuse ? "multi_turn" : "single_turn",
      model_switching: "enabled",
    },
  });
}

export default function run() {
  const response = http.post(`${BASE_URL}/v1/conversations/turn`, buildPayload(), {
    headers: buildHeaders(),
    timeout: "30s",
    tags: { endpoint: "conversation_turn" },
  });

  check(response, {
    "status is 200": (res) => res.status === 200,
    "response has conversation_id": (res) => {
      try {
        return Boolean(res.json("conversation_id"));
      } catch (error) {
        return false;
      }
    },
    "response has selected models": (res) => {
      try {
        return Boolean(res.json("selected_models.conversation"));
      } catch (error) {
        return false;
      }
    },
  });

  sleep(Math.random() * 0.4);
}
