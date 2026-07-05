"""@tracked_job — writes a job_runs row for every worker task execution.

Error messages are passed through the SecretRedactor before storage.
DB-write failures are logged and swallowed so observability problems never
break the job itself.
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, ParamSpec, TypeVar

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.redactor import redactor
from app.models.job_run import JobRun

logger = logging.getLogger(__name__)

P = ParamSpec("P")
R = TypeVar("R")

_sessionmaker: sessionmaker[Session] | None = None


def get_sync_sessionmaker() -> sessionmaker[Session]:
    """Lazily created sync sessionmaker for Celery workers.
    Tests monkeypatch this function."""
    global _sessionmaker
    if _sessionmaker is None:
        engine = create_engine(get_settings().database.sync_url, pool_pre_ping=True)
        _sessionmaker = sessionmaker(bind=engine)
    return _sessionmaker


def _extract_records(result: Any) -> int | None:
    if isinstance(result, dict):
        value = result.get("records_processed")
        if isinstance(value, int):
            return value
    return None


def tracked_job(
    job_name: str, provider: str | None = None
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    def decorator(fn: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(fn)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            started_at = datetime.now(UTC)
            status = "success"
            error_message: str | None = None
            records: int | None = None
            try:
                result = fn(*args, **kwargs)
                records = _extract_records(result)
                return result
            except Exception as exc:
                status = "failure"
                error_message = redactor.redact(str(exc))[:500]
                raise
            finally:
                finished_at = datetime.now(UTC)
                duration_ms = int((finished_at - started_at).total_seconds() * 1000)
                try:
                    session_factory = get_sync_sessionmaker()
                    with session_factory() as session:
                        session.add(
                            JobRun(
                                job_name=job_name,
                                status=status,
                                started_at=started_at,
                                finished_at=finished_at,
                                duration_ms=duration_ms,
                                provider=provider,
                                records_processed=records,
                                error_message=error_message,
                            )
                        )
                        session.commit()
                except Exception:
                    logger.exception("Failed to write job_runs row for %s", job_name)

        return wrapper

    return decorator
