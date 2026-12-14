"""Model-facing tool catalog and deterministic dispatch."""
from dataclasses import dataclass
import re

from .endpoint import EndpointError, endpoint_call
from .microsoft_learn import MAX_LOOKUP_LENGTH, LearnUnavailable
from .support import Actor, KnowledgeBase, application_access, device_owners


@dataclass(frozen=True)
class Tool:
    description: str
    arguments: dict

    def schema(self, name: str) -> dict:
        return {"type": "function", "function": {
            "name": name, "description": self.description,
            "parameters": {"type": "object", "properties": self.arguments,
                           "required": list(self.arguments), "additionalProperties": False},
        }}

    def accepts(self, values) -> bool:
        if not isinstance(values, dict) or values.keys() != self.arguments.keys():
            return False
        return all(
            isinstance(value, str) and value.strip()
            and len(value) <= self.arguments[key].get("maxLength", 40)
            and re.fullmatch(self.arguments[key].get("pattern", r"[^\x00-\x1f\x7f]+"), value)
            for key, value in values.items()
        )


DEVICE = {"device_id": {"type": "string", "pattern": "^(mac|win)-[0-9]{4}$"}}
LEARN_TOOL = "lookup_microsoft_error"
CATALOG = {
    "list_my_devices": Tool("List devices assigned to the signed-in employee.", {}),
    "get_device_compliance": Tool(
        "Check compliance and update requirements for a device. Use its ID from the assigned-device list "
        "or the exact ID supplied by the user. May return a policy denial.", DEVICE),
    "get_encryption_status": Tool("Check FileVault or BitLocker status when the question concerns encryption.", DEVICE),
    "search_knowledge_base": Tool(
        "Search company procedures for password reset, device remediation or IT escalation. "
        "For remediation, include the specific defect reported in the diagnostic result.",
        {"query": {"type": "string", "maxLength": 120}}),
    "get_knowledge_base_article": Tool(
        "Retrieve a known internal article by ID.",
        {"article_id": {"type": "string", "pattern": "^KB-[0-9]{3}$"}}),
    "get_application_access": Tool(
        "Check assignment, eligibility and approvals when the user asks for application access. "
        "Use app_id finance-reporting for Finance Reporting Portal or microsoft-365 for Microsoft 365.",
        {"app_id": {"type": "string", "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$", "maxLength": 40}}),
    LEARN_TOOL: Tool(
        "Look up the error code or displayed message on Microsoft Learn. "
        "Copy just the exact code or message from the user's latest reply.",
        {"code": {"type": "string", "maxLength": MAX_LOOKUP_LENGTH, "pattern": r"[\s\S]+"}}),
}
SCHEMAS = [tool.schema(name) for name, tool in CATALOG.items() if name != LEARN_TOOL]


@dataclass(frozen=True)
class Outcome:
    decision: str
    status: str
    payload: dict
    attempts: int = 0


def failure(decision: str, code: str, attempts: int = 0) -> Outcome:
    return Outcome(decision, code, {"error": code}, attempts)


class Dispatcher:
    def __init__(self, connector=endpoint_call, *, learn_lookup=None):
        self.connector = connector
        self.kb = KnowledgeBase()
        self.learn_lookup = learn_lookup

    def call(self, actor: Actor, name: str, arguments, *, lookup_text=None) -> Outcome:
        if not actor.allowed:
            return failure("deny", "inactive_identity")
        tool = CATALOG.get(name)
        if tool is None:
            return failure("deny", "unknown_tool")
        if not tool.accepts(arguments):
            return failure("deny", "invalid_arguments")

        if name == LEARN_TOOL:
            if self.learn_lookup is None:
                return failure("deny", "tool_disabled")
            code = arguments["code"]
            if code != lookup_text:
                return failure("deny", "unverified_error_code")
            try:
                documents = self.learn_lookup(code)
            except LearnUnavailable:
                return failure("allow", "service_unavailable", 1)
            if not documents:
                return failure("allow", "not_found", 1)
            return Outcome("allow", "ok", {"microsoft_learn": documents}, 1)

        device_id = arguments.get("device_id")
        if device_id and not actor.is_it and device_owners().get(device_id) != actor.id:
            return failure("deny", "access_denied")
        if name == "search_knowledge_base":
            return Outcome("allow", "ok", {"articles": self.kb.search(actor, arguments["query"])})
        if name == "get_knowledge_base_article":
            article = self.kb.get(actor, arguments["article_id"])
            return (Outcome("allow", "ok", {"articles": [article]}) if article
                    else failure("deny", "article_unavailable"))
        if name == "get_application_access":
            access = application_access(actor, arguments["app_id"])
            return Outcome("allow", "ok", {"application": access}) if access else failure("allow", "not_found")

        trusted_arguments = {"owner_id": actor.id} if name == "list_my_devices" else arguments
        for attempts in (1, 2):
            try:
                data = self.connector(name, **trusted_arguments)
                break
            except EndpointError as error:
                if attempts == 2 or str(error) not in {"service_timeout", "service_unavailable"}:
                    return failure("allow", str(error), attempts)
        if device_id:
            if data is None:
                return failure("allow", "not_found", attempts)
            if not isinstance(data, dict) or data.get("device_id") != device_id:
                return failure("allow", "service_unavailable", attempts)
            if not actor.is_it and data.get("owner_id") != actor.id:
                return failure("deny", "access_denied", attempts)
            data = {key: value for key, value in data.items() if key != "owner_id"}
        return Outcome("allow", "ok", {"data": data}, attempts)
