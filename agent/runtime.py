"""Bound the model loop, apply policy, and collect observable evidence."""
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from time import monotonic
from uuid import uuid4

from .microsoft_learn import AADSTS_CODE, MAX_LOOKUP_LENGTH
from .providers import ProviderError
from .tools import CATALOG, LEARN_TOOL, SCHEMAS, Dispatcher

SYSTEM_PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "system.txt"
ERROR_LOOKUP_PROMPT_PATH = SYSTEM_PROMPT_PATH.with_name("error_lookup.txt")
MAX_TOOL_CALLS = 6
MAX_ITERATIONS = 6
MICROSOFT_365 = re.compile(r"\b(?:Microsoft\s+365|Office\s+365|M365)\b", re.IGNORECASE)
ERROR_REPORT = re.compile(r"\b(?:errors?|ошиб\w*)\b", re.IGNORECASE)
CODE_REQUEST = re.compile(
    r"\b(?:what|which|provide|share|paste|enter|need)\b[^.!?\n]{0,80}\b(?:code|error message)\b", re.IGNORECASE,
)
CODE_PROMPT = (
    "Please enter the exact error code or message from the screen. "
    "The code or error text will be sent to Microsoft Learn for search. "
    "Leave out private details, or type skip for local checks."
)
NO_MATCH_PROMPT = (
    "I couldn't find an exact match in the Microsoft Learn results. "
    "The error code or message may have been entered incorrectly. "
    "Please double-check it on the screen. " + CODE_PROMPT
)


def printable(text: str) -> str:
    return re.sub(r"[\x00-\x09\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", "", text)


@dataclass
class Reply:
    answer: str = ""
    calls: list[dict] = field(default_factory=list)
    articles: dict[str, str] = field(default_factory=dict)
    learn_urls: list[str] = field(default_factory=list)
    metrics: list[dict] = field(default_factory=list)
    evidence: str = ""
    status: str = "ok"


