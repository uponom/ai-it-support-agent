# Implementation backlog

| Milestone | Status and next acceptance |
|---|---|
| Discovery | Local tool audit, architecture, authorization matrix, trust boundaries and threat model are documented. |
| Ollama pilot | Baseline ran basic inference, a single native tool, and a dependent multi-step call against PowerShell. |
| Local MVP | CLI, read-only tools, knowledge access, authorization, support and access requests, persistent audit, and deterministic retries are implemented. |
| Local MCP demo | Planned. Add a read-only Service Health server over stdio with fictional Microsoft 365 incident data. Demonstrate an active incident, a healthy service that leads to device troubleshooting, and an unavailable server. Show the tool outcome in the audit trail. |
| Remote MCP demo | Microsoft Learn is available on normal Ollama startup. The clarification step searches error replies in any format and asks for a correction after a miss. See the [evaluation notes](model-evaluation.md#correcting-an-unmatched-error-code) for live and offline evidence. |
| Portfolio quality | Demo walkthroughs, a scenario deck, macOS tests, and cross-platform CI configuration are available. Repeat live checks before presenting. |
| Broader workflow | Add manager review screens, richer support ticket categories and priorities, ticket queues and escalation ownership, broader Entra group and entitlement fixtures, and additional endpoint inventory operations where useful. |
| Publication | The initial PoC is published publicly without a license file. [GitHub repository](https://github.com/uponom/ai-it-support-agent) |
| Optional local enhancements | Compare `qwen3.5:9b` and `qwen3:8b` after download approval and resource review. Evaluate a lightweight local web UI and hybrid retrieval after additional model evidence. |
| Future integrations | Entra OIDC and agent identity, Microsoft Graph and Intune, Jamf Pro, Adaxes, Google Workspace, Slack, Jira, Azure, optional OpenAI-compatible provider, Terraform, deployment and enterprise governance. |
