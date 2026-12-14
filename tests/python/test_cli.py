import json
import re
import sqlite3
from types import SimpleNamespace

import httpx
import pytest

from agent.__main__ import main
from agent.microsoft_learn import ENDPOINT, SEARCH_TOOL


def test_cli_confirms_and_replays_same_ticket(monkeypatch, capsys, tmp_path):
    captured = []
    confirmation = ""

    def enter_commands():
        yield "/ticket"
        yield "Microsoft 365 access still fails"
        yield "/confirm yes"
        yield "Yes, I confirm"
        yield confirmation
        yield confirmation
        yield "/audit"
        yield "/quit"

    commands = enter_commands()

    def input_from_script(_):
        nonlocal confirmation
        output = capsys.readouterr().out
        captured.append(output)
        if match := re.search(r"Type (/confirm [0-9a-f]{32})", output):
            confirmation = match[1]
        return next(commands)

    monkeypatch.setattr("builtins.input", input_from_script)
    monkeypatch.setattr("agent.__main__.find_spec", lambda _: pytest.fail("Mock mode does not need the MCP SDK."))
    db = tmp_path / "workflow.sqlite"
    assert main(["--mode", "mock", "--actor", "ava", "--db", str(db)]) == 0
    output = "".join(captured) + capsys.readouterr().out
    assert "confirmation_denied" in output
    assert '"status": "created"' in output and '"status": "replayed"' in output
    with sqlite3.connect(db) as connection:
        assert connection.execute("SELECT COUNT(*) FROM requests").fetchone()[0] == 1


def test_default_ollama_cli_looks_up_error_text_on_demand(monkeypatch, capsys, tmp_path):
    issue = "Hi, I can't log in into Microsoft 365. It drops an error. Could you help me with that?"
    submitted = [
        "88954jsg",
        "À, ok. There are a few numbers. Maybe this one is correct: 8x0002342311",
        "Okay. What about this one? AADSTS99999999",
        "Okay, I found yet another one: AADSTS53000",
    ]
    source = "https://learn.microsoft.com/en-us/entra/identity/conditional-access/troubleshoot-conditional-access"
    requests = []
    queries = []

    def handle_mcp(request):
        assert str(request.url) == ENDPOINT and request.method == "POST"
        rpc = json.loads(request.content)
        requests.append(rpc["method"])
        match rpc["method"]:
            case "initialize":
                result = {
                    "protocolVersion": rpc["params"]["protocolVersion"],
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "test", "version": "1"},
                }
            case "notifications/initialized":
                return httpx.Response(202)
            case "tools/list":
                result = {"tools": [{"name": SEARCH_TOOL, "inputSchema": {"type": "object"}}]}
            case "tools/call":
                assert rpc["params"]["name"] == SEARCH_TOOL
                queries.append(rpc["params"]["arguments"]["query"])
                result = {"content": [], "structuredContent": {"results": [
                    {"title": "Conditional Access", "contentUrl": source, "content": "53000 means DeviceNotCompliant."},
                ]}}
            case _:
                pytest.fail(f"Unexpected MCP method: {rpc['method']}")
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": rpc["id"], "result": result})

    async_client = httpx.AsyncClient
    expected_codes = ["88954jsg", "8x0002342311", "AADSTS99999999", "AADSTS53000"]
    selections = dict(zip(submitted, expected_codes))

    def complete(messages, tools):
        if not tools:
            assert len(messages) == 2 and messages[-1]["role"] == "user"
            supplied = selections.get(messages[-1]["content"])
            return {"message": {"content": supplied or "NO_CANDIDATE"}}
        assert {"role": "user", "content": issue} in messages
        assert {"role": "user", "content": submitted[-1]} in messages
        assert messages[-1]["role"] == "tool" and "DeviceNotCompliant" in messages[-1]["content"]
        return {"message": {"content": "The documented error is DeviceNotCompliant."}}

    def enter_commands():
        assert not requests
        yield issue
        assert not requests
        yield from submitted
        yield "/quit"

    commands = enter_commands()
    provider = SimpleNamespace(mode="ollama", model="test", verify_model=lambda: None, complete=complete)
    monkeypatch.setattr("agent.__main__.Ollama", lambda: provider)
    monkeypatch.setattr("agent.__main__.run_isolated", lambda run: run())
    monkeypatch.setattr("builtins.input", lambda _: next(commands))
    monkeypatch.setattr("httpx.AsyncClient",
                        lambda **options: async_client(transport=httpx.MockTransport(handle_mcp), **options))
    assert main(["--actor", "ava", "--db", str(tmp_path / "mcp.sqlite")]) == 0
    output = capsys.readouterr().out
    assert output.count("lookup_microsoft_error | allow | not_found") == 3
    assert output.count("double-check") == 3
    assert "lookup_microsoft_error | allow | ok" in output and source in output
    assert queries == [
        f"Microsoft Entra sign-in error {text} Conditional Access"
        for text in expected_codes
    ]
    assert "MICROSOFT LEARN MCP" in output


def test_ollama_cli_can_run_without_mcp(monkeypatch, capsys, tmp_path):
    def complete(messages, tools):
        assert all(tool["function"]["name"] != "lookup_microsoft_error" for tool in tools)
        return {"message": {"content": "Local answer."}}

    provider = SimpleNamespace(mode="ollama", model="test", verify_model=lambda: None, complete=complete)
    monkeypatch.setattr("agent.__main__.Ollama", lambda: provider)
    monkeypatch.setattr("agent.__main__.find_spec", lambda _: pytest.fail("MCP is disabled."))
    assert main(["--actor", "ava", "--existing-server", "--no-microsoft-learn",
                 "--db", str(tmp_path / "offline.sqlite"), "--ask", "What does AADSTS53000 mean?"]) == 0
    output = capsys.readouterr().out
    assert "Local answer." in output and "MICROSOFT LEARN MCP" not in output


def test_default_ollama_cli_explains_how_to_install_missing_sdk(monkeypatch, capsys):
    monkeypatch.setattr("agent.__main__.find_spec", lambda _: None)
    with pytest.raises(SystemExit) as error:
        main(["--actor", "ava"])
    assert error.value.code == 2
    stderr = capsys.readouterr().err
    assert "Install the microsoft-learn dependency group" in stderr
    assert "--no-microsoft-learn" in stderr