class Session:
    def __init__(self, actor, provider, state, dispatcher=None):
        self.actor = actor
        self.provider = provider
        self.state = state
        self.dispatcher = dispatcher or Dispatcher()
        self.reset()

    def reset(self):
        system_prompt = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").removesuffix("\n")
        if not system_prompt.strip():
            raise ValueError(f"The system prompt file is empty ({SYSTEM_PROMPT_PATH}).")
        if self.dispatcher.learn_lookup is not None:
            self.error_lookup_prompt = ERROR_LOOKUP_PROMPT_PATH.read_text(encoding="utf-8").strip()
            if not self.error_lookup_prompt:
                raise ValueError(f"The error lookup prompt file is empty ({ERROR_LOOKUP_PROMPT_PATH}).")
        self.system_prompt = system_prompt
        self.id = uuid4().hex
        self.history = []
        self.pending_error_report: dict | None = None

    @property
    def awaiting_error_code(self) -> bool:
        return self.pending_error_report is not None

    def _remember_turn(self, user_message: dict, answer: str):
        self.history = [*self.history, {**user_message, "content": user_message["content"][:600]},
                        {"role": "assistant", "content": answer[:1000]}][-4:]

    def _clarify_code(self, event: dict, status: str, answer: str) -> Reply:
        self.state.event(**event, operation="chat", status=status)
        return Reply(answer)

    def _lookup_candidate(self, user_message: dict, event: dict) -> str | None:
        tool = CATALOG[LEARN_TOOL]
        instructions = self.error_lookup_prompt
        if self.awaiting_error_code:
            instructions += (
                "\n\nThe help desk just asked for the error code or displayed message. "
                "Treat the latest reply as their attempt to supply it."
            )
        messages = [{"role": "system", "content": instructions}, user_message]
        start = monotonic()
        try:
            result = self.provider.complete(messages, [])
        except ProviderError:
            self.state.event(**event, operation="error_extraction", status="provider_unavailable",
                             duration_ms=round((monotonic() - start) * 1000))
            return None

        message = result.get("message") if isinstance(result, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        supplied = content.strip() if isinstance(content, str) else ""
        status = "invalid_candidate"
        candidate = None
        if supplied == "NO_CANDIDATE":
            status = "no_candidate"
        elif tool.accepts({"code": supplied}) and re.search(
            rf"(?<!\w){re.escape(supplied)}(?!\w)", user_message["content"],
        ):
            candidate = supplied
            status = "ok"
        self.state.event(**event, operation="error_extraction", status=status,
                         duration_ms=round((monotonic() - start) * 1000))
        return candidate

    def _run_tool(self, name, arguments, event, reply, *, lookup_text=None):
        start = monotonic()
        outcome = self.dispatcher.call(self.actor, name, arguments, lookup_text=lookup_text)
        trace = {"tool": name if name in CATALOG else "unregistered",
                 "decision": outcome.decision, "status": outcome.status,
                 "attempts": outcome.attempts, "duration_ms": round((monotonic() - start) * 1000)}
        if name == LEARN_TOOL:
            trace["source"] = "microsoft_learn_mcp"
        self.state.event(**event, operation="tool", **trace)
        reply.calls.append(trace)
        if name == "get_device_compliance" and outcome.status == "ok":
            reply.evidence = (
                "The device result comes from inventory. Sign-in evidence is unavailable, "
                "so the Conditional Access decision is unknown."
            )
        for article in outcome.payload.get("articles", []):
            reply.articles[article["id"]] = article["title"]
        for document in outcome.payload.get("microsoft_learn", []):
            if document["url"] not in reply.learn_urls:
                reply.learn_urls.append(document["url"])
        return outcome

    def ask(self, prompt: str) -> Reply:
        correlation = uuid4().hex
        event = {"session": self.id, "actor": self.actor.id, "correlation_id": correlation,
                 "provider": self.provider.mode}
        reply = Reply()
        if not self.actor.allowed:
            self.state.event(**event, operation="chat", decision="deny", status="inactive_identity")
            return Reply("This simulated account cannot use IT support tools.", status="inactive_identity")
        prompt = printable(prompt).strip()
        if not 1 <= len(prompt) <= MAX_LOOKUP_LENGTH:
            if self.awaiting_error_code:
                return self._clarify_code(
                    event, "invalid_error_lookup",
                    f"Enter 1 to {MAX_LOOKUP_LENGTH} characters, or type skip for local checks. "
                    "The lookup text is sent to Microsoft Learn.",
                )
            return Reply(f"Enter a request of 1 to {MAX_LOOKUP_LENGTH} characters.", status="invalid_request")

        user_message = {"role": "user", "content": prompt}
        pending_report = self.pending_error_report
        lookup_text = None
        if pending_report is not None:
            if prompt.casefold() == "skip":
                user_message = {"role": "user", "content": "I cannot provide the error code. Continue with local checks."}
            else:
                lookup_text = self._lookup_candidate(user_message, event) or prompt
        elif self.dispatcher.learn_lookup is not None and (
            AADSTS_CODE.search(prompt) or (MICROSOFT_365.search(prompt) and ERROR_REPORT.search(prompt))
        ):
            lookup_text = self._lookup_candidate(user_message, event)
            if lookup_text is None:
                self.pending_error_report = {"role": "user", "content": prompt[:600]}
                return self._clarify_code(event, "awaiting_error_code", CODE_PROMPT)

        messages = [{"role": "system", "content": self.system_prompt}, *self.history]
        if pending_report is not None and pending_report not in self.history:
            messages.append(pending_report)
        messages.append(user_message)
        if lookup_text is not None:
            arguments = {"code": lookup_text}
            outcome = self._run_tool(LEARN_TOOL, arguments, event, reply, lookup_text=lookup_text)
            if outcome.status != "ok":
                self.pending_error_report = pending_report or {"role": "user", "content": prompt[:600]}
                reply.answer = (NO_MATCH_PROMPT if outcome.status == "not_found"
                                else "Microsoft Learn could not verify the error right now. " + CODE_PROMPT)
                return reply
            messages.extend([
                {"role": "assistant", "content": "", "tool_calls": [
                    {"type": "function", "function": {"name": LEARN_TOOL, "arguments": arguments}},
                ]},
                {"role": "tool", "tool_name": LEARN_TOOL, "content": json.dumps(outcome.payload, ensure_ascii=False)},
            ])
        self.pending_error_report = None
        for _ in range(MAX_ITERATIONS):
            start = monotonic()
            try:
                result = self.provider.complete(messages, SCHEMAS)
                message = result.get("message", {})
                content = message.get("content", "")
                calls = message.get("tool_calls", [])
                if not isinstance(content, str) or not isinstance(calls, list):
                    raise ProviderError("Invalid assistant message.")
            except (ProviderError, AttributeError):
                reply.status = "provider_unavailable"
                break
            metrics = {key: result[key] for key in ("prompt_eval_count", "eval_count", "load_duration")
                       if type(result.get(key)) is int}
            metrics["duration_ms"] = round((monotonic() - start) * 1000)
            reply.metrics.append(metrics)
            self.state.event(**event, operation="inference", status="ok", **metrics)

            if not calls:
                reply.answer = printable(content[:3500]).strip()
                if not reply.answer:
                    reply.status = "empty_response"
                break
            if len(reply.calls) + len(calls) > MAX_TOOL_CALLS:
                reply.status = "tool_limit"
                break
            messages.append({"role": "assistant", "content": "", "tool_calls": calls})
            for call in calls:
                function = call.get("function", {}) if isinstance(call, dict) else {}
                name = function.get("name", "") if isinstance(function, dict) else ""
                arguments = function.get("arguments") if isinstance(function, dict) else None
                if not isinstance(name, str) or len(name) > 80:
                    name = ""
                outcome = self._run_tool(name, arguments, event, reply)
                messages.append({"role": "tool", "tool_name": name,
                                 "content": json.dumps(outcome.payload, ensure_ascii=False)})
        else:
            reply.status = "iteration_limit"

        if reply.status != "ok":
            self.state.event(**event, operation="chat", status=reply.status)
            reply.answer = "The assistant could not finish this request. You can draft a ticket with /ticket."
        else:
            if (
                pending_report is None and not reply.calls and self.dispatcher.learn_lookup is not None
                and MICROSOFT_365.search(prompt) and CODE_REQUEST.search(reply.answer)
            ):
                self.pending_error_report = {"role": "user", "content": prompt[:600]}
                self.state.event(**event, operation="chat", status="awaiting_error_code")
                reply.answer = CODE_PROMPT
            self._remember_turn(user_message, reply.answer)
        return reply
