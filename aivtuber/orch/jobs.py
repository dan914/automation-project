from __future__ import annotations

import time
from typing import Any, Callable, Dict

from aivtuber.utils.logging import get_logger

from .ratelimit import TokenBucket
from .state import StateStore

log = get_logger()


class RateLimitError(Exception):
    def __init__(self, status: int = 429, msg: str = "rate limited") -> None:
        super().__init__(msg)
        self.status = status


def default_backoff_seconds(
    attempt: int,
    base: float = 1.0,
    cap: float = 60.0,
) -> float:
    import math
    import random

    exp = min(cap, base * (2 ** (attempt - 1)))
    jitter = random.uniform(0, exp / 4)
    return min(cap, exp + jitter)


class JobRunner:
    """Executes a registered job with rate limiting, backoff, and audit logging."""

    def __init__(self, state: StateStore) -> None:
        self.state = state
        self.registry: Dict[str, Callable[[dict, StateStore], Any]] = {
            "mock_increment": self.job_mock_increment,
        }

    def register(self, name: str, func: Callable[[dict, StateStore], Any]) -> None:
        self.registry[name] = func

    def run(self, job_name: str, job_cfg: dict) -> dict:
        rate_per_sec = float(job_cfg.get("rate_limit_per_sec", 1.0))
        bucket = TokenBucket(rate_per_sec, capacity=max(rate_per_sec, 1.0))

        timeout = float(job_cfg.get("timeout_seconds", 60))
        backoff_cap = float(job_cfg.get("backoff_max_seconds", 60))
        started = time.time()
        attempt = 0

        result_info = {
            "ok": False,
            "attempts": 0,
            "duration": 0.0,
            "slept": 0.0,
            "error": None,
        }

        while True:
            attempt += 1
            result_info["attempts"] = attempt
            if time.time() - started > timeout:
                result_info["duration"] = time.time() - started
                result_info["error"] = "timeout"
                break

            slept = bucket.acquire(1.0)
            result_info["slept"] += slept

            try:
                func = self.registry.get(job_name)
                if not func:
                    raise RuntimeError(f"Unknown job: {job_name}")
                payload = func(job_cfg, self.state)
                result_info["payload"] = payload
                result_info["ok"] = True
                break
            except RateLimitError as exc:
                backoff = default_backoff_seconds(attempt, base=1.0, cap=backoff_cap)
                log.warning(
                    "job.backoff",
                    job=job_name,
                    attempt=attempt,
                    status=getattr(exc, "status", 0),
                    sleep=backoff,
                )
                time.sleep(backoff)
            except Exception as exc:  # pragma: no cover - error surface is logged
                result_info["error"] = str(exc)
                break

        result_info["duration"] = time.time() - started
        self.state.append_log(job_name, "run_result", result_info)
        log.info("job.run_result", job=job_name, **result_info)
        return result_info

    def job_mock_increment(self, cfg: dict, state: StateStore) -> dict:
        job_id = "mock_increment"
        counter = state.get_progress(job_id, "counter", 0)
        if cfg.get("simulate_rate_limit", True):
            triggered = state.get_progress(job_id, "rate_limit_triggered", False)
            if not triggered and (counter + 1) % 5 == 0:
                state.save_progress(job_id, "rate_limit_triggered", True)
                raise RateLimitError(429, "simulated 429")
            # Clear flag after the retry succeeds.
            state.save_progress(job_id, "rate_limit_triggered", False)
        state.save_progress(job_id, "counter", counter + 1)
        return {"counter": counter + 1}
