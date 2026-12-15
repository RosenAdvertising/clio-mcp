"""Check public capability claims against the offline registry and client budgets."""

import re
import unittest
from pathlib import Path

from mcp import Client
from gold_adapter import PROMPT_SAMPLES
from test_gold_standard_contract import citations

from clio_mcp import client, server, transfers

README = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")


def _section(title):
    body = README.split(f"\n## {title}\n", 1)[1].split("\n## ", 1)[0]
    return " ".join(body.split())


class TestReadme(unittest.IsolatedAsyncioTestCase):
    async def test_server_instructions_and_registered_tools_match_access_scope(self):
        self.assertIn(
            "Read, create, and update access to Clio Manage", server.mcp.instructions
        )
        scope = server.mcp.instructions.lower()
        self.assertIn("0 deletes", scope)
        self.assertIn("no delete tools", scope)
        self.assertNotRegex(
            scope.replace("0 deletes", "").replace("no delete tools", ""),
            r"\bdelet\w*|\bcrud\b",
        )
        overwrites = {"update_matter", "update_task", "complete_task", "stop_timer"}
        for tool in await server.mcp.list_tools():
            with self.subTest(tool=tool.name):
                self.assertNotRegex(tool.name.lower(), r"delete|remove|destroy")
                hints = tool.annotations.model_dump(by_alias=True)
                self.assertIs(hints["destructiveHint"], tool.name in overwrites)
                if tool.name in overwrites:
                    self.assertFalse(hints["readOnlyHint"])
                    self.assertIn("confirm", tool.input_schema["properties"])

    async def test_http_warning_only_advertises_registered_writes(self):
        tools = {t.name: t for t in await server.mcp.list_tools()}
        self.assertEqual(len(tools), 30)
        inventory = _section("Tools").split("### Prompts and resources")[0]
        self.assertCountEqual(re.findall(r"\| `(\w+)` \|", inventory), tools)
        reads, remainder = inventory.split("### Live writes")
        writes, unavailable = remainder.split("### Unavailable")
        self.assertCountEqual(
            re.findall(r"\| `(\w+)` \|", reads),
            [
                name
                for name, tool in tools.items()
                if tool.annotations.read_only_hint and name != "create_bill"
            ],
        )
        self.assertCountEqual(
            re.findall(r"\| `(\w+)` \|", writes),
            [
                name
                for name, tool in tools.items()
                if not tool.annotations.read_only_hint
            ],
        )
        self.assertEqual(re.findall(r"\| `(\w+)` \|", unavailable), ["create_bill"])

        http = _section("HTTP mode")
        self.assertNotRegex(http.lower(), r"\bdelet\w*|\bcrud\b")
        warning = http.split("> **Security", 1)[1].split("Keep the default", 1)[0]
        self.assertIn("no authentication and no TLS", warning)
        self.assertIn("including write tools such as", warning)
        examples = re.findall(r"`(\w+)`", warning)
        self.assertCountEqual(examples, ["create_matter", "update_matter"])
        for name in examples:
            hints = tools[name].annotations.model_dump(by_alias=True)
            self.assertFalse(hints["readOnlyHint"])

        result = object.__new__(client.ClioClient).create_bill(matter_id=42)
        self.assertEqual(result["status"], "not_supported")
        self.assertIn(
            "`create_bill` | Returns a `not_supported` status", _section("Tools")
        )

    async def test_prompts_and_resource_match_the_guide_and_tool_schemas(self):
        guide = _section("Tools").split("### Prompts and resources")[1]
        async with Client(server.mcp, cache=None) as session:
            tools = {t.name: t.input_schema for t in (await session.list_tools()).tools}
            prompts = (await session.list_prompts()).prompts
            resources = (await session.list_resources()).resources
            self.assertEqual(len(prompts), 5)
            self.assertEqual(len(resources), 4)
            self.assertIn("`clio://practice_areas`", guide)
            self.assertCountEqual(
                re.findall(r"\| `(clio://[^`]+)` \|", guide),
                [str(r.uri) for r in resources],
            )
            self.assertCountEqual(
                re.findall(r"\| `(\w+)` \|", guide), [p.name for p in prompts]
            )
            for prompt in prompts:
                self.assertIn(f"`{prompt.name}`", guide)
                args = PROMPT_SAMPLES[prompt.name]
                result = await session.get_prompt(prompt.name, arguments=args)
                body = "\n".join(m.content.text for m in result.messages)
                text = (prompt.description or "") + "\n" + body
                # Validate named calls against the discovered parameters and required inputs.
                cited = citations(text, tools, args, prompt.name)
                self.assertGreaterEqual(len(cited), 2)
                for name in cited:
                    if name != "create_bill":
                        self.assertIn(f"`{name}(", body)

    def test_ordinary_requests_and_document_deadlines_stay_distinct(self):
        ordinary = _section("Error handling")
        budget = client.API_REQUEST_DEADLINE_SECONDS
        self.assertIn(f"nominal {budget}-second budget", ordinary)
        self.assertIn("earlier deadline for the whole call", ordinary)
        connect = client.HTTP_CONNECT_TIMEOUT_SECONDS
        read = client.HTTP_READ_TIMEOUT_SECONDS
        self.assertIn(f"connect timeout at {connect} seconds", ordinary)
        self.assertIn(f"read inactivity timeout at {read} seconds", ordinary)
        self.assertIn(f"can exceed {budget} seconds", ordinary)
        self.assertNotRegex(
            ordinary.lower(),
            rf"transfer_deadline|{transfers.TRANSFER_DEADLINE_SECONDS}[- ]second|"
            rf"(?:total|hard|transfer|{budget}-second) (?:caller )?deadline",
        )
        documents = _section("Document files and transfers")
        self.assertIn("separate total caller deadline", documents)
        self.assertIn(
            f"{transfers.TRANSFER_DEADLINE_SECONDS} seconds + bytes / "
            f"({transfers.MIN_BYTES_PER_SECOND // 1024} KiB/second)",
            documents,
        )
        self.assertIn("CLIO_MCP_TRANSFER_DEADLINE_SECONDS", documents)
        security = _section("Security model")
        self.assertIn("Only [document transfers]", security)
        self.assertNotIn("CLIO_MCP_TRANSFER_DEADLINE_SECONDS", security)
