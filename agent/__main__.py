"""Interactive CLI for the AI IT Support Agent."""
import argparse
from importlib.util import find_spec
import json
from pathlib import Path
import sqlite3

from .local_ollama import run_isolated
from .microsoft_learn import lookup_error
from .mock import Mock, SCENARIOS
from .providers import Ollama, ProviderError
from .runtime import Session, printable
from .state import State, WorkflowError
from .support import actors, application_access
from .tools import Dispatcher

HELP = """Commands
  /ticket TITLE      Draft a support ticket using a fictional title
  /access APP_ID    Draft an application access request
  /confirm TOKEN    Save the displayed draft
  /status ID        Look up one of your saved requests
  /audit            Display your recent audit events
  /cancel           Discard the pending draft
  /reset            Reset chat, discard the draft, and reload the system prompt
  /quit             Exit the session"""


def show_reply(reply) -> None:
    for call in reply.calls:
        print(f"  {call['tool']} | {call['decision']} | {call['status']} ({call['duration_ms']} ms)")
    print(printable(reply.answer))
    if reply.evidence:
        print(f"  Evidence | {reply.evidence}")
    if reply.articles:
        sources = ", ".join(f"{key} {title}" for key, title in reply.articles.items())
        print(f"  Sources | {sources}")
    for url in reply.learn_urls:
        print(f"  Microsoft Learn | {url}")


def interactive(session: Session) -> int:
    draft = None
    print(HELP)
    while True:
        try:
            line = input("IT support> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line and not session.awaiting_error_code:
            continue
        command, _, argument = line.partition(" ")
        argument = argument.strip()
        try:
            if command == "/quit":
                return 0
            if command == "/help":
                print(HELP)
            elif command == "/reset":
                try:
                    session.reset()
                except (OSError, ValueError) as error:
                    print(f"Session reset failed | {error}")
                    continue
                draft = None
                print("Session reset. System prompt reloaded.")
            elif command == "/cancel":
                draft = None
                print("Draft cleared.")
            elif command in {"/ticket", "/access"}:
                if not argument:
                    label = "Fictional ticket title" if command == "/ticket" else "Application ID"
                    try:
                        argument = input(f"{label}> ").strip()
                    except (EOFError, KeyboardInterrupt):
                        print("\nDraft entry cancelled.")
                        continue
                draft = session.state.draft(session.actor, session.id, command[1:], argument)
                print(f"Draft {draft.kind} | {printable(draft.detail)}")
                if draft.kind == "access":
                    access = application_access(session.actor, draft.detail)
                    route = ", ".join(access["approval_roles"]) or "fulfillment queue"
                    print(f"Approval route | {route}")
                print(f"Type /confirm {draft.operation_id} to save, or /cancel to discard.")
            elif command == "/confirm":
                if draft is None:
                    print("There is no draft to confirm.")
                else:
                    print(json.dumps(session.state.confirm(session.actor, session.id, draft, argument)))
            elif command == "/status":
                result = session.state.get(session.actor, session.id, argument)
                print(json.dumps(result) if result else "Request unavailable.")
            elif command == "/audit":
                for event in session.state.audit(session.actor):
                    print(json.dumps(event))
            elif command.startswith("/") and not session.awaiting_error_code:
                print("Unknown command. Type /help for commands.")
            else:
                show_reply(session.ask(line))
        except WorkflowError as error:
            print(f"Request not saved | {error}")


def main(argv=None) -> int:
    identities = actors()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--actor", choices=identities)
    parser.add_argument("--mode", choices=["ollama", "mock"], default="ollama")
    parser.add_argument("--existing-server", action="store_true", help="Use a configured local Ollama server.")
    parser.add_argument("--microsoft-learn", action=argparse.BooleanOptionalAction,
                        help="Enable Microsoft Learn MCP lookups (default in Ollama mode).")
    parser.add_argument("--scenario", choices=SCENARIOS, default="mac", help="Select the mock conversation script.")
    parser.add_argument("--ask", help="Run one request and exit.")
    parser.add_argument("--db", type=Path, default=Path(".runtime/support.sqlite"))
    args = parser.parse_args(argv)
    if args.microsoft_learn and args.mode == "mock":
        parser.error("--microsoft-learn requires Ollama mode.")
    learn_enabled = args.mode == "ollama" and args.microsoft_learn is not False
    if learn_enabled and find_spec("mcp") is None:
        parser.error("Install the microsoft-learn dependency group, or use --no-microsoft-learn for local tools only.")
    actor_id = args.actor
    if actor_id is None:
        print("Select a fictional identity for development use.")
        for item in identities.values():
            print(f"  {item.id} | {item.name} | {item.role}" + ("" if item.enabled else " | disabled"))
        try:
            actor_id = input("Identity> ").strip()
        except (EOFError, KeyboardInterrupt):
            return 2
        if actor_id not in identities:
            print("Unknown fictional identity.")
            return 2

    def execute():
        actor = identities[actor_id]
        provider = Mock(args.scenario) if args.mode == "mock" else Ollama()
        print(f"AI IT Support Agent | Fictional identity simulation | {actor.name} ({actor.role})")
        if args.mode == "mock":
            print(f"MOCK mode | Deterministic conversation script ({args.scenario})")
        else:
            print(f"LOCAL OLLAMA mode | {provider.model}")
            if actor.allowed:
                provider.verify_model()
        dispatcher = Dispatcher(learn_lookup=lookup_error if learn_enabled else None)
        if learn_enabled:
            print("MICROSOFT LEARN MCP | Sign-in error lookups send search text to Microsoft Learn.")
        session = Session(actor, provider, State(args.db), dispatcher)
        if args.ask is None:
            return interactive(session)
        reply = session.ask(args.ask)
        show_reply(reply)
        return 0 if reply.status in {"ok", "inactive_identity"} else 1

    try:
        if args.mode == "ollama" and not args.existing_server and identities[actor_id].allowed:
            return run_isolated(execute)
        return execute()
    except (OSError, ProviderError, RuntimeError, ValueError, sqlite3.Error) as error:
        print(f"Local app error | {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
