from __future__ import annotations

import time
from typing import Optional

from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from aivtuber.utils.config import load_config
from aivtuber.utils.logging import get_logger

from .jobs import JobRunner
from .state import StateStore

log = get_logger()


def _execute_job(job_cfg: dict, job_name: str, state_db: str) -> None:
    """Entry point used by persisted schedules (pickle-friendly)."""

    state = StateStore(state_db)
    runner = JobRunner(state)
    log.info("job.start", job=job_name)
    runner.run(job_name, job_cfg)


def build_scheduler(db_path: str = "data/state.sqlite") -> BackgroundScheduler:
    """Return a scheduler configured with a job store.

    In tests we use an in-memory database; APScheduler's SQLAlchemy job store would
    try to pickle callables which breaks for locally defined closures. Falling back
    to the in-process memory job store keeps the behaviour lightweight while still
    exercising the scheduling logic.
    """

    if db_path == ":memory:":
        jobstores = {"default": MemoryJobStore()}
    else:
        jobstores = {"default": SQLAlchemyJobStore(url=f"sqlite:///{db_path}")}
    return BackgroundScheduler(jobstores=jobstores, timezone="UTC")


def register_jobs(
    scheduler: BackgroundScheduler,
    cfg: dict,
    state: StateStore,
    dry_run: bool = False,
) -> None:
    """Register configured jobs on the scheduler."""

    schedules = cfg.get("schedules", []) or []
    jobstore = scheduler._jobstores.get("default")
    use_memory_store = isinstance(jobstore, MemoryJobStore)
    runner = JobRunner(state)

    for schedule in schedules:
        if not schedule.get("enabled", True):
            continue

        job_name = schedule["job"]
        trigger_type = schedule.get("trigger", "interval")

        if trigger_type == "interval":
            seconds = int(schedule.get("seconds", 60))
            trigger = IntervalTrigger(seconds=seconds)
        elif trigger_type == "cron":
            trigger = CronTrigger.from_crontab(schedule.get("cron", "*/5 * * * *"))
        else:
            raise ValueError(f"Unsupported trigger: {trigger_type}")

        if dry_run:
            log.info(
                "job.register(dry)",
                name=schedule["name"],
                job=job_name,
                trigger=trigger_type,
            )
            continue

        if use_memory_store:
            # In-memory job store – closures are fine and keep shared state instance.
            def _task(_job_name: str = job_name, _cfg: dict = schedule.copy()) -> None:
                log.info("job.start", job=_job_name)
                runner.run(_job_name, _cfg)

            callable_ref = _task
            callable_kwargs = {}
        else:
            callable_ref = _execute_job
            callable_kwargs = {
                "job_cfg": schedule.copy(),
                "job_name": job_name,
                "state_db": state.db_path,
            }

        scheduler.add_job(
            callable_ref,
            trigger,
            id=schedule["name"],
            replace_existing=True,
            max_instances=1,
            **({"kwargs": callable_kwargs} if callable_kwargs else {}),
        )


def run_orchestrator(
    dry_run: bool = False,
    once: Optional[str] = None,
    run_for: Optional[float] = None,
) -> None:
    """Run the orchestrator in continuous or single-job mode."""
    cfg = load_config()
    state_db = cfg.get("io", {}).get("state_db", "data/state.sqlite")
    state = StateStore(state_db)
    scheduler = build_scheduler(state_db)

    if once:
        runner = JobRunner(state)
        schedule = next(
            (
                s
                for s in (cfg.get("schedules") or [])
                if s.get("job") == once or s.get("name") == once
            ),
            None,
        )
        if not schedule:
            raise SystemExit(f"Unknown job name in schedules: {once}")
        runner.run(schedule.get("job"), schedule)
        return

    register_jobs(scheduler, cfg, state, dry_run=dry_run)
    if dry_run:
        return

    scheduler.start()
    try:
        if run_for:
            time.sleep(float(run_for))
        else:
            while True:
                time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        scheduler.shutdown(wait=False)
