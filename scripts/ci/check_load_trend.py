from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _metric(data: dict[str, Any], path: tuple[str, ...]) -> float | None:
    current: Any = data
    for key in path:
        if not isinstance(current, dict) or key not in current:
            return None
        current = current[key]
    if isinstance(current, (int, float)):
        return float(current)
    return None


def _emit_warning(message: str) -> None:
    print(f"::warning::{message}")
    print(f"[load-trend] warning: {message}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Warn-only load trend checker for VoiceForge load smoke metrics."
    )
    parser.add_argument(
        "--current",
        required=True,
        type=Path,
        help="Path to current load metrics JSON file.",
    )
    parser.add_argument(
        "--previous",
        required=True,
        type=Path,
        help="Path to previous load metrics JSON file.",
    )
    parser.add_argument(
        "--warn-threshold-percent",
        type=float,
        default=20.0,
        help="Warn when a metric rises above this percentage compared to previous.",
    )
    parser.add_argument(
        "--warn-replay-turn-drift-max",
        type=int,
        default=0,
        help=(
            "Warn when replay turn-count drift non_zero_sessions exceeds this value. "
            "Set to 0 for strict no-drift behavior."
        ),
    )
    parser.add_argument(
        "--warn-replay-turn-drift-increase-percent",
        type=float,
        default=None,
        help=(
            "Optional warn-only threshold for replay turn-count drift increase percentage "
            "compared to previous. Disabled when omitted."
        ),
    )
    args = parser.parse_args()

    if not args.current.exists():
        print(f"[load-trend] current metrics file not found: {args.current}")
        return 0

    if not args.previous.exists():
        print(f"[load-trend] previous metrics file not found: {args.previous}; skipping.")
        return 0

    current = _load_json(args.current)
    previous = _load_json(args.previous)

    metric_paths: dict[str, tuple[str, ...]] = {
        "rest_p95_ms": ("results", "conversation_turn_rest_burst", "latency_ms", "p95"),
        "stream_p95_ms": ("results", "stream_repeated_sessions", "duration_ms", "p95"),
        "stream_replay_p95_ms": (
            "results",
            "stream_replay_retry_stability",
            "replay_duration_ms",
            "p95",
        ),
    }
    replay_turn_drift_path = (
        "results",
        "stream_replay_retry_stability",
        "turn_count_drift",
        "non_zero_sessions",
    )

    print("[load-trend] comparing current metrics against previous artifact")
    print(f"[load-trend] threshold={args.warn_threshold_percent:.1f}%")
    print(f"[load-trend] replay_turn_drift_max={args.warn_replay_turn_drift_max}")
    if args.warn_replay_turn_drift_increase_percent is None:
        print("[load-trend] replay_turn_drift_increase_percent=disabled")
    else:
        print(
            "[load-trend] replay_turn_drift_increase_percent="
            f"{args.warn_replay_turn_drift_increase_percent:.1f}%"
        )
    warned = False

    for metric_name, metric_path in metric_paths.items():
        current_value = _metric(current, metric_path)
        previous_value = _metric(previous, metric_path)

        if current_value is None or previous_value is None:
            print(
                f"[load-trend] {metric_name}: unavailable "
                f"(current={current_value}, previous={previous_value})"
            )
            continue

        if previous_value <= 0:
            print(
                f"[load-trend] {metric_name}: previous={previous_value:.3f} "
                f"current={current_value:.3f} delta=unbounded"
            )
            continue

        delta_percent = ((current_value - previous_value) / previous_value) * 100
        print(
            f"[load-trend] {metric_name}: previous={previous_value:.3f} "
            f"current={current_value:.3f} delta={delta_percent:+.2f}%"
        )

        if delta_percent > args.warn_threshold_percent:
            _emit_warning(
                f"Load metric {metric_name} increased by {delta_percent:.2f}% "
                f"(threshold {args.warn_threshold_percent:.1f}%)."
            )
            warned = True

    current_replay_turn_drift = _metric(current, replay_turn_drift_path)
    previous_replay_turn_drift = _metric(previous, replay_turn_drift_path)
    if current_replay_turn_drift is None:
        print(
            "[load-trend] stream_replay_turn_drift_non_zero_sessions: unavailable "
            f"(current={current_replay_turn_drift}, previous={previous_replay_turn_drift})"
        )
    else:
        previous_display = (
            "n/a" if previous_replay_turn_drift is None else str(int(previous_replay_turn_drift))
        )
        print(
            "[load-trend] stream_replay_turn_drift_non_zero_sessions: "
            f"previous={previous_display} current={int(current_replay_turn_drift)}"
        )
        replay_turn_drift_max_warned = False
        if current_replay_turn_drift > args.warn_replay_turn_drift_max:
            _emit_warning(
                "Replay turn-count drift detected in load smoke "
                f"(non_zero_sessions={int(current_replay_turn_drift)}, "
                f"max={args.warn_replay_turn_drift_max})."
            )
            warned = True
            replay_turn_drift_max_warned = True

        if (
            not replay_turn_drift_max_warned
            and
            args.warn_replay_turn_drift_increase_percent is not None
            and previous_replay_turn_drift is not None
        ):
            if previous_replay_turn_drift <= 0:
                if current_replay_turn_drift > previous_replay_turn_drift:
                    _emit_warning(
                        "Replay turn-count drift increase is unbounded "
                        f"(previous={int(previous_replay_turn_drift)}, "
                        f"current={int(current_replay_turn_drift)})."
                    )
                    warned = True
                else:
                    print(
                        "[load-trend] stream_replay_turn_drift_delta_percent: "
                        f"previous={int(previous_replay_turn_drift)} "
                        f"current={int(current_replay_turn_drift)} delta=+0.00%"
                    )
            else:
                replay_turn_drift_delta_percent = (
                    (current_replay_turn_drift - previous_replay_turn_drift)
                    / previous_replay_turn_drift
                ) * 100
                print(
                    "[load-trend] stream_replay_turn_drift_delta_percent: "
                    f"previous={int(previous_replay_turn_drift)} "
                    f"current={int(current_replay_turn_drift)} "
                    f"delta={replay_turn_drift_delta_percent:+.2f}%"
                )
                if replay_turn_drift_delta_percent > args.warn_replay_turn_drift_increase_percent:
                    _emit_warning(
                        "Replay turn-count drift increased by "
                        f"{replay_turn_drift_delta_percent:.2f}% "
                        f"(threshold {args.warn_replay_turn_drift_increase_percent:.1f}%)."
                    )
                    warned = True

    if not warned:
        print("[load-trend] no warning thresholds exceeded.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
