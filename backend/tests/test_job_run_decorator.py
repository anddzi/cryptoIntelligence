from __future__ import annotations

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.job_run import JobRun
from app.workers import decorators
from app.workers.decorators import tracked_job


@pytest.fixture
def sync_sessionmaker(monkeypatch: pytest.MonkeyPatch) -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(decorators, "get_sync_sessionmaker", lambda: factory)
    return factory


def test_success_row_written(sync_sessionmaker: sessionmaker[Session]) -> None:
    @tracked_job("demo_job", provider="coingecko")
    def job() -> dict[str, int]:
        return {"records_processed": 5}

    assert job() == {"records_processed": 5}

    with sync_sessionmaker() as session:
        row = session.execute(select(JobRun)).scalar_one()
    assert row.job_name == "demo_job"
    assert row.status == "success"
    assert row.provider == "coingecko"
    assert row.records_processed == 5
    assert row.duration_ms is not None and row.duration_ms >= 0
    assert row.error_message is None


def test_failure_row_written_and_redacted(
    sync_sessionmaker: sessionmaker[Session],
) -> None:
    @tracked_job("failing_job")
    def job() -> None:
        raise ValueError("auth failed with key sk-ant-supersecret123456")

    with pytest.raises(ValueError):
        job()

    with sync_sessionmaker() as session:
        row = session.execute(select(JobRun)).scalar_one()
    assert row.status == "failure"
    assert row.error_message is not None
    assert "sk-ant-supersecret123456" not in row.error_message
    assert "[REDACTED:anthropic_key]" in row.error_message


def test_heartbeat_task_runs(sync_sessionmaker: sessionmaker[Session]) -> None:
    from app.workers.tasks.heartbeat import heartbeat

    result = heartbeat()
    assert result == {"ok": True, "records_processed": 0}

    with sync_sessionmaker() as session:
        row = session.execute(select(JobRun)).scalar_one()
    assert row.job_name == "heartbeat"
    assert row.status == "success"


def test_db_write_failure_does_not_break_job(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken_factory() -> None:
        raise RuntimeError("no database")

    monkeypatch.setattr(decorators, "get_sync_sessionmaker", broken_factory)

    @tracked_job("resilient_job")
    def job() -> str:
        return "done"

    assert job() == "done"  # observability failure is swallowed
