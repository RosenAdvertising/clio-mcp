"""Writes run when called and the retired billing operation stays out of discovery."""

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from gold_adapter import WRITE_SAMPLES
from mcp import Client
from mcp.types import TextContent, TextResourceContents
import pytest
import requests

from clio_mcp import client, credentials, files, server

HINTS = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")


def _vendor(monkeypatch):
    """Record each Clio request and storage transfer made through the server."""
    calls, bodies = [], []

    def request(session, method, url, **kwargs):
        path = urlsplit(url).path.removeprefix("/api/v4/")
        calls.append((method, path))
        bodies.append(kwargs.get("json"))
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
    credentials.set_token_cache(
        credentials.LOCAL_SUBJECT, "user@example.test", {"access_token": "sample"}
    )
    return calls, bodies


@pytest.mark.asyncio
async def test_every_live_tool_uses_standard_hints_and_no_custom_parameter():
    async with Client(server.mcp, cache=None) as session:
        tools = (await session.list_tools()).tools
    assert len(tools) == 29
    assert "create_bill" not in {t.name for t in tools}
    writes = set()
    for tool in tools:
        assert tool.annotations is not None, tool.name
        if not tool.annotations.read_only_hint:
            writes.add(tool.name)
        values = tool.annotations.model_dump(by_alias=True)
        assert all(type(values[hint]) is bool for hint in HINTS), tool.name
        assert "confirm" not in tool.input_schema["properties"], tool.name
    assert writes == WRITE_SAMPLES.keys()
    assert len(tools) - len(writes) == 15 and len(writes) == 14


@pytest.mark.asyncio
@pytest.mark.parametrize("name", WRITE_SAMPLES)
async def test_write_tool_runs_on_the_first_call(name, monkeypatch):
    calls, _ = _vendor(monkeypatch)
    directory = Path(os.environ["CLIO_MCP_FILES_DIR"])
    if name == "upload_document":
        (files.files_directory() / "draft.txt").write_bytes(b"sample")
    async with Client(server.mcp, cache=None) as session:
        result = await session.call_tool(name, WRITE_SAMPLES[name])
    assert not result.is_error
    block = result.content[0]
    assert isinstance(block, TextContent)
    assert "confirmation_required" not in block.text
    assert "error" not in block.text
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
@pytest.mark.parametrize("amount", [12345.67, 1234567.89, 10])
async def test_expense_amount_reaches_clio_unrounded(amount, monkeypatch):
    _, bodies = _vendor(monkeypatch)
    args = dict(WRITE_SAMPLES["create_expense_entry"], amount=amount)
    async with Client(server.mcp, cache=None) as session:
        result = await session.call_tool("create_expense_entry", args)
    assert not result.is_error
    assert bodies[-1]["data"]["price"] == float(amount)


@pytest.mark.asyncio
async def test_time_entry_keeps_decimal_hours_and_hourly_rate(monkeypatch):
    _, bodies = _vendor(monkeypatch)
    args = dict(WRITE_SAMPLES["create_time_entry"], hours=1.23456789, rate=12345.67)
    async with Client(server.mcp, cache=None) as session:
        result = await session.call_tool("create_time_entry", args)
    assert not result.is_error
    data = bodies[-1]["data"]
    assert data["quantity"] == round(1.23456789 * 3600)
    assert data["price"] == 12345.67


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
async def test_invalid_writes_fail_before_any_clio_request(name, args, monkeypatch):
    calls, _ = _vendor(monkeypatch)
    async with Client(server.mcp, cache=None) as session:
        result = await session.call_tool(name, args)
    assert result.is_error
    assert result.structured_content["code"] == "VALIDATION_ERROR"
    assert calls == []


@pytest.mark.asyncio
async def test_retired_bill_creation_is_absent_and_fails_locally(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("The retired operation must stay local")

    monkeypatch.setattr(requests.Session, "request", unexpected)
    monkeypatch.setattr(credentials, "get_token_cache", unexpected)
    async with Client(server.mcp, cache=None) as session:
        names = {t.name for t in (await session.list_tools()).tools}
        assert "create_bill" not in names
        assert "create_bill" in server.UNAVAILABLE
        result = await session.call_tool("create_bill", {"matter_id": 42})
    assert result.is_error
    assert result.structured_content["code"] == "UNSUPPORTED"
    block = result.content[0]
    assert isinstance(block, TextContent)
    assert "web interface" in block.text


@pytest.mark.asyncio
async def test_capabilities_report_live_and_unavailable_counts_apart():
    async with Client(server.mcp, cache=None) as session:
        body = await session.read_resource("clio://capabilities")
    resource = body.contents[0]
    assert isinstance(resource, TextResourceContents)
    capabilities = json.loads(resource.text)
    assert capabilities["counts"]["R"] == 15
    assert capabilities["counts"]["W"] == 14
    assert capabilities["counts"]["D"] == 0
    assert capabilities["counts"]["U"] == 1
    assert capabilities["unavailable"] == ["create_bill"]
    assert len(capabilities["tools"]) == 29
    assert "create_bill" not in capabilities["tools"]
    assert all("confirm" not in entry for entry in capabilities["tools"].values())
    async with Client(server.mcp, cache=None) as session:
        safety = await session.read_resource("clio://reference/safety")
    resource = safety.contents[0]
    assert isinstance(resource, TextResourceContents)
    text = resource.text
    assert "create_bill" in text and "web interface" in text
