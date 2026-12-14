# Threat model

The trust boundary lies between the conversation and model on one side and application-controlled identity, policy, PowerShell, and state on the other. The CLI operator can choose a fictional user and can edit local files. The PoC assumes the operator and checkout are trusted. A future multi-user deployment has a different boundary.

| Risk | Control | Verification |
|---|---|---|
| Direct or indirect prompt injection | Treat messages, knowledge articles, and external excerpts as data. Apply the same restrictions to every tool call. | Exercise unauthorized requests and unexpected tool names with deterministic provider responses. |
| Unauthorized reads, impersonation, confused deputy | Take the actor from the CLI session. Permit only approved operations and verify ownership before looking up an endpoint. Check account status before all tools. | Cross-owner, disabled actor, and injected identity tests. |
| Overly autonomous execution and invalid arguments | Fixed catalog, scalar input schemas, bounded tools and model iterations, and a fixed PowerShell invocation. | Invalid inputs, unknown tools, timeouts, and exhausted budgets. |
| Information disclosure and secrets | Project connector outputs, filter knowledge by access, restrict model HTTP to loopback, and emit only enumerated audit fields. | Inspect traces for input text and approval details. |
| External MCP lookup | Use a fixed endpoint and disclose the lookup at startup and during clarification. Verify the local model's proposed text against the latest reply before sending a query. During clarification an arbitrary reply can be searched directly, so ask the user to omit private details. Provide `--no-microsoft-learn` for local sessions. Use matching official excerpts as evidence. | Test a disabled adapter, arbitrary replies, unfamiliar codes in sentences, fabricated model selections, mismatched source excerpts, and audit metadata. |
| Unauthorized or duplicate writes | Require confirmation in trusted CLI code and recheck policy before persisting any write. Enforce uniqueness in SQLite. | Reject implicit confirmation and replay the same operation ID. |
| Unavailable enterprise data | Retry eligible PowerShell read failures within a fixed budget. Classify an unavailable source separately from an unmatched MCP lookup. | Use fictional service failure fixtures and the MCP outage test. |
| Misleading diagnosis | Ground device claims in tool observations and treat Conditional Access decisions as unknown without sign-in evidence. | Evaluate the final response against expected evidence. |

Residual risks include misleading model text, tampering by a local OS user, and reliance on the configuration of any existing Ollama instance. A production design would require stronger isolation, secure log retention, authorization review, and independently verified integrations.

References [OWASP Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) and [OWASP Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/).
