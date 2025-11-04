import time

from aivtuber.orch.jobs import JobRunner
from aivtuber.orch.scheduler import build_scheduler, register_jobs
from aivtuber.orch.state import StateStore
from aivtuber.utils.config import load_config


def test_jobrunner_progress_and_backoff(monkeypatch):
    state = StateStore(":memory:")
    runner = JobRunner(state)
    monkeypatch.setattr(time, "sleep", lambda _: None)

    cfg = {
        "rate_limit_per_sec": 1000,
        "timeout_seconds": 2,
        "backoff_max_seconds": 1,
        "simulate_rate_limit": True,
    }
    for _ in range(6):
        runner.run("mock_increment", cfg)
    assert state.get_progress("mock_increment", "counter", 0) >= 5


def test_scheduler_interval_runs_briefly(monkeypatch):
    cfg = load_config()
    cfg["schedules"] = [
        {
            "name": "test_inc",
            "job": "mock_increment",
            "trigger": "interval",
            "seconds": 1,
            "rate_limit_per_sec": 1000,
            "backoff_max_seconds": 1,
            "timeout_seconds": 2,
            "enabled": True,
        }
    ]
    state = StateStore(":memory:")
    scheduler = build_scheduler(db_path=":memory:")
    monkeypatch.setattr(time, "sleep", lambda _: None)
    register_jobs(scheduler, cfg, state, dry_run=False)
    scheduler.start()
    try:
        time.sleep(0.05)
        time.sleep(0.05)
    finally:
        scheduler.shutdown(wait=False)
    assert state.get_progress("mock_increment", "counter", 0) >= 1
