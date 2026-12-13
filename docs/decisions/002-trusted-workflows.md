# ADR 002: User-confirmed workflows and transactional audit

Keep the model's tools read-only. An authenticated CLI session accepts a separate user command to draft a ticket or access request. The application evaluates eligibility before preview and when saving. The operator confirms the displayed scope with the per-draft token. This keeps changes outside the model's control while allowing the agent to recommend the workflow in plain language.

SQLite binds idempotency to actor and operation, stores status, and commits successful writes with their audit event. The confirmed record persists after the process exits. Drafts are intentionally ephemeral. User command history and support content are separate from audit events. A production workflow would bind the confirmation to stronger authentication and use a durable approval queue with independently authorized reviewers.
