# Architecture

The project demonstrates how an IT support assistant can diagnose a fictional employee's issue using local enterprise data. Python owns the conversation, provider protocol, input validation, user context, authorization, workflow state, and audit events. PowerShell 7 performs narrow endpoint diagnostics against local Jamf and Intune fixtures. The model selects a tool and synthesizes its results.

The runtime loads the [system prompt](../agent/prompts/system.txt) when a session starts or resets. The file guides model behavior. The dispatcher controls which tools can run and whose data they can return.

```mermaid
flowchart TD
    CLI["Local CLI and simulated identity"] --> Runtime["Bounded Python runtime"]
    Runtime <-->|"Tool catalog and observations"| Model["Local Ollama or deterministic mock"]
    Runtime --> Policy["Schema validation and authorization"]
    Policy --> PS["Fixed PowerShell dispatcher"]
    Policy --> KB["Access-filtered Markdown lookup"]
    Policy --> Audit["Structured local audit"]
    PS --> Fixtures["Fictional Jamf and Intune fixtures"]
    CLI -->|"Explicit confirmation"| Workflow["Trusted support workflow"]
    Workflow --> Store["Local SQLite"]
```

The first vertical slice is Microsoft 365 troubleshooting for a MacBook. The model lists the current employee's devices, uses the returned ID to check compliance, searches the knowledge base, then explains the overdue update. The CLI identifies the provenance and limits of the device result. A failed support attempt can be escalated through a confirmed local ticket. The implementation status is tracked in the [roadmap](roadmap.md).

Device rows carry an opaque ID, owner ID and platform. Compliance data describes the endpoint's last observed state. Entra fixtures supply actor roles, account status, application assignments, eligibility rules, and inputs for approval routing. Knowledge metadata carries IDs and access levels. See the [tool catalog](tools.md) for the read contracts.

The Python bridge passes JSON over standard input to `pwsh -NoLogo -NoProfile -NonInteractive -File` with a fixed script path. Process invocation uses an argument vector and a timeout. PowerShell has an explicit operation allowlist and projects the fields to return. A replacement connector would implement the same narrow operations using connector-specific credentials and data projections.

The operator selects a fictional user through the CLI. An Entra integration would replace that step with an OIDC sign-in and validated issuer, audience, tenant, signature, nonce, and expiry. A human identity is the signed-in employee. An application identity represents the registered client. A workload identity represents the process or managed service. An agent identity identifies an agent for governance and attribution. Delegated permissions apply in user context, while application permissions act on the workload's own authority. Neither model output nor a prompt is a source of authenticated identity. [Microsoft identity platform OIDC](https://learn.microsoft.com/en-us/entra/identity-platform/v2-protocols-oidc)
