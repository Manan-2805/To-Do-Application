import datetime
import io
import uuid
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

import pytest
from openpyxl import load_workbook
from sqlalchemy import select

from src.core.exceptions import (
    BadRequestException,
    DuplicateEntityException,
    EntityNotFoundException,
    StorageException,
)
from src.models.attachment import Attachment
from src.models.task import Task, TaskStatus
from src.repositories.task import TaskRepository
from src.services.attachments import attachment_type, cleanup_attachments
from src.services.auth import AuthService
from src.services.storage import get_storage_provider
from src.services.task import TaskService
from src.utils.export import export_tasks_to_excel


PNG = b"\x89PNG\r\n\x1a\nsmall test image"


async def test_due_claim_and_late_completion(db_session, session_factory):
    user = await AuthService(db_session).register_user("late_task", "Password123!")
    service = TaskService(db_session)
    now = datetime.datetime.now(datetime.UTC)
    task = await service.create_task(
        user.id, "Deadline", None, now + datetime.timedelta(hours=1)
    )
    expired = task.created_at
    task.expected_end_time = expired
    task.original_deadline = expired
    await db_session.commit()
    async with session_factory() as first, session_factory() as second:
        assert [
            due.id for due in await TaskRepository(first).get_expired_active_tasks()
        ] == [task.id]
        assert await TaskRepository(second).get_expired_active_tasks() == []
    done = await service.update_task(task.id, user.id, status=TaskStatus.DONE)
    assert done.completed_late is True
    assert done.original_deadline == expired
    assert done.total_time_taken_seconds == 0
    with pytest.raises(DuplicateEntityException):
        await service.update_task(task.id, user.id, task_name="Old edit", version=1)


async def test_missed_task_requires_new_deadline(db_session):
    user = await AuthService(db_session).register_user("missed_task", "Password123!")
    service = TaskService(db_session)
    now = datetime.datetime.now(datetime.UTC)
    task = await service.create_task(
        user.id, "Restart", None, now + datetime.timedelta(hours=1)
    )
    task.status = TaskStatus.MISSED
    task.expected_end_time = task.created_at
    await db_session.commit()
    with pytest.raises(BadRequestException, match="new future deadline"):
        await service.update_task(task.id, user.id, status=TaskStatus.IN_PROGRESS)
    task = await service.update_task(
        task.id,
        user.id,
        status=TaskStatus.IN_PROGRESS,
        expected_end_time=now + datetime.timedelta(days=1),
    )
    assert task.start_time is not None
    assert task.status == TaskStatus.IN_PROGRESS


async def test_failed_replacement_retains_owned_object(db_session):
    auth = AuthService(db_session)
    user = await auth.register_user("attachment_owner", "Password123!")
    other = await auth.register_user("other_owner", "Password123!")
    task = await TaskService(db_session).create_task(
        user.id,
        "Owned",
        None,
        datetime.datetime.now(datetime.UTC) + datetime.timedelta(days=1),
        "shared.png",
        PNG,
    )
    key = task.attachment_id
    assert key is not None
    provider = get_storage_provider()
    with (
        patch.object(
            provider,
            "save_file",
            new_callable=AsyncMock,
            side_effect=StorageException("Test unavailable"),
        ),
        pytest.raises(StorageException),
    ):
        await TaskService(db_session).update_task(
            task.id,
            user.id,
            attachment_name="shared.png",
            attachment_bytes=PNG,
        )
    ledger = list((await db_session.scalars(select(Attachment))).all())
    assert len(ledger) == 2
    assert (await db_session.get(Task, task.id)).attachment_id == key
    assert await provider.get_file(key.hex) == PNG
    with pytest.raises(EntityNotFoundException):
        await TaskService(db_session).get_task_by_id(task.id, other.id)
    await TaskService(db_session).soft_delete_task(task.id, user.id)
    with pytest.raises(EntityNotFoundException):
        await TaskService(db_session).get_task_by_id(task.id, user.id)
    old = await db_session.get(Attachment, key)
    assert old.delete_after > datetime.datetime.now(datetime.UTC) + datetime.timedelta(
        days=6
    )
    for item in ledger:
        item.delete_after = datetime.datetime.now(datetime.UTC) - datetime.timedelta(
            seconds=1
        )
    await db_session.commit()
    await cleanup_attachments(db_session)
    assert list((await db_session.scalars(select(Attachment))).all()) == []


