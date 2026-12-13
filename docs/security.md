# Security design

The CLI binds a fictional actor before the model receives a request. Every call passes explicit schema validation, actor status and role checks, and any resource-based policy. The Python dispatcher checks the device owner before invoking PowerShell and verifies ownership again on the returned record. Privileged and inactive identities follow the [authorization matrix](authorization-matrix.md).

The agent's callable tools are read-only. Workflow commands are interpreted by the CLI and validated by trusted code. A confirmation token is tied to a single actor, session, and draft. SQLite enforces one record per actor and operation ID, including retry and concurrent confirmation, and commits the workflow record and its audit event together. The simulated reviewer route does not change application assignments.

Tool, inference and workflow audit events use a structured format with time, actor, session, operation, status, duration where relevant, and correlation ID for tracked inference and workflow creation. Ticket state stores the explicitly entered fictional title or application ID. Audit events exclude chat text, tool arguments and results, draft titles, error internals, and model reasoning. Readable CLI activity reflects recorded decisions and outcomes. The local database is writable by the OS account running the app.

The transport rejects non-loopback origins and redirects, ignores HTTP proxies, and verifies the model is present in the local inventory. The temporary server disables Ollama cloud features, checks that the server reports them disabled, and sets the MLX disk-cache limit to zero. When using an existing server, the operator configures and verifies its settings. Model claims remain fallible. Statements with operational consequences require evidence from tools or the underlying service.

Production deployment would require verified OIDC identity, separately scoped connector identities and credentials, tenant-aware authorization, per-user state isolation, append-only audit retention with access controls, protected token and secret storage, meaningful end-to-end availability and privacy controls, and independent security testing.
