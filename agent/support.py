"""Fictional identity, employee knowledge, and application policy data."""
from dataclasses import dataclass
import json
import re

from .endpoint import ROOT


def fixture(path: str):
    return json.loads((ROOT / "mock-data" / path).read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Actor:
    id: str
    name: str
    role: str
    enabled: bool
    department: str
    manager: str | None

    @property
    def allowed(self) -> bool:
        return self.enabled and self.role in {"employee", "manager", "support", "security"}

    @property
    def is_it(self) -> bool:
        return self.allowed and self.role in {"support", "security"}


def actors() -> dict[str, Actor]:
    return {
        row["id"]: Actor(row["id"], row["name"], row["role"], row["enabled"],
                         row["department"], row.get("manager"))
        for row in fixture("entra/employees.json")
    }


def device_owners() -> dict[str, str]:
    return {
        row["device_id"]: row["owner_id"]
        for path in ("jamf/devices.json", "intune/devices.json") for row in fixture(path)
    }


def tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower())) - {
        "a", "an", "and", "for", "how", "is", "my", "of", "on", "the", "to", "why",
    }


class KnowledgeBase:
    def __init__(self):
        self.root = ROOT / "knowledge-base"
        self.catalog = json.loads((self.root / "index.json").read_text(encoding="utf-8"))

    @staticmethod
    def can_read(actor: Actor, access: str) -> bool:
        return actor.allowed and (access == "employee" or (access == "it" and actor.is_it))

    def get(self, actor: Actor, article_id: str) -> dict | None:
        article = self.catalog.get(article_id)
        if article is None or not self.can_read(actor, article["access"]):
            return None
        return {
            "id": article_id, "title": article["title"],
            "guidance": (self.root / f"{article_id}.md").read_text(encoding="utf-8")[:850],
        }

    def search(self, actor: Actor, query: str) -> list[dict]:
        if not actor.allowed:
            return []
        terms = tokens(query)
        platforms = {platform for platform, names in {
            "macOS": {"mac", "macbook", "macos"},
            "Windows": {"windows", "intune"},
        }.items() if terms & names}
        scores = {
            article_id: len(terms & tokens(article["title"] + " " + article["tags"]))
            for article_id, article in self.catalog.items()
            if self.can_read(actor, article["access"])
            and (not platforms or not article.get("platform") or article["platform"] in platforms)
        }
        matches = sorted((key for key, score in scores.items() if score),
                         key=lambda key: (-scores[key], key))
        return [self.get(actor, key) for key in matches[:2]]


def application_access(actor: Actor, app_id: str) -> dict | None:
    app = fixture("entra/applications.json").get(app_id)
    if not actor.allowed or app is None:
        return None
    assigned = actor.id in app["assigned"]
    eligible = (not app["departments"] or actor.department in app["departments"])
    approvals = []
    if not assigned and eligible:
        if app["manager_approval"]:
            managers = actors()
            manager = managers.get(actor.manager)
            if manager is None or not manager.allowed or manager.role != "manager" or manager.id == actor.id:
                eligible = False
            else:
                approvals.append(f"manager:{manager.id}")
        if app["license_required"]:
            approvals.append("license-owner")
    return {"app_id": app_id, "name": app["name"], "assigned": assigned, "eligible": eligible,
            "approval_roles": approvals, "license_required": app["license_required"]}
