# Tool contracts

All model tools below are read-only. Inputs are JSON objects with exact fields. The [authorization matrix](authorization-matrix.md) defines supported actors and ownership.

| Tool | Model input | Success payload |
|---|---|---|
| `list_my_devices` | Empty object | `data` array with device ID, name and platform |
| `get_device_compliance` | `device_id`, a `mac-NNNN` or `win-NNNN` identifier | `data` object with device ID, platform, OS version, compliance status, reason and required update |
| `get_encryption_status` | `device_id` | `data` object with device ID, platform and encryption status |
| `search_knowledge_base` | `query`, at most 120 characters | `articles` array of at most two article IDs, titles and excerpts |
| `get_knowledge_base_article` | `article_id`, a `KB-NNN` identifier | `articles` array with the matching article when authorized |
| `get_application_access` | `app_id`, a lowercase slug | `application` object with ID, display name, assignment, eligibility, licensing and approval route |

Each error payload has a machine-readable `error` field. Policy and validation can return `inactive_identity`, `access_denied`, `invalid_arguments`, `article_unavailable` or `unknown_tool`. Reads can return `not_found`, `powershell_missing`, `service_timeout`, or `service_unavailable`. Only temporary PowerShell read failures are retried, at most once after the first attempt. Each PowerShell attempt has a five-second process timeout. The loop defaults to a maximum of six inference iterations and six tool invocations. Ollama context, generation length and HTTP timeout are configurable.

The CLI supports the separate `/ticket`, `/access`, `/confirm`, and `/status` operations. A confirmed request returns its ID, type, status, detail, and approval route. The ticket store plays the role of a minimal fictional service desk. A repeated confirmation in the same session returns the saved request, while a different operation ID is a new request.
