"""Synthetic inputs and a recording HTTP boundary for the real Clio MCP server."""

from contextlib import asynccontextmanager
import json
from types import SimpleNamespace
from unittest.mock import patch

from mcp import Client
from mcp.types import TextContent
import pytest
import requests

from clio_mcp import client, credentials, server

PROMPT_SAMPLES = {
    "daily_briefing": {},
    "prioritize": {},
    "task_report": {},
    "strategize": {"matter_id": "42"},
    "billing_and_ar_review": {"start_date": "2026-11-01", "end_date": "2026-11-30"},
}

READ_SAMPLES = {
    "who_am_i": {},
    "list_matters": {"status": "open", "limit": 5},
    "get_matter": {"matter_id": 42},
    "list_tasks": {"status": "pending", "matter_id": 42, "limit": 5},
    "list_timers": {},
}

WRITE_SAMPLES = {
    "create_matter": {
        "description": "Sample file",
        "client_id": 7,
        "practice_area": "Family",
    },
    "update_matter": {"matter_id": 42, "status": "pending"},
    "create_contact": {"contact_type": "Company", "name": "Sample company"},
    "create_task": {"name": "Review draft", "matter_id": 42},
    "update_task": {"task_id": 8, "priority": "High"},
    "complete_task": {"task_id": 8},
    "create_calendar_entry": {
        "summary": "File review",
        "start_at": "2026-11-05T09:00:00Z",
        "end_at": "2026-11-05T10:00:00Z",
    },
    "create_time_entry": {
        "matter_id": 42,
        "date": "2026-11-05",
        "hours": 1.5,
        "rate": 200.0,
    },
    "create_expense_entry": {"matter_id": 42, "amount": 10.0, "description": "Copies"},
    "upload_document": {"file_path": "draft.txt", "matter_id": 42},
    "download_document": {"document_id": 9, "output_path": "copy.txt"},
    "create_note": {"subject": "Sample", "detail": "Review", "matter_id": 42},
    "start_timer": {"matter_id": 42},
    "stop_timer": {},
}


@pytest.fixture
def gold_adapter(tmp_path):
    @asynccontextmanager
    async def factory(config):
        credentials.set_token_cache(
            credentials.LOCAL_SUBJECT, "user@example.test", {"access_token": "sample"}
        )
        calls, mutations = [], []
        statuses = {
            "AUTH_FAILED": 401,
            "PERMISSION_DENIED": 403,
            "NOT_FOUND": 404,
            "VALIDATION_ERROR": 422,
            "RATE_LIMITED": 429,
            "UPSTREAM_ERROR": 503,
        }
        failure = None
        marker = ""

        def request(session, method, url, **kwargs):
            calls.append((method, url))
            if method != "GET":
                mutations.append((method, url))
            if failure == "TIMEOUT":
                raise requests.Timeout(marker)
            response = requests.Response()
            if failure is None:
                response.status_code = 200
                body = {"data": [], "meta": {"paging": {"next": None}}}
            else:
                response.status_code = statuses[failure]
                response.headers["Retry-After"] = "0"
                body = {"error": marker}
            response._content = json.dumps(body).encode()
            return response

        async def error_probe(code, value):
            nonlocal failure, marker
            assert not mutations, "Discovery or a sampled read wrote to Clio"
            failure, marker = code, value
            if code == "UNSUPPORTED":
                # The retired name is absent from discovery. A stale client call
                # must fail explicitly and never reach Clio.
                before = len(calls)
                result = await session.call_tool(
                    "create_bill", {"matter_id": 42, "subject": marker}
                )
                assert len(calls) == before, "A retired operation contacted Clio"
            else:
                result = await session.call_tool("get_matter", {"matter_id": 42})
            assert result.is_error
            assert result.structured_content["code"] == code
            assert marker not in result.model_dump_json()
            block = result.content[0]
            assert isinstance(block, TextContent)
            return block.text

        with (
            patch.object(requests.Session, "request", request),
            patch.object(client.TokenManager, "refresh", return_value={}),
        ):
            async with Client(server.mcp, cache=None) as session:
                yield SimpleNamespace(
                    server=server.mcp,
                    client=session,
                    prompt_samples=PROMPT_SAMPLES,
                    tool_samples=READ_SAMPLES,
                    mutations=mutations,
                    error_probe=error_probe,
                    metadata={
                        name: {
                            "group": server.TOOL_GROUPS.get(
                                name, name.partition("_")[2]
                            ),
                            "pagination": server.PAGINATION.get(name),
                        }
                        for name in server.TOOL_GROUPS.keys() | server.PAGINATION.keys()
                    },
                    stdio="clio_mcp.server:main",
                    stdio_env={
                        "HOME": str(tmp_path),
                        "CLIO_MCP_HOME": str(tmp_path / "stdio"),
                        "CLIO_MCP_USE_KEYRING": "0",
                    },
                )
            assert not mutations

    return factory
