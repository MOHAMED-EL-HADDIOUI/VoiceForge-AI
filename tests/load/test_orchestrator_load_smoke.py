import json
import os
from uuid import uuid4
from math import ceil
from pathlib import Path
from time import perf_counter
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.main import create_app


_LOAD_METRICS: dict[str, object] = {
    "recorded_at": "",
    "results": {},
}


def _percentile(values: list[float], percentile: int) -> float:
    if not values:
        raise ValueError("values must not be empty")
    sorted_values = sorted(values)
    rank = ceil((percentile / 100) * len(sorted_values))
    index = max(0, min(len(sorted_values) - 1, rank - 1))
    return float(sorted_values[index])


def _collect_stream_events(client: TestClient, conversation_id: str, message: str) -> list[str]:
    events: list[str] = []
    with client.websocket_connect(f"/v1/stream/{conversation_id}") as websocket:
        websocket.send_text(json.dumps({"message": message}))
        for _ in range(50):
            payload = websocket.receive_json()
            event = payload["event"]
            events.append(event)
            if event == "end":
                break
    return events


def _collect_stream_payloads_until_end(
    client: TestClient,
    conversation_id: str,
    payload: dict[str, object],
    *,
    max_events: int = 80,
) -> list[dict[str, object]]:
    events: list[dict[str, object]] = []
    with client.websocket_connect(f"/v1/stream/{conversation_id}") as websocket:
        websocket.send_text(json.dumps(payload))
        for _ in range(max_events):
            event = websocket.receive_json()
            events.append(event)
            if event["event"] == "end":
                break
    return events


def _record_load_metric(test_name: str, metric: dict[str, object]) -> None:
    _LOAD_METRICS["recorded_at"] = datetime.now(UTC).isoformat()
    results = _LOAD_METRICS["results"]
    assert isinstance(results, dict)
    results[test_name] = metric

    output_path = os.getenv("VOICEFORGE_LOAD_METRICS_PATH", "").strip()
    if not output_path:
        return

    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(_LOAD_METRICS, indent=2), encoding="utf-8")


def test_conversation_turn_rest_burst_smoke() -> None:
    app = create_app()
    request_count = 40
    latencies: list[int] = []

    started = perf_counter()
    with TestClient(app) as client:
        for i in range(request_count):
            response = client.post(
                "/v1/conversations/turn",
                json={"message": f"load smoke message {i}"},
            )
            assert response.status_code == 200
            latencies.append(response.json()["latency_ms"])
    elapsed_seconds = perf_counter() - started
    rps = request_count / elapsed_seconds if elapsed_seconds > 0 else 0.0

    assert len(latencies) == request_count
    assert min(latencies) >= 0
    p50 = _percentile(latencies, 50)
    p95 = _percentile(latencies, 95)
    max_latency = float(max(latencies))

    _record_load_metric(
        "conversation_turn_rest_burst",
        {
            "request_count": request_count,
            "elapsed_seconds": round(elapsed_seconds, 6),
            "requests_per_second": round(rps, 4),
            "latency_ms": {
                "p50": round(p50, 3),
                "p95": round(p95, 3),
                "max": round(max_latency, 3),
            },
        },
    )

    print(
        "[load] rest burst "
        f"n={request_count} elapsed_s={elapsed_seconds:.3f} rps={rps:.2f} "
        f"latency_ms(p50={p50:.1f}, p95={p95:.1f}, max={max_latency:.1f})"
    )


