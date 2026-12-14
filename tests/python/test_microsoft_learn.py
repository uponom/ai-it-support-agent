import json
from types import SimpleNamespace

import pytest

from agent.__main__ import interactive
from agent.microsoft_learn import MAX_LOOKUP_LENGTH, LearnUnavailable, excerpts, lookup_error
from agent.providers import ProviderError
from agent.runtime import Session
from agent.state import State
from agent.support import actors
from agent.tools import LEARN_TOOL, Dispatcher

REFERENCE = {
    "title": "Conditional Access troubleshooting",
    "url": "https://learn.microsoft.com/en-us/entra/identity/conditional-access/troubleshoot-conditional-access",
    "excerpt": "53000 indicates that the device is not compliant.",
}
UNMATCHED_CODE = "AADSTS99999999"
KNOWN_CODE = "AADSTS53000"


def propose_lookup(code):
    return {"message": {"content": code or "NO_CANDIDATE"}}


@pytest.mark.parametrize("submitted", [
    "",
    " " * 4,
    "x" * (MAX_LOOKUP_LENGTH + 1),
])
def test_empty_or_overlong_reply_keeps_the_clarification_open(tmp_path, submitted):
    question = "I cannot log in into Microsoft 365. It shows an error. Could you help me with that?"
    model_inputs = []
    looked_up = []

    def lookup(code):
        looked_up.append(code)
        return [REFERENCE]

    def complete(messages, tools):
        if not tools:
            return propose_lookup(None)
        model_inputs.append(messages[-1])
        assert messages[-1]["role"] == "tool"
        assert {"role": "user", "content": question} in messages
        assert all(tool["function"]["name"] != LEARN_TOOL for tool in tools)
        return {"message": {"content": "The supplied code means DeviceNotCompliant."}}

    def unexpected_device_read(*args, **kwargs):
        pytest.fail("The clarification must not trigger device diagnostics.")

    actor = actors()["ava"]
    state = State(tmp_path / "audit.sqlite")
    provider = SimpleNamespace(mode="ollama", complete=complete)
    session = Session(actor, provider, state, Dispatcher(unexpected_device_read, learn_lookup=lookup))
    assert "exact" in session.ask(question).answer
    retry = session.ask(submitted)
    assert f"1 to {MAX_LOOKUP_LENGTH} characters" in retry.answer and session.awaiting_error_code
    assert not retry.calls and not looked_up and not model_inputs
    event = state.audit(actor)[0]
    assert (event["operation"], event["status"]) == ("chat", "invalid_error_lookup")
    assert "content" not in event and "arguments" not in event
    assert session.ask(KNOWN_CODE).learn_urls == [REFERENCE["url"]]
    assert looked_up == [KNOWN_CODE] and len(model_inputs) == 1 and not session.awaiting_error_code


@pytest.mark.parametrize("submitted", [
    UNMATCHED_CODE,
    "The error code is 8x000438234",
    "`0x80070005`",
    "код ошибки: CAA50021",
    "☃️ @@@ ???",
    "123456",
    "Something unexpected happened",
    "На экране появилась неизвестная ошибка",
    "Please try again.\nWe could not sign you in.",
    "x" * MAX_LOOKUP_LENGTH,
])
def test_error_code_correction_preserves_the_original_issue_and_audits_both_lookups(
    tmp_path, submitted,
):
    seen_codes = []
    model_inputs = []
    issue = "I get an error in Microsoft 365 on my work Mac. What should I do?"

    def lookup(code):
        seen_codes.append(code)
        return [REFERENCE] if code == KNOWN_CODE else []

    def complete(messages, tools):
        if not tools:
            return propose_lookup(None)
        model_inputs.append(messages[-1])
        assert {"role": "user", "content": issue} in messages
        assert messages[-1]["role"] == "tool"
        assert json.loads(messages[-1]["content"]) == {"microsoft_learn": [REFERENCE]}
        return {"message": {"content": "The supplied code means DeviceNotCompliant."}}

    actor = actors()["ava"]
    state = State(tmp_path / "audit.sqlite")
    provider = SimpleNamespace(mode="mock", complete=complete)
    session = Session(actor, provider, state, Dispatcher(learn_lookup=lookup))
    question = session.ask(issue)
    assert "error code" in question.answer and not question.calls
    assert "The code or error text will be sent to Microsoft Learn" in question.answer
    assert not seen_codes and not model_inputs
    retry = session.ask(submitted)
    assert "may have been entered incorrectly" in retry.answer and "double-check" in retry.answer
    assert submitted not in retry.answer
    assert [call["status"] for call in retry.calls] == ["not_found"]
    assert not retry.learn_urls and not model_inputs and session.awaiting_error_code
    answer = session.ask(KNOWN_CODE)
    assert seen_codes == [submitted, KNOWN_CODE] and len(model_inputs) == 1
    assert "DeviceNotCompliant" in answer.answer
    assert answer.learn_urls == [REFERENCE["url"]]
    audit = [event for event in state.audit(actor) if event["operation"] == "tool"]
    assert [(event["tool"], event["source"], event["decision"], event["status"]) for event in audit] == [
        (LEARN_TOOL, "microsoft_learn_mcp", "allow", "ok"),
        (LEARN_TOOL, "microsoft_learn_mcp", "allow", "not_found"),
    ]
    assert audit[0]["session"] == audit[1]["session"]
    assert audit[0]["correlation_id"] != audit[1]["correlation_id"]
    assert all(code not in json.dumps(audit, ensure_ascii=False) for code in seen_codes)
    extraction_ids = {event["correlation_id"] for event in state.audit(actor)
                      if event["operation"] == "error_extraction"}
    assert {event["correlation_id"] for event in audit} <= extraction_ids