@pytest.mark.parametrize(
    ("filename", "data", "expected"),
    [
        ("a.jpeg", b"\xff\xd8\xff", "image/jpeg"),
        ("b.webp", b"RIFF1234WEBP", "image/webp"),
    ],
)
def test_attachment_accepts_supported_signatures(filename, data, expected):
    assert attachment_type(filename, data) == expected


def test_excel_user_text_remains_literal():
    now = datetime.datetime.now(datetime.UTC)
    task = Task(
        id=uuid.uuid4(),
        task_name="=1+1",
        description="=2+2",
        status=TaskStatus.PENDING,
        expected_end_time=now,
    )
    with io.BytesIO(export_tasks_to_excel([task]).getvalue()) as output:
        workbook = load_workbook(output)
        row = workbook.active[2]
        assert row[1].value == "=1+1"
        assert row[1].data_type == "s"
        assert row[2].data_type == "s"
        assert row[5].value.endswith("+00:00")


async def test_cookie_rotation_and_logout_revoke_family(client):
    payload = {"username": "cookie_scope", "password": "Password123!"}
    assert (
        await client.post(
            "/api/v1/auth/signup",
            json={
                **payload,
                "confirm_password": payload["password"],
            },
        )
    ).status_code == 201
    assert (await client.post("/api/v1/auth/login", json=payload)).status_code == 200
    initial = client.cookies["refresh_token"]
    assert (await client.get("/api/v1/auth/me")).status_code == 200
    response = await client.post("/api/v1/auth/refresh")
    assert response.status_code == 200
    assert client.cookies["refresh_token"] != initial
    assert "httponly" in response.headers["set-cookie"].lower()
    assert (await client.post("/api/v1/auth/logout")).status_code == 200
    assert "refresh_token" not in client.cookies
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401


async def test_cross_origin_mutation_is_denied(client):
    result = await client.post(
        "/api/v1/auth/signup", headers={"origin": "https://outside.example"}
    )
    assert result.status_code == 403
    assert result.json()["error"]["code"] == "FORBIDDEN_ORIGIN"


async def test_native_auth_forms_redirect_and_restore_session(client):
    browser_auth = "/api/v1/auth/browser"
    auth = "/api/v1/auth"
    payload = {"username": "browser_forms", "password": "Password123!"}
    invalid = await client.post(f"{browser_auth}/signup", data=payload)
    assert invalid.headers["location"] == "/signup?error=INVALID_SIGNUP"
    signup_data = {**payload, "confirm_password": payload["password"]}
    signup = await client.post(f"{browser_auth}/signup", data=signup_data)
    assert signup.status_code == 303
    assert signup.headers["location"] == "/dashboard"
    assert signup.headers["cache-control"] == "no-store"
    assert "httponly" in signup.headers["set-cookie"].lower()
    assert (await client.get(f"{auth}/me")).json()["data"]["username"] == payload[
        "username"
    ]
    assert (await client.post(f"{auth}/logout")).status_code == 200
    duplicate = await client.post(f"{browser_auth}/signup", data=signup_data)
    assert duplicate.headers["location"] == "/signup?error=CONFLICT"
    rejected = await client.post(
        f"{browser_auth}/login", data={**payload, "password": "wrong-password"}
    )
    assert rejected.headers["location"] == "/login?error=UNAUTHORIZED"
    assert "set-cookie" not in rejected.headers
    login = await client.post(f"{browser_auth}/login", data=payload)
    assert login.status_code == 303
    assert login.headers["location"] == "/dashboard"
    assert (await client.get(f"{auth}/me")).status_code == 200