def test_stream_repeated_sessions_smoke() -> None:
    app = create_app()
    stream_count = 10
    durations_ms: list[float] = []

    with TestClient(app) as client:
        for i in range(stream_count):
            started = perf_counter()
            events = _collect_stream_events(
                client,
                conversation_id=f"load-stream-{i}",
                message=f"stream smoke {i}",
            )
            durations_ms.append((perf_counter() - started) * 1000)
            assert events[0] == "start"
            assert "chunk" in events
            assert events[-1] == "end"
    p50 = _percentile(durations_ms, 50)
    p95 = _percentile(durations_ms, 95)
    max_duration = max(durations_ms)

    _record_load_metric(
        "stream_repeated_sessions",
        {
            "session_count": stream_count,
            "duration_ms": {
                "p50": round(p50, 3),
                "p95": round(p95, 3),
                "max": round(max_duration, 3),
            },
        },
    )

    print(
        "[load] stream sessions "
        f"n={stream_count} duration_ms(p50={p50:.1f}, "
        f"p95={p95:.1f}, max={max_duration:.1f})"
    )


def test_stream_replay_retry_stability_smoke() -> None:
    app = create_app()
    retry_session_count = 8
    replay_durations_ms: list[float] = []
    turn_count_drifts: list[int] = []

    with TestClient(app) as client:
        for i in range(retry_session_count):
            conversation_id = f"load-replay-{i}"
            request_id = f"load-replay-req-{i}"
            message = f"replay load smoke {i} {uuid4()}"

            with client.websocket_connect(f"/v1/stream/{conversation_id}") as websocket:
                websocket.send_text(
                    json.dumps(
                        {
                            "message": message,
                            "request_id": request_id,
                        }
                    )
                )
                start_event = websocket.receive_json()
                assert start_event["event"] == "start"
                assert start_event["request_id"] == request_id
                assert start_event["replayed"] is False

                first_chunk = websocket.receive_json()
                assert first_chunk["event"] == "chunk"
                assert first_chunk["request_id"] == request_id
                assert first_chunk["index"] == 1
                websocket.close()

            partial_conversation = client.get(f"/v1/conversations/{conversation_id}")
            assert partial_conversation.status_code == 200
            partial_turns = partial_conversation.json()["turns"]
            assert [turn["role"] for turn in partial_turns] == ["user"]

            replay_started = perf_counter()
            replay_events = _collect_stream_payloads_until_end(
                client,
                conversation_id,
                {
                    "message": message,
                    "request_id": request_id,
                },
            )
            replay_durations_ms.append((perf_counter() - replay_started) * 1000)

            assert replay_events[0]["event"] == "start"
            assert replay_events[0]["request_id"] == request_id
            assert replay_events[0]["replayed"] is True
            assert any(event["event"] == "chunk" for event in replay_events)
            assert replay_events[-1]["event"] == "end"
            assert replay_events[-1]["request_id"] == request_id
            assert replay_events[-1]["replayed"] is True

            final_conversation = client.get(f"/v1/conversations/{conversation_id}")
            assert final_conversation.status_code == 200
            final_turns = final_conversation.json()["turns"]
            assert [turn["role"] for turn in final_turns] == ["user", "assistant"]

            expected_turn_count = 2
            turn_count_drifts.append(len(final_turns) - expected_turn_count)

    assert len(replay_durations_ms) == retry_session_count
    assert len(turn_count_drifts) == retry_session_count
    assert all(drift == 0 for drift in turn_count_drifts)

    p50 = _percentile(replay_durations_ms, 50)
    p95 = _percentile(replay_durations_ms, 95)
    max_duration = max(replay_durations_ms)
    non_zero_drifts = sum(1 for drift in turn_count_drifts if drift != 0)
    max_drift = max(turn_count_drifts)

    _record_load_metric(
        "stream_replay_retry_stability",
        {
            "session_count": retry_session_count,
            "replay_duration_ms": {
                "p50": round(p50, 3),
                "p95": round(p95, 3),
                "max": round(max_duration, 3),
            },
            "turn_count_drift": {
                "expected_turns": 2,
                "non_zero_sessions": non_zero_drifts,
                "max": max_drift,
            },
        },
    )

    print(
        "[load] replay retry stability "
        f"n={retry_session_count} replay_ms(p50={p50:.1f}, p95={p95:.1f}, max={max_duration:.1f}) "
        f"turn_drift(max={max_drift}, non_zero={non_zero_drifts})"
    )