def test_lookup_requires_an_enabled_adapter_and_exact_user_provided_text():
    def unavailable(code):
        assert code == "AADSTS53000"
        raise LearnUnavailable

    actor = actors()["ava"]
    enabled = Dispatcher(learn_lookup=unavailable)
    arguments = {"code": "AADSTS53000"}
    assert Dispatcher().call(actor, LEARN_TOOL, arguments).status == "tool_disabled"
    assert enabled.call(actor, LEARN_TOOL, arguments, lookup_text="AADSTS53001").status == "unverified_error_code"
    assert enabled.call(actor, LEARN_TOOL, {"code": "   "}).status == "invalid_arguments"
    assert enabled.call(actor, LEARN_TOOL, {"code": "AADSTS53000 Ava"},
                        lookup_text="AADSTS53000").status == "unverified_error_code"
    outcome = enabled.call(actor, LEARN_TOOL, arguments, lookup_text="AADSTS53000")
    assert (outcome.decision, outcome.status) == ("allow", "service_unavailable")


def test_direct_lookup_outage_keeps_the_issue_for_retry(tmp_path):
    def unavailable(code):
        raise LearnUnavailable

    def complete(messages, tools):
        assert not tools
        return propose_lookup(KNOWN_CODE)

    provider = SimpleNamespace(mode="mock", complete=complete)
    state = State(tmp_path / "audit.sqlite")
    session = Session(actors()["ava"], provider, state, Dispatcher(learn_lookup=unavailable))
    reply = session.ask(KNOWN_CODE)
    assert "could not verify" in reply.answer and session.awaiting_error_code
    assert [call["status"] for call in reply.calls] == ["service_unavailable"]


def test_model_can_find_an_unfamiliar_code_in_the_initial_microsoft_365_report(tmp_path):
    issue = "I get an error in Microsoft 365. The screen says something like 'blue-§-31'."
    searches = []

    def lookup(text):
        searches.append(text)
        return [REFERENCE]

    def complete(messages, tools):
        if not tools:
            assert messages[-1] == {"role": "user", "content": issue}
            return propose_lookup("blue-§-31")
        assert {"role": "user", "content": issue} in messages
        assert messages[-1]["role"] == "tool"
        return {"message": {"content": "I found a matching reference."}}

    state = State(tmp_path / "audit.sqlite")
    session = Session(actors()["ava"], SimpleNamespace(mode="mock", complete=complete), state,
                      Dispatcher(learn_lookup=lookup))
    reply = session.ask(issue)
    assert searches == ["blue-§-31"] and reply.learn_urls == [REFERENCE["url"]]
    assert [call["status"] for call in reply.calls] == ["ok"] and not session.awaiting_error_code


def test_unavailable_lookup_keeps_the_issue_until_user_skips(tmp_path):
    question = "I get an error in Microsoft 365 on my work Mac."
    model_inputs = []
    looked_up = []

    def unavailable(code):
        looked_up.append(code)
        raise LearnUnavailable

    def complete(messages, tools):
        if not tools:
            return propose_lookup(None)
        model_inputs.append(messages)
        return {"message": {"content": "Let's check the device."}}

    provider = SimpleNamespace(mode="mock", complete=complete)
    state = State(tmp_path / "audit.sqlite")
    session = Session(actors()["ava"], provider, state, Dispatcher(learn_lookup=unavailable))
    session.ask(question)
    unavailable_reply = session.ask(KNOWN_CODE)
    assert [call["status"] for call in unavailable_reply.calls] == ["service_unavailable"]
    assert "could not verify" in unavailable_reply.answer and "mistyped" not in unavailable_reply.answer
    assert session.awaiting_error_code and not model_inputs and looked_up == [KNOWN_CODE]
    assert session.ask("skip").answer == "Let's check the device."
    assert {"role": "user", "content": question} in model_inputs[0]
    assert not session.awaiting_error_code and looked_up == [KNOWN_CODE]


