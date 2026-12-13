import re
import sqlite3

from agent.__main__ import main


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
    db = tmp_path / "workflow.sqlite"
    assert main(["--mode", "mock", "--actor", "ava", "--db", str(db)]) == 0
    output = "".join(captured) + capsys.readouterr().out
    assert "confirmation_denied" in output
    assert '"status": "created"' in output and '"status": "replayed"' in output
    with sqlite3.connect(db) as connection:
        assert connection.execute("SELECT COUNT(*) FROM requests").fetchone()[0] == 1
