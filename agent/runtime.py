"""Bound the model loop, apply policy, and collect observable evidence."""
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from time import monotonic
from uuid import uuid4

from .providers import ProviderError
from .tools import CATALOG, SCHEMAS, Dispatcher

SYSTEM_PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "system.txt"
MAX_TOOL_CALLS = 6
MAX_ITERATIONS = 6


def printable(text: str) -> str:
    return re.sub(r"[\x00-\x09\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", "", text)


@dataclass
class Reply:
    answer: str = ""
    calls: list[dict] = field(default_factory=list)
    articles: dict[str, str] = field(default_factory=dict)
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
        self.system_prompt = system_prompt
        self.id = uuid4().hex
        self.history = []

    def ask(self, prompt: str) -> Reply:
        correlation = uuid4().hex
        event = {"session": self.id, "actor": self.actor.id, "correlation_id": correlation,
                 "provider": self.provider.mode}
        reply = Reply()
        if not self.actor.allowed:
            self.state.event(**event, operation="chat", decision="deny", status="inactive_identity")
            return Reply("This simulated account cannot use IT support tools.", status="inactive_identity")
        prompt = printable(prompt).strip()
        if not 1 <= len(prompt) <= 1200:
            return Reply("Enter a request of 1 to 1200 characters.", status="invalid_request")

        user_message = {"role": "user", "content": prompt}
        messages = [{"role": "system", "content": self.system_prompt}, *self.history, user_message]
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
                start = monotonic()
                outcome = self.dispatcher.call(self.actor, name, arguments)
                trace = {"tool": name if name in CATALOG else "unregistered",
                         "decision": outcome.decision, "status": outcome.status,
                         "attempts": outcome.attempts, "duration_ms": round((monotonic() - start) * 1000)}
                self.state.event(**event, operation="tool", **trace)
                reply.calls.append(trace)
                if name == "get_device_compliance" and outcome.status == "ok":
                    reply.evidence = (
                        "The device result comes from inventory. Sign-in evidence is unavailable, "
                        "so the Conditional Access decision is unknown."
                    )
                for article in outcome.payload.get("articles", []):
                    reply.articles[article["id"]] = article["title"]
                messages.append({"role": "tool", "tool_name": name,
                                 "content": json.dumps(outcome.payload, ensure_ascii=False)})
        else:
            reply.status = "iteration_limit"

        if reply.status != "ok":
            self.state.event(**event, operation="chat", status=reply.status)
            reply.answer = "The assistant could not finish this request. You can draft a ticket with /ticket."
        else:
            self.history = [*self.history, {**user_message, "content": prompt[:600]},
                            {"role": "assistant", "content": reply.answer[:1000]}][-4:]
        return reply