def test_cli_keeps_model_requested_code_entry_active_for_blank_and_arbitrary_replies(
    tmp_path, monkeypatch, capsys,
):
    looked_up = []
    model_inputs = []
    question = "I cannot open Microsoft 365 on my Mac."

    def lookup(code):
        looked_up.append(code)
        return [REFERENCE] if code == KNOWN_CODE else []

    def complete(messages, tools):
        if not tools:
            return propose_lookup(None)
        model_inputs.append(messages[-1])
        if messages[-1]["role"] == "tool":
            assert sum(message["content"] == question for message in messages) == 1
            return {"message": {"content": "The code means DeviceNotCompliant."}}
        return {"message": {"content": "Could you provide the exact error message?"}}

    provider = SimpleNamespace(mode="ollama", complete=complete)
    state = State(tmp_path / "audit.sqlite")
    session = Session(actors()["ava"], provider, state, Dispatcher(learn_lookup=lookup))
    inputs = iter([question, "", "/???", "8x000438234", KNOWN_CODE, "/quit"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    assert interactive(session) == 0
    output = capsys.readouterr().out
    assert output.count("double-check") == 2 and "Unknown command" not in output
    assert "Enter 1 to 1200 characters" in output
    assert looked_up == ["/???", "8x000438234", KNOWN_CODE]
    assert len(model_inputs) == 2 and not session.awaiting_error_code


def test_learn_results_require_a_matching_code_and_official_link():
    entries = [
        {"title": "Wrong code", "contentUrl": REFERENCE["url"], "content": "AADSTS53001"},
        {"title": "Other source", "contentUrl": "https://example.com/doc", "content": "AADSTS53000"},
        {"title": REFERENCE["title"], "contentUrl": REFERENCE["url"], "content": REFERENCE["excerpt"]},
    ]
    block = SimpleNamespace(type="text", text=json.dumps({"results": entries}))
    text_result = SimpleNamespace(structuredContent=None, content=[block])
    structured = SimpleNamespace(structuredContent={"results": entries}, content=[])
    assert excerpts("AADSTS53000", text_result) == [REFERENCE]
    assert excerpts("AADSTS53000", structured) == [REFERENCE]
    assert excerpts("The error code is: AADSTS53000", structured) == [REFERENCE]


def test_hexadecimal_lookup_does_not_accept_a_similar_or_shortened_code():
    entry = {
        "title": "Microsoft sign-in",
        "contentUrl": REFERENCE["url"],
        "content": "The troubleshooting documentation mentions 0x000438234.",
    }
    result = SimpleNamespace(structuredContent={"results": [entry]}, content=[])
    assert excerpts("8X000438234", result) == []
    assert excerpts("0X000438234", result)[0]["url"] == REFERENCE["url"]


@pytest.mark.parametrize(("submitted", "documented"), [
    ("☃️ @@@ ???", "Check the message ☃️ @@@ ??? before retrying."),
    ("We could not sign you in.", "The screen says: WE COULD NOT\nsign you in. Try again."),
    ("код ошибки: 8x000438234", "The code 8x000438234 appears when the connection is unavailable."),
    ("error code: unusual text", "The screen displays error code: unusual text."),
])
def test_results_can_match_literal_text_or_symbols(submitted, documented):
    entry = {
        "title": "Microsoft sign-in",
        "contentUrl": REFERENCE["url"],
        "content": documented,
    }
    result = SimpleNamespace(structuredContent={"results": [entry]}, content=[])
    assert excerpts(submitted, result)[0]["excerpt"] == documented
    assert excerpts("Completely unrelated error", result) == []


@pytest.mark.parametrize("submitted", [
    "☃️ @@@ ???", "The screen says: Try again in a little while.",
    "Has AADSTS53001 or AADSTS53000 occurred?",
])
def test_lookup_client_searches_the_text_selected_by_the_runtime(monkeypatch, submitted):
    seen = []

    async def search(code):
        seen.append(code)
        return SimpleNamespace(structuredContent=None, content=[])

    monkeypatch.setattr("agent.microsoft_learn.search", search)
    assert lookup_error(submitted) == []
    assert seen == [submitted]


@pytest.mark.parametrize(("selection", "expected", "status"), [
    ("Glass Orchid/7!", "Glass Orchid/7!", "ok"),
    ("Glass Orchi", None, "invalid_candidate"),
    ("AADSTS53000", None, "invalid_candidate"),
    (None, None, "provider_unavailable"),
])
def test_extraction_can_select_an_unknown_format_but_cannot_invent_text(tmp_path, selection, expected, status):
    issue = "I get an error in Microsoft 365."
    follow_up = "I thought it was Pine-5, but what I actually see is Glass Orchid/7! (third try)."
    seen = []

    def complete(messages, tools):
        assert not tools and len(messages) == 2
        if messages[-1]["content"] == issue:
            return propose_lookup(None)
        assert messages[-1]["content"] == follow_up
        if selection is None:
            raise ProviderError("Test failure.")
        return propose_lookup(selection)

    def lookup(text):
        seen.append(text)
        return []

    actor = actors()["ava"]
    state = State(tmp_path / "audit.sqlite")
    session = Session(actor, SimpleNamespace(mode="mock", complete=complete), state, Dispatcher(learn_lookup=lookup))
    assert not session.ask(issue).calls
    assert [call["status"] for call in session.ask(follow_up).calls] == ["not_found"]
    assert seen == [expected if expected is not None else follow_up]
    assert [event["status"] for event in state.audit(actor) if event["operation"] == "error_extraction"] == [
        status, "no_candidate",
    ]
