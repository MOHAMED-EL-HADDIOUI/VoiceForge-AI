from __future__ import annotations

import random
import re
import time
from collections import defaultdict
from threading import Lock
from typing import Any, Callable


class PromptRegistry:
    def __init__(self) -> None:
        self._lock = Lock()
        self._prompts: dict[str, dict[str, Any]] = defaultdict(dict)
        self._usage_counts: dict[str, int] = defaultdict(int)
        self._latency_sums: dict[str, float] = defaultdict(float)
        self._latency_counts: dict[str, int] = defaultdict(int)

    def register(
        self,
        name: str,
        template: str,
        version: str = "v1",
        description: str = "",
    ) -> None:
        with self._lock:
            if name not in self._prompts:
                self._prompts[name] = {}
            self._prompts[name][version] = {
                "template": template,
                "description": description,
                "created_at": time.time(),
            }

    def get(self, name: str, version: str = "v1") -> str | None:
        with self._lock:
            return self._prompts.get(name, {}).get(version, {}).get("template")

    def versions(self, name: str) -> list[str]:
        with self._lock:
            return list(self._prompts.get(name, {}).keys())

    def render(
        self,
        name: str,
        version: str = "v1",
        **kwargs: Any,
    ) -> str | None:
        template = self.get(name, version)
        if template is None:
            return None

        try:
            return template.format(**kwargs)
        except KeyError:
            return template

    def render_jinja2(
        self,
        name: str,
        version: str = "v1",
        **kwargs: Any,
    ) -> str | None:
        try:
            from jinja2 import Template
        except ImportError:
            return self.render(name, version, **kwargs)

        template_str = self.get(name, version)
        if template_str is None:
            return None

        try:
            template = Template(template_str)
            return template.render(**kwargs)
        except Exception:
            return None

    def record_usage(
        self,
        name: str,
        version: str,
        latency_ms: float,
    ) -> None:
        key = f"{name}:{version}"
        with self._lock:
            self._usage_counts[key] += 1
            self._latency_sums[key] += latency_ms
            self._latency_counts[key] += 1

    def get_stats(self, name: str) -> dict[str, Any]:
        with self._lock:
            stats = {}
            for version in self.versions(name):
                key = f"{name}:{version}"
                usage_count = self._usage_counts.get(key, 0)
                latency_sum = self._latency_sums.get(key, 0)
                latency_count = self._latency_counts.get(key, 0)
                avg_latency = latency_sum / latency_count if latency_count > 0 else 0

                stats[version] = {
                    "usage_count": usage_count,
                    "avg_latency_ms": avg_latency,
                }
            return stats

    def traffic_split(
        self,
        name_a: str,
        name_b: str,
        ratio: float = 0.5,
    ) -> str:
        if not 0 <= ratio <= 1:
            ratio = 0.5
        if random.random() < ratio:
            return name_a
        return name_b

    def ab_test(
        self,
        name_a: str,
        version_a: str,
        name_b: str,
        version_b: str,
        ratio: float = 0.5,
    ) -> tuple[str, str]:
        chosen = self.traffic_split(name_a, name_b, ratio)
        if chosen == name_a:
            return name_a, version_a
        return name_b, version_b


_default_registry: PromptRegistry | None = None


def get_prompt_registry() -> PromptRegistry:
    global _default_registry
    if _default_registry is None:
        _default_registry = PromptRegistry()
    return _default_registry
