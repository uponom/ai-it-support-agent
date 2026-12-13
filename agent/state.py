"""Local support state, transactionally audited writes, and idempotency."""
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from .support import Actor, application_access


@dataclass(frozen=True)
class Draft:
    operation_id: str
    kind: str
    actor_id: str
    session_id: str
    detail: str


class WorkflowError(Exception):
    """The operation was invalid or denied."""


class State:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self.transaction() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS audit (event TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS requests (
                    id TEXT PRIMARY KEY, actor TEXT NOT NULL, session TEXT NOT NULL,
                    operation_id TEXT NOT NULL, kind TEXT NOT NULL, detail TEXT NOT NULL,
                    status TEXT NOT NULL, approvals TEXT NOT NULL,
                    UNIQUE(actor, operation_id)
                );
            """)

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def record(db, event):
        document = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), **event}
        db.execute("INSERT INTO audit VALUES (?)", (json.dumps(document),))

    def event(self, **event):
        with self.transaction() as db:
            self.record(db, event)

    def audit(self, actor: Actor) -> list[dict]:
        if not actor.allowed:
            return []
        with self.transaction() as db:
            # Read only this owner's events. No tool payloads or conversation text are stored here.
            rows = db.execute("SELECT event FROM audit WHERE json_extract(event, '$.actor') = ? "
                              "ORDER BY rowid DESC LIMIT 50", (actor.id,))
            return [json.loads(row["event"]) for row in rows]

    @staticmethod
    def policy(actor, kind, detail):
        if not actor.allowed:
            raise WorkflowError("inactive_identity")
        if kind == "ticket":
            if not re.fullmatch(r"[^\x00-\x1f\x7f]{3,100}", detail):
                raise WorkflowError("Enter a fictional ticket title of 3 to 100 characters.")
            return "open", []
        if kind == "access":
            access = application_access(actor, detail)
            if not access or not access["eligible"] or access["assigned"]:
                raise WorkflowError("application_unavailable_or_already_assigned")
            status = "pending_approval" if access["approval_roles"] else "pending_fulfillment"
            return status, access["approval_roles"]
        raise WorkflowError("unknown_operation")

    def draft(self, actor: Actor, session: str, kind: str, detail: str) -> Draft:
        try:
            self.policy(actor, kind, detail)
        except WorkflowError:
            self.event(actor=actor.id, session=session, operation=f"draft_{kind}", decision="deny")
            raise
        return Draft(uuid4().hex, kind, actor.id, session, detail)

    def confirm(self, actor: Actor, session: str, draft: Draft, confirmed_id: str) -> dict:
        # The CLI supplies the confirmation token, never the model.
        if (not actor.allowed or (actor.id, session, confirmed_id)
                != (draft.actor_id, draft.session_id, draft.operation_id)):
            self.event(actor=actor.id, session=session, operation="confirm", decision="deny")
            raise WorkflowError("confirmation_denied")
        try:
            status, approvals = self.policy(actor, draft.kind, draft.detail)
        except WorkflowError:
            self.event(actor=actor.id, session=session, operation=f"create_{draft.kind}", decision="deny")
            raise

        prefix = {"ticket": "IT", "access": "AR"}[draft.kind]
        with self.transaction() as db:
            cursor = db.execute(
                "INSERT INTO requests VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(actor, operation_id) DO NOTHING",
                (f"{prefix}-{uuid4().hex[:12]}", actor.id, session, draft.operation_id, draft.kind,
                 draft.detail, status, json.dumps(approvals)),
            )
            row = db.execute("SELECT * FROM requests WHERE actor = ? AND operation_id = ?",
                             (actor.id, draft.operation_id)).fetchone()
            if (row["kind"], row["detail"], row["session"]) != (draft.kind, draft.detail, session):
                raise WorkflowError("operation_conflict")
            self.record(db, {"actor": actor.id, "session": session, "operation": f"create_{draft.kind}",
                             "decision": "allow", "status": "created" if cursor.rowcount else "replayed",
                             "request_id": row["id"], "correlation_id": draft.operation_id})
            return self.public_row(row)

    @staticmethod
    def public_row(row):
        return {"id": row["id"], "type": row["kind"], "detail": row["detail"],
                "status": row["status"], "approvals": json.loads(row["approvals"])}

    def get(self, actor: Actor, session: str, request_id: str) -> dict | None:
        with self.transaction() as db:
            row = db.execute("SELECT * FROM requests WHERE id = ? AND actor = ?",
                             (request_id, actor.id)).fetchone() if actor.allowed else None
            self.record(db, {"actor": actor.id, "session": session, "operation": "get_request",
                             "decision": "allow" if row else "deny",
                             "status": "ok" if row else "request_unavailable"})
            return self.public_row(row) if row else None
