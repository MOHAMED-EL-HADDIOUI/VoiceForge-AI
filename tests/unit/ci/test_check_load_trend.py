from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest


SCRIPT_PATH = Path(__file__).resolve().parents[3] / "scripts" / "ci" / "check_load_trend.py"
SPEC = importlib.util.spec_from_file_location("check_load_trend", SCRIPT_PATH)
assert SPEC is not None
assert SPEC.loader is not None
CHECK_LOAD_TREND = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK_LOAD_TREND)


def _write_metrics(path: Path, *, replay_drift_non_zero_sessions: int) -> None:
    payload = {
        "results": {
            "conversation_turn_rest_burst": {
                "latency_ms": {
                    "p95": 100.0,
                }
            },
            "stream_repeated_sessions": {
                "duration_ms": {
                    "p95": 100.0,
                }
            },
            "stream_replay_retry_stability": {
                "replay_duration_ms": {
                    "p95": 100.0,
                },
                "turn_count_drift": {
                    "non_zero_sessions": replay_drift_non_zero_sessions,
                },
            },
        }
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def _run_main(
    monkeypatch: pytest.MonkeyPatch,
    current_path: Path,
    previous_path: Path,
    *extra_args: str,
) -> int:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "check_load_trend.py",
            "--current",
            str(current_path),
            "--previous",
            str(previous_path),
            *extra_args,
        ],
    )
    return CHECK_LOAD_TREND.main()


def test_replay_turn_drift_warns_by_default(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    current = tmp_path / "current.json"
    previous = tmp_path / "previous.json"
    _write_metrics(current, replay_drift_non_zero_sessions=1)
    _write_metrics(previous, replay_drift_non_zero_sessions=0)

    exit_code = _run_main(monkeypatch, current, previous)
    assert exit_code == 0

    output = capsys.readouterr().out
    assert "replay_turn_drift_max=0" in output
    assert "Replay turn-count drift detected in load smoke" in output


def test_replay_turn_drift_threshold_can_suppress_warning(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    current = tmp_path / "current.json"
    previous = tmp_path / "previous.json"
    _write_metrics(current, replay_drift_non_zero_sessions=1)
    _write_metrics(previous, replay_drift_non_zero_sessions=0)

    exit_code = _run_main(
        monkeypatch,
        current,
        previous,
        "--warn-replay-turn-drift-max",
        "1",
    )
    assert exit_code == 0

    output = capsys.readouterr().out
    assert "replay_turn_drift_max=1" in output
    assert "Replay turn-count drift detected in load smoke" not in output
    assert "no warning thresholds exceeded." in output


def test_replay_turn_drift_increase_percent_warns_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    current = tmp_path / "current.json"
    previous = tmp_path / "previous.json"
    _write_metrics(current, replay_drift_non_zero_sessions=2)
    _write_metrics(previous, replay_drift_non_zero_sessions=1)

    exit_code = _run_main(
        monkeypatch,
        current,
        previous,
        "--warn-replay-turn-drift-max",
        "10",
        "--warn-replay-turn-drift-increase-percent",
        "50",
    )
    assert exit_code == 0

    output = capsys.readouterr().out
    assert "replay_turn_drift_increase_percent=50.0%" in output
    assert "stream_replay_turn_drift_delta_percent" in output
    assert "Replay turn-count drift increased by 100.00%" in output


def test_replay_turn_drift_increase_percent_can_suppress_warning(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    current = tmp_path / "current.json"
    previous = tmp_path / "previous.json"
    _write_metrics(current, replay_drift_non_zero_sessions=2)
    _write_metrics(previous, replay_drift_non_zero_sessions=1)

    exit_code = _run_main(
        monkeypatch,
        current,
        previous,
        "--warn-replay-turn-drift-max",
        "10",
        "--warn-replay-turn-drift-increase-percent",
        "150",
    )
    assert exit_code == 0

    output = capsys.readouterr().out
    assert "replay_turn_drift_increase_percent=150.0%" in output
    assert "Replay turn-count drift increased by" not in output
    assert "no warning thresholds exceeded." in output


def test_replay_turn_drift_increase_percent_warns_on_unbounded_increase(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    current = tmp_path / "current.json"
    previous = tmp_path / "previous.json"
    _write_metrics(current, replay_drift_non_zero_sessions=1)
    _write_metrics(previous, replay_drift_non_zero_sessions=0)

    exit_code = _run_main(
        monkeypatch,
        current,
        previous,
        "--warn-replay-turn-drift-max",
        "10",
        "--warn-replay-turn-drift-increase-percent",
        "50",
    )
    assert exit_code == 0

    output = capsys.readouterr().out
    assert "Replay turn-count drift increase is unbounded" in output


def test_replay_turn_drift_increase_warning_is_suppressed_when_max_guard_already_warns(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    current = tmp_path / "current.json"
    previous = tmp_path / "previous.json"
    _write_metrics(current, replay_drift_non_zero_sessions=2)
    _write_metrics(previous, replay_drift_non_zero_sessions=1)

    exit_code = _run_main(
        monkeypatch,
        current,
        previous,
        "--warn-replay-turn-drift-max",
        "0",
        "--warn-replay-turn-drift-increase-percent",
        "50",
    )
    assert exit_code == 0

    output = capsys.readouterr().out
    assert "Replay turn-count drift detected in load smoke" in output
    assert "Replay turn-count drift increased by" not in output


def test_replay_turn_drift_increase_percent_disabled_by_default(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    current = tmp_path / "current.json"
    previous = tmp_path / "previous.json"
    _write_metrics(current, replay_drift_non_zero_sessions=2)
    _write_metrics(previous, replay_drift_non_zero_sessions=1)

    exit_code = _run_main(
        monkeypatch,
        current,
        previous,
        "--warn-replay-turn-drift-max",
        "10",
    )
    assert exit_code == 0

    output = capsys.readouterr().out
    assert "replay_turn_drift_increase_percent=disabled" in output
    assert "stream_replay_turn_drift_delta_percent" not in output
    assert "Replay turn-count drift increase is unbounded" not in output
    assert "Replay turn-count drift increased by" not in output
    assert "no warning thresholds exceeded." in output