async def test_attachment_http_owner_removal_and_isolation(client, db_session):
    service = AuthService(db_session)
    password = "Password123!"
    owner = await service.register_user("route_owner", password)
    await service.register_user("route_other", password)
    task = await TaskService(db_session).create_task(
        owner.id,
        "Private",
        None,
        datetime.datetime.now(datetime.UTC) + datetime.timedelta(days=1),
        "photo.png",
        PNG,
    )
    task_url = f"/api/v1/tasks/{task.id}"
    attachment_url = f"{task_url}/attachment"

    async def login(username: str):
        response = await client.post(
            "/api/v1/auth/login", json={"username": username, "password": password}
        )
        assert response.status_code == 200

    await login("route_other")
    assert (await client.get(task_url)).status_code == 404
    assert (await client.get(attachment_url)).status_code == 404
    assert (
        await client.get(attachment_url, params={"inline": "true"})
    ).status_code == 404
    assert (await client.delete(attachment_url)).status_code == 404

    await login("route_owner")
    metadata = await client.get(task_url)
    assert metadata.json()["data"]["version"] == 1
    attachment = await client.get(attachment_url)
    assert attachment.status_code == 200
    assert attachment.content == PNG
    assert attachment.headers["cache-control"] == "private, no-store"
    assert attachment.headers["content-disposition"].startswith("attachment;")
    inline = await client.get(attachment_url, params={"inline": "true"})
    assert inline.status_code == 200
    assert inline.content == PNG
    assert inline.headers["content-disposition"] == "inline; filename*=UTF-8''photo.png"
    assert (await client.delete(attachment_url)).status_code == 204
    assert (await client.delete(attachment_url)).status_code == 204
    assert (await client.get(attachment_url)).status_code == 404
    updated = await client.get(task_url)
    assert updated.json()["data"]["version"] == 2


async def test_exports_and_audit_are_scoped_to_the_signed_in_user(client, db_session):
    password = "Password123!"
    auth = AuthService(db_session)
    tasks = TaskService(db_session)
    deadline = datetime.datetime.now(datetime.UTC) + datetime.timedelta(days=1)
    for username, title in [
        ("report_owner", "=1+1"),
        ("report_other", "Private task"),
    ]:
        user = await auth.register_user(username, password)
        await tasks.create_task(user.id, title, None, deadline)
    assert (
        await client.post(
            "/api/v1/auth/login",
            json={"username": "report_owner", "password": password},
        )
    ).status_code == 200

    options = {
        "time_zone": "America/New_York",
        "date_format": "dmy",
        "time_format": "12h-seconds",
    }
    excel = await client.get("/api/v1/tasks/export/excel", params=options)
    assert excel.status_code == 200
    with io.BytesIO(excel.content) as output:
        with_workbook = load_workbook(output)
        assert with_workbook.active.max_row == 2
        cell = with_workbook.active["B2"]
        assert (cell.value, cell.data_type) == ("=1+1", "s")
        expected = deadline.astimezone(ZoneInfo("America/New_York"))
        assert with_workbook.active["F2"].value == expected.strftime(
            "%d/%m/%Y %I:%M:%S %p"
        )
        assert with_workbook.active["F2"].alignment.wrap_text is True
        assert "America/New_York" in with_workbook.active["F1"].value
        with_workbook.close()

    pdf = await client.get("/api/v1/tasks/export/pdf", params=options)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-")
    assert (
        await client.get(
            "/api/v1/tasks/export/pdf", params={"time_zone": "Unknown/Place"}
        )
    ).status_code == 400
    audit = await client.get("/api/v1/audit/")
    assert audit.status_code == 200
    entries = audit.json()["data"]["audits"]
    assert sum(entry["action"] == "task_create" for entry in entries) == 1
    assert sum(entry["action"] == "export" for entry in entries) == 2
