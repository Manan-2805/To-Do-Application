import asyncio
import datetime

from sqlalchemy import func, select

from src.core.exceptions import RefreshOverlapException
from src.models.audit import AuditLog
from src.models.task import TaskStatus
from src.services.auth import AuthService
from src.services.task import TaskService


async def test_refresh_concurrency_has_one_successor(db_session, session_factory):
    auth = AuthService(db_session)
    await auth.register_user("refresh_race", "Password123!")
    _, refresh, _ = await auth.login_user(
        "refresh_race", "Password123!", "local", "test"
    )

    async def rotate():
        async with session_factory() as session:
            return await AuthService(session).refresh_session(refresh, "local", "test")

    results = await asyncio.gather(rotate(), rotate(), return_exceptions=True)
    assert sum(isinstance(result, tuple) for result in results) == 1
    assert sum(isinstance(result, RefreshOverlapException) for result in results) == 1


async def test_completion_race_preserves_first_completion(db_session, session_factory):
    user = await AuthService(db_session).register_user("task_race", "Password123!")
    task = await TaskService(db_session).create_task(
        user.id,
        " concurrent task ",
        None,
        datetime.datetime.now(datetime.UTC) + datetime.timedelta(days=1),
    )
    assert task.start_time is None

    async def complete():
        async with session_factory() as session:
            updated = await TaskService(session).update_task(
                task.id, user.id, status=TaskStatus.DONE
            )
            return (
                updated.start_time,
                updated.actual_end_time,
                updated.total_time_taken_seconds,
            )

    first, second = await asyncio.gather(complete(), complete())
    assert first == second
    assert first[0] is not None
    assert first[0] == first[1]
    assert first[2] == 0
    count = await db_session.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(AuditLog.action == "task_update")
    )
    assert count == 1
