"""An unwritable home must not stop the server, and must never hide a failed save."""

import asyncio
import json
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from clio_mcp import client, credentials, server
from clio_mcp.setup import oauth_flow

SUB = credentials.LOCAL_SUBJECT
needs_enforced_modes = pytest.mark.skipif(
    os.name == "nt" or os.geteuid() == 0,
    reason="directory modes do not restrict this user",
)


@pytest.fixture
def readonly_home(tmp_path, monkeypatch):
    """A 0555 home with no credential folder, which therefore cannot be created."""
    home = tmp_path / "home"
    home.mkdir()
    store = home / ".clio-mcp"
    monkeypatch.setattr(credentials, "CONFIG_DIR", store)
    monkeypatch.setattr(credentials, "ENV_FILE", store / ".env")
    monkeypatch.setattr(credentials, "TOKEN_FILE", store / "tokens.json")
    monkeypatch.setattr(
        credentials, "CREDENTIAL_STATE_FILE", store / "credential_state.json"
    )
    home.chmod(0o555)
    yield home
    home.chmod(0o755)


def run_stdio(home, requests):
    """Start the real server with this home and return its replies in order."""
    env = {
        "HOME": str(home),
        "PATH": os.defpath,
        "CLIO_MCP_USE_KEYRING": "0",
        "PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring",
    }
    process = subprocess.Popen(
        [sys.executable, "-B", "-m", "clio_mcp.server"],
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert process.stdin and process.stdout and process.stderr
    replies = []
    try:
        for number, (method, params) in enumerate(requests, 1):
            message = {"jsonrpc": "2.0", "method": method, "params": params}
            is_request = not method.startswith("notifications/")
            if is_request:
                message["id"] = number
            process.stdin.write(json.dumps(message) + "\n")
            process.stdin.flush()
            if is_request:
                line = process.stdout.readline()
                assert line, process.stderr.read()
                replies.append(json.loads(line)["result"])
        process.stdin.close()
        assert process.wait(timeout=10) == 0
        return replies, process.stderr.read()
    finally:
        process.kill()
        process.wait()


@pytest.mark.parametrize(
    "store",
    [pytest.param("absent", marks=needs_enforced_modes), "unusable"],
)
def test_server_starts_and_answers_without_a_usable_store(tmp_path, store):
    home = tmp_path / "home"
    home.mkdir()
    if store == "unusable":
        (home / ".clio-mcp").write_text("not a folder")
    home.chmod(0o555)
    try:
        (init, tools, unknown, invalid, valid), stderr = run_stdio(
            home,
            [
                (
                    "initialize",
                    {
                        "protocolVersion": "2025-11-25",
                        "capabilities": {},
                        "clientInfo": {"name": "test", "version": "1"},
                    },
                ),
                ("notifications/initialized", {}),
                ("tools/list", {}),
                ("tools/call", {"name": "no_such_tool", "arguments": {}}),
                ("tools/call", {"name": "get_matter", "arguments": {}}),
                ("tools/call", {"name": "get_matter", "arguments": {"matter_id": 1}}),
            ],
        )
        assert [entry.name for entry in home.iterdir()] == (
            [] if store == "absent" else [".clio-mcp"]
        )
    finally:
        home.chmod(0o755)
    assert "Traceback" not in stderr
    assert "unexpected exception" not in stderr
    assert stderr == ""
    assert init["serverInfo"]["name"] == "clio-mcp"
    assert len(tools["tools"]) == 29
    assert unknown["structuredContent"]["code"] == "UNSUPPORTED"
    assert invalid["structuredContent"]["code"] == "VALIDATION_ERROR"
    assert valid["isError"]
    if store == "absent":
        assert valid["structuredContent"]["code"] == "clio_connection_missing"
    else:
        error = valid["structuredContent"]
        assert error["code"] == "clio_credential_store_unavailable"
        assert str(home / ".clio-mcp") in error["error"]
        assert "CLIO_MCP_HOME" in error["error"]


@needs_enforced_modes
def test_reads_find_nothing_but_every_save_fails(readonly_home):
    assert credentials.get_secret("CLIO_CLIENT_ID") == ""
    assert credentials.get_token_cache(SUB) is None
    assert credentials.credential_subjects() == []
    assert not credentials.credential_is_dead(SUB)
    for save in (
        lambda: credentials.set_secret("CLIO_CLIENT_SECRET", "fixture-secret"),
        lambda: credentials.set_token_cache(SUB, "local", {"access_token": "x"}),
        lambda: credentials.commit_authorization_grant(
            SUB, "local", {"access_token": "x"}
        ),
        lambda: credentials.mark_credential_dead(SUB, "fixture"),
    ):
        with pytest.raises(credentials.CredentialStoreConfigError) as caught:
            save()
        assert str(credentials.CONFIG_DIR) in str(caught.value)
        assert "CLIO_MCP_HOME" in str(caught.value)
        assert "fixture-secret" not in str(caught.value)
    assert list(readonly_home.iterdir()) == []
    assert readonly_home.stat().st_mode & 0o777 == 0o555


@needs_enforced_modes
def test_setup_stops_before_asking_for_anything(readonly_home, monkeypatch, capsys):
    def unexpected(*args, **kwargs):
        pytest.fail("Setup continued although it could not save credentials")

    monkeypatch.setattr(sys, "argv", ["clio-mcp-setup"])
    monkeypatch.setattr("builtins.input", unexpected)
    monkeypatch.setattr(oauth_flow.getpass, "getpass", unexpected)
    monkeypatch.setattr(oauth_flow, "authorize", unexpected)
    with pytest.raises(SystemExit) as caught:
        oauth_flow.main()
    assert caught.value.code == 1
    output = capsys.readouterr()
    assert "Setup failed: Cannot use the credential folder" in output.out
    assert "CLIO_MCP_HOME" in output.out and output.err == ""


@needs_enforced_modes
def test_refresh_never_spends_a_grant_it_cannot_save(readonly_home, monkeypatch):
    """Keyring tokens stay readable, but rotation needs the lock in the folder."""
    envelope = {
        "version": 2,
        "users": {
            SUB: {
                "email": "local",
                "generation": 1,
                "tokens": {"access_token": "old", "refresh_token": "old-refresh"},
            }
        },
    }
    monkeypatch.setattr(credentials, "_keyring_enabled", lambda: True)
    monkeypatch.setattr(
        credentials,
        "keyring",
        SimpleNamespace(
            get_password=lambda service, key: (
                json.dumps(envelope) if key == "tokens.json" else "fixture"
            )
        ),
    )
    monkeypatch.setattr(
        client.requests, "post", lambda *a, **k: pytest.fail("Refresh was sent")
    )
    unauthorized = SimpleNamespace(status_code=401, headers={})
    monkeypatch.setattr(
        client.requests.Session, "request", lambda *a, **k: unauthorized
    )
    manager = client.TokenManager(SUB)
    assert manager.access_token == "old"
    with pytest.raises(credentials.CredentialStoreConfigError, match="CLIO_MCP_HOME"):
        manager.refresh()
    result = asyncio.run(server.mcp.call_tool("get_matter", {"matter_id": 1}))
    assert result.structured_content["code"] == "AUTH_FAILED"


def test_tool_call_names_a_folder_that_cannot_be_secured(monkeypatch):
    credentials.CONFIG_DIR.mkdir(mode=0o700)

    def denied(*args):
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(credentials.os, "fchmod", denied)
    result = asyncio.run(server.mcp.call_tool("get_matter", {"matter_id": 1}))
    assert result.is_error
    assert result.structured_content["code"] == "clio_credential_store_unavailable"
    assert str(credentials.CONFIG_DIR) in result.structured_content["error"]
