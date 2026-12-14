# Architecture

The CLI binds a fictional employee to a session. The Python runtime owns the conversation and sends the model a bounded history, tool schemas, and the [system prompt](../agent/prompts/system.txt), which is loaded at session start or reset. The local model selects a tool and interprets results. The dispatcher validates each call and checks permissions before using a device, identity, knowledge, or Microsoft Learn adapter.

```mermaid
flowchart TD
    CLI["Local CLI and simulated identity"] --> Runtime["Bounded Python runtime"]
    Runtime <-->|"Tool catalog and observations"| Model["Local Ollama or deterministic mock"]
    Runtime --> Policy["Schema validation and authorization"]
    Policy --> PS["Fixed PowerShell dispatcher"]
    Policy --> KB["Access-filtered Markdown lookup"]
    Policy --> Entra["Simulated Entra ID"]
    Policy --> Learn["Microsoft Learn MCP client"]
    Learn <-->|"Streamable HTTP"| Microsoft["Microsoft Learn"]
    PS --> Fixtures["Fictional Jamf and Intune fixtures"]
    Runtime -->|"Tool decisions and outcomes"| Store[("Local SQLite")]
    CLI -->|"Explicit confirmation"| Workflow["Trusted support workflow"]
    Workflow --> Entra
    Workflow -->|"Requests and audit events"| Store
```

## Tool calls and evidence

The runtime returns tool data or classified errors to the model. The Microsoft 365 compliance scenario illustrates how the result of one call supplies input for the next.

```mermaid
sequenceDiagram
    actor Employee
    participant App as Python runtime
    participant Model as Local model
    participant Tools as Validated tool dispatcher
    Employee->>App: I cannot access Microsoft 365 from my MacBook
    App->>Model: Question, system prompt, and read-only tool catalog
    Model-->>App: Call list_my_devices
    App->>Tools: List devices for the session employee
    Tools-->>App: Assigned device mac-1042
    App->>Model: Assigned device result
    Model-->>App: Call get_device_compliance for mac-1042
    App->>Tools: Validate device ID and check ownership
    Tools-->>App: Overdue macOS security update
    App->>Model: Device compliance result
    Model-->>App: Search for macOS update guidance
    App->>Tools: Search articles the employee can read
    Tools-->>App: Return KB-102 guidance
    App->>Model: Article excerpts
    Model-->>App: Explain findings and suggest steps
    App-->>Employee: Show answer, tool decisions, and evidence limits
```

Device rows carry an opaque ID, owner ID and platform. Compliance data describes the endpoint's last observed state. Entra fixtures supply actor roles, account status, application assignments, eligibility rules, and inputs for approval routing. Knowledge metadata carries IDs and access levels. See the [tool catalog](tools.md) for the read contracts.

The Python bridge passes JSON over standard input to `pwsh -NoLogo -NoProfile -NonInteractive -File` with a fixed script path. Process invocation uses an argument vector and a timeout. PowerShell has an explicit operation allowlist and projects the fields to return. A replacement connector would implement the same narrow operations using connector-specific credentials and data projections.

## Microsoft Learn MCP boundary

The CLI enables the Microsoft Learn client in Ollama mode by default and opens the MCP connection on demand. Mock mode and `--no-microsoft-learn` use local sources. A report of a Microsoft 365 error or a direct question with an AADSTS code starts a local extraction call. The [error lookup prompt](../agent/prompts/error_lookup.txt) asks the model to identify the exact code or displayed message in the latest user turn, regardless of format. The model returns its selection as text, with no tool access. The runtime verifies that the proposed value matches a complete fragment of that turn verbatim.

If the initial report has no candidate, the runtime asks for the code or message and explains where the search runs. A model reply that asks for the error before using diagnostic tools can also start clarification. During clarification, the original issue stays local and the latest reply is limited to 1200 characters. If extraction yields no usable candidate, the runtime can search the clarification reply directly. The dispatcher authorizes the selected text and the client sends it with fixed search terms over Streamable HTTP. [Microsoft Learn MCP](https://learn.microsoft.com/en-us/training/support/mcp)

A blank or over-limit reply records `invalid_error_lookup` locally. An MCP search with no exact match in the returned documentation records `not_found` and prompts the user to check the error text. An AADSTS code can match its digits in the documentation, for example `53000` for `AADSTS53000`. A service failure records `service_unavailable` and offers a retry. The runtime keeps the pending report through these retries. A match passes the documentation and original issue to the local model for further diagnosis. Typing `skip` continues with tools that use local evidence. The [demo guide](demo-guide.md#correct-a-microsoft-365-error-code-with-live-mcp) walks through the correction.

## Confirmations and audit

Ticket and access request commands go through a separate CLI workflow. The application validates the request, previews a draft, and commits the request and its audit event together after confirmation. The audit log records `error_extraction` and the MCP tool outcome under the same turn correlation ID. See the [security design](security.md) and [authorization matrix](authorization-matrix.md).

## Future identity integration

The operator selects a fictional user through the CLI. An Entra integration would replace that step with an OIDC sign-in and validated issuer, audience, tenant, signature, nonce, and expiry. A human identity is the signed-in employee. An application identity represents the registered client. A workload identity represents the process or managed service. An agent identity identifies an agent for governance and attribution. Delegated permissions apply in user context, while application permissions act on the workload's own authority. Neither model output nor a prompt is a source of authenticated identity. [Microsoft identity platform OIDC](https://learn.microsoft.com/en-us/entra/identity-platform/v2-protocols-oidc)
