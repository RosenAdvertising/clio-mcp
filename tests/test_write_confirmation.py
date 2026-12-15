"""Exercise both sides of the approval gate through a real in-process client."""

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from gold_adapter import WRITE_SAMPLES
from mcp import Client
import pytest
import requests

from clio_mcp import client, credentials, files, server


@pytest.mark.asyncio
@pytest.mark.parametrize("name", WRITE_SAMPLES)
async def test_preview_then_confirm(name, monkeypatch):
    calls = []

    def request(session, method, url, **kwargs):
        path = urlsplit(url).path.removeprefix("/api/v4/")
        calls.append((method, path))
        if path in ("practice_areas", "calendars"):
            data = [{"id": 1, "name": "Family"}]
        elif path.startswith("documents"):
            data = {
                "id": 9,
                "latest_document_version": {
                    "put_url": "https://storage.example/upload",
                    "download_url": "https://storage.example/download",
                },
            }
        else:
            data = {"id": 42}
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps({"data": data}).encode()
        return response

    def transfer(method, url, **kwargs):
        calls.append((method, "storage"))
        if method == "GET":
            kwargs["sink"].write(b"sample")
        else:
            assert kwargs["source"].read() == b"sample"
        return 6

    monkeypatch.setattr(requests.Session, "request", request)
    monkeypatch.setattr(client, "transfer", transfer)
    directory = Path(os.environ["CLIO_MCP_FILES_DIR"])
    args = WRITE_SAMPLES[name]
    async with Client(server.mcp, cache=None) as session:
        tools = (await session.list_tools()).tools
        assert {
            t.name for t in tools if not t.annotations.read_only_hint
        } == WRITE_SAMPLES.keys()
        # No credentials, files or vendor access are necessary to preview a change.
        for arguments in (args, dict(args, confirm=False)):
            result = await session.call_tool(name, arguments)
            assert not result.is_error
            preview = json.loads(result.content[0].text)
            assert preview["status"] == "confirmation_required"
            assert preview["action"] == name
            assert result.structured_content["status"] == preview["status"]
            assert preview["retry_with"] == {"confirm": True}
            assert not directory.exists()
            assert calls == []

        credentials.set_token_cache(
            credentials.LOCAL_SUBJECT, "user@example.test", {"access_token": "sample"}
        )
        for invalid in ("true", 1):
            rejected = await session.call_tool(name, dict(args, confirm=invalid))
            assert rejected.is_error
            assert calls == []

        if name == "upload_document":
            (files.files_directory() / "draft.txt").write_bytes(b"sample")
        confirmed = await session.call_tool(name, dict(args, confirm=True))
        assert not confirmed.is_error
        assert "error" not in confirmed.content[0].text
        assert "confirmation_required" not in confirmed.content[0].text
        if name == "download_document":
            assert calls == [("GET", "documents/9"), ("GET", "storage")]
            assert (directory / "copy.txt").read_bytes() == b"sample"
        elif name == "upload_document":
            assert calls == [
                ("POST", "documents"),
                ("PUT", "storage"),
                ("PATCH", "documents/9"),
            ]
        elif name == "start_timer":
            assert calls == [("POST", "activities"), ("POST", "timer")]
        elif name == "stop_timer":
            assert calls == [("DELETE", "timer")]
        elif name in {"update_task", "complete_task", "update_matter"}:
            assert [method for method, _ in calls] == ["PATCH"]
        else:
            assert [method for method, _ in calls if method != "GET"] == ["POST"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("amount", "display"),
    [(12345.67, "12,345.67"), (1234567.89, "1,234,567.89"), (10, "10.00")],
)
async def test_expense_preview_shows_account_currency_to_the_cent(amount, display):
    args = dict(WRITE_SAMPLES["create_expense_entry"], amount=amount)
    async with Client(server.mcp, cache=None) as session:
        result = await session.call_tool("create_expense_entry", args)
        assert not result.is_error
        preview = json.loads(result.content[0].text)
        assert preview["status"] == "confirmation_required"
        assert f"{display} (account currency)" in preview["effect"]
        assert "$" not in preview["effect"]


@pytest.mark.asyncio
async def test_time_preview_preserves_decimal_hours_and_hourly_rate():
    args = dict(WRITE_SAMPLES["create_time_entry"], hours=1.23456789, rate=12345.67)
    async with Client(server.mcp, cache=None) as session:
        result = await session.call_tool("create_time_entry", args)
        assert not result.is_error
        effect = result.structured_content["effect"]
        assert "1.23456789 billable hours" in effect
        assert "12,345.67" in effect
        assert "$" not in effect


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "args"),
    [
        pytest.param(
            "create_note", {"subject": "Call", "detail": "Review"}, id="no-id"
        ),
        pytest.param(
            "create_note",
            dict(WRITE_SAMPLES["create_note"], contact_id=7),
            id="both-ids",
        ),
    ]
    + [
        pytest.param(
            "create_time_entry",
            dict(WRITE_SAMPLES["create_time_entry"], hours=hours),
            id=f"hours-{hours}",
        )
        for hours in (-1, 0, float("nan"), 1e308)
    ]
    + [
        pytest.param(
            "create_expense_entry",
            dict(WRITE_SAMPLES["create_expense_entry"], amount=amount),
            id=f"amount-{amount}",
        )
        for amount in (-1, 0, float("nan"), float("inf"))
    ],
)
async def test_invalid_writes_fail_before_preview(name, args, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Invalid writes must fail before credential lookup or HTTP")

    monkeypatch.setattr(requests.Session, "request", unexpected)
    monkeypatch.setattr(credentials, "get_token_cache", unexpected)
    async with Client(server.mcp, cache=None) as session:
        for arguments in (args, dict(args, confirm=False)):
            result = await session.call_tool(name, arguments)
            assert result.is_error
            assert result.structured_content["code"] == "VALIDATION_ERROR"
            assert "confirmation_required" not in result.content[0].text


@pytest.mark.asyncio
async def test_bill_creation_is_unavailable_without_credentials(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("The unsupported operation must stay local")

    monkeypatch.setattr(requests.Session, "request", unexpected)
    monkeypatch.setattr(credentials, "get_token_cache", unexpected)
    async with Client(server.mcp, cache=None) as session:
        tools = {t.name: t for t in (await session.list_tools()).tools}
        assert tools["create_bill"].description.startswith("UNAVAILABLE:")
        assert "confirm" not in tools["create_bill"].input_schema["properties"]
        result = await session.call_tool("create_bill", {"matter_id": 42})
        assert result.is_error
        assert result.structured_content["status"] == "not_supported"
        assert result.structured_content["code"] == "UNSUPPORTED"
