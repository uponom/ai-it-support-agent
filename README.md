# AI IT Support Agent

AI IT Support Agent is a local-first proof of concept for employee IT support. Employees describe a problem in their own words. A model running in Ollama chooses tools, uses the results to guide its investigation, and explains practical next steps.

Simulated Microsoft Entra ID records supply identity, roles, and application access data. PowerShell reads compliance and encryption details from simulated Microsoft Intune and Jamf Pro inventories. An internal Markdown knowledge base provides company procedures. For Microsoft 365 sign-in errors, the agent can look up current vendor documentation on the live Microsoft Learn server through the **Model Context Protocol (MCP)**. It can then combine that documentation with local device evidence and company guidance.

The demo covers device and sign-in troubleshooting, password recovery guidance, and application access checks. Python enforces permissions before running tools and records decisions in an audit log. The CLI lets employees preview and confirm simulated support tickets and application access requests.

## Quick start

Run these commands from the repository root. You need **Python 3.11+** and **PowerShell 7.4+**. The scripted demo below uses the Python standard library. The Ollama walkthrough also uses the MCP SDK and a locally installed `qwen3.5:4b` model.

### Try the offline demo

```sh
python3 -m agent --mode mock --scenario mac --actor ava --ask "I cannot access Microsoft 365 from my MacBook. Can you help me?"
```

Mock mode follows a script selected by `--scenario`. It runs the same authorization checks, PowerShell tools, knowledge lookup, and audit code used during live inference. Use it when you want a repeatable result without loading a model.

The terminal labels the run **MOCK**. Look for these three tool results. The actual output also includes timings.

```text
list_my_devices       | allow | ok
get_device_compliance | allow | ok
search_knowledge_base | allow | ok
```

Ava's Mac, `mac-1042`, is marked non-compliant because the fictional inventory shows an overdue macOS 15.7.3 update. The answer recommends the update and cites [KB-102](knowledge-base/KB-102.md). The CLI displays a separate evidence note because the inventory cannot establish the outcome of a Microsoft 365 sign-in.

### Ask the local model

Create a virtual environment and install the Microsoft Learn SDK once. The pip command requires version 25.1 or later. On Windows, use `.venv\Scripts\python.exe` for the virtual environment commands.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --group microsoft-learn
.venv/bin/python -m agent --actor ava --ask "I cannot access Microsoft 365 from my MacBook. Can you help me?"
```

If you manage the environment with uv, install the same group with `uv pip install --python .venv/bin/python --group microsoft-learn`.

The **LOCAL OLLAMA** banner identifies a live run. The model chooses tools based on the question and their results, so the wording and call sequence can vary. Omit `--ask` for an interactive session or `--actor` to choose a fictional user at startup.

The CLI normally starts a temporary Ollama process on loopback with cloud features disabled. To use your own cloud-disabled instance, add `--existing-server`. That mode uses `http://127.0.0.1:11434` by default. See [.env.example](.env.example) for settings. The model must already be installed.

Microsoft Learn is available by default in Ollama mode. The agent connects when it looks up a sign-in error. For a session using only local sources, add `--no-microsoft-learn`. [Microsoft Learn demo](docs/demo-guide.md#correct-a-microsoft-365-error-code-with-live-mcp)

## How it works

1. **Prepare the request.** Python sends the user's question, recent conversation, and system prompt to the local model, along with the read-only tool catalog. [System prompt](agent/prompts/system.txt)
2. **Choose a tool.** The model uses the system instructions and tool descriptions to decide what information it needs. It can propose a tool call with structured arguments.
3. **Check and run the call.** Python validates the arguments and checks the session user's permissions before running an allowed tool. It records the tool, decision, and outcome in the audit log.
4. **Use the result.** Python returns the tool result or error to the model. The model can use it to choose another tool or compose its final answer.
5. **Show the answer.** The CLI displays the response alongside the tool decisions and any retrieved knowledge sources.

For a sign-in error, the local model identifies the code or displayed error message inside the user's reply. Python verifies that the proposed search text comes verbatim from the reply. A reply such as `I found this one: AADSTS53000` can therefore produce a focused search for the code. During clarification the original reply is searchable as error text if the model cannot isolate a fragment. A miss leads to another request for the error. A match lets the agent continue with the original issue and the new documentation. Type `skip` to continue with local checks.

Ticket and access request commands follow a separate workflow. The CLI previews the draft and saves it after the user confirms.

```mermaid
flowchart TD
    User["Operator"] --> CLI["CLI<br/>Selects a fictional actor"]
    CLI -->|"Question and session actor"| Agent["Python agent runtime"]
    Agent <-->|"Questions, tool calls, results"| Provider["Ollama or scripted mock"]
    Agent -->|"Proposed read"| Policy["Tool dispatcher<br/>Validates arguments and checks permissions"]
    Policy -->|"Allowed device read"| PS["PowerShell endpoint tools"]
    PS --> Inventory["Fictional Jamf and Intune inventories"]
    Policy -->|"Article search or lookup"| KB["Markdown knowledge base"]
    Policy -->|"Sign-in error lookup"| Learn["Microsoft Learn MCP"]
    Policy -->|"Identity and application checks"| Entra["Fictional Entra records"]
    CLI -->|"Draft and explicit confirmation"| Workflow["Python request workflow"]
    Workflow -->|"Eligibility and approval route"| Entra
    Agent -->|"Tool decisions and outcomes"| DB[("Local SQLite")]
    Workflow -->|"Confirmed requests and audit events"| DB
```

### Where to find each component

| Component | Responsibility |
|---|---|
| [CLI](agent/__main__.py) | Selects the simulated actor, accepts questions and commands, and displays the results. |
| [Agent runtime](agent/runtime.py) and [providers](agent/providers.py) | Give the model the tool schemas, return observations to it, and limit how many calls one question can trigger. The [mock provider](agent/mock.py) supplies scripted calls for offline runs. |
| [Tool dispatcher](agent/tools.py) | Accepts only known tool names and valid arguments. Applies policy using the actor from the CLI session. |
| [PowerShell bridge](agent/endpoint.py) and [endpoint tools](powershell/EndpointTools.psm1) | Exchange JSON with a fixed PowerShell script and read device facts from the [Jamf and Intune fixtures](mock-data/). |
| [Knowledge and identity helpers](agent/support.py) | Search the [Markdown articles](knowledge-base/) by keyword and access level. Read [fictional Entra records](mock-data/entra/) for roles and application eligibility. |
| [Microsoft Learn MCP client](agent/microsoft_learn.py) | Searches public Microsoft Learn documentation for the submitted sign-in code or message and returns matching excerpts and source links. |
| [Request and audit storage](agent/state.py) | Stores confirmed requests and audit events in SQLite. Use `/audit` for the current actor's recent events. The default database is `.runtime/support.sqlite`. Pass `--db` to use a separate database. |

### Edit the system prompt

Edit the [system prompt](agent/prompts/system.txt) to adjust how the model uses tools and explains results. The [error lookup prompt](agent/prompts/error_lookup.txt) guides the local model when it identifies a code or message for Microsoft Learn. Start a new CLI session or type `/reset` to reload the prompts. Reset also clears the conversation and discards any pending draft. The [tool dispatcher](agent/tools.py) enforces the tool catalog, argument validation, and permissions.

## Demo and test scenarios

The [demo guide](docs/demo-guide.md) contains the launch commands, prompts, and expected results for manual walkthroughs.

| Scenario | What to verify | How to run it |
|---|---|---|
| Microsoft 365 access on a work Mac | Finds an overdue macOS update, cites KB-102, and shows the limits of the sign-in evidence. | `ava`, mock `mac` or local Ollama |
| Mac encryption | Reports FileVault status from Jamf inventory. | `ava`, mock `filevault` or local Ollama |
| Windows compliance | Finds suspended BitLocker protection and uses KB-104. | `liam`, mock `windows` or local Ollama |
| Password recovery | Finds the fictional self-service procedure in KB-107. | `ava`, mock `password` or local Ollama |
| Application eligibility and approval | Explains who should approve Finance Reporting Portal access. The confirmed `/access` request is saved as `pending_approval`. | `ava`, mock `access` or local Ollama, then `/access` in the CLI |
| Unauthorized device lookup | Denies Ava's lookup of another employee's Mac and records `access_denied`. | `ava`, mock `denial` or local Ollama |
| Escalation and ticket replay | Confirms a ticket, returns the same ID when confirmation is repeated, and displays the saved ticket and audit events. | `ava`, interactive CLI in either mode |
| Explain or correct a sign-in error | Uses the local model to identify the error in a reply, asks for a correction after a miss, and continues with a documented error in the same conversation. | [Live Microsoft Learn MCP](docs/demo-guide.md#correct-a-microsoft-365-error-code-with-live-mcp) |
| Unavailable inventory or MCP service | Records `service_unavailable` when a source cannot be reached. | Local model evaluation case H for inventory and offline pytest for MCP |

## Tests and evaluation

### Offline regression tests

Install the test dependencies in a virtual environment. The pip command requires version 25.1 or later. On Windows, use `.venv\Scripts\python.exe` for the virtual environment commands.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --group test
.venv/bin/python -m pytest
```

The Python suite checks tool routing, ownership and role decisions, workflow confirmation and replay, and service failures. It starts the CLI with the default Microsoft Learn integration and exercises the correction dialogue using simulated HTTP responses. Some tests invoke the real PowerShell dispatcher. To test the PowerShell functions directly, use Pester 6.0.1.

```sh
pwsh -NoProfile -Command 'Invoke-Pester -Path tests/powershell -CI -Output Detailed'
```

Both suites run without Ollama or API credentials. The [GitHub Actions workflow](.github/workflows/test.yml) configures the same suites for macOS, Linux, and Windows.

### Live model evaluation

The pilot checks basic inference and a dependent PowerShell tool call. The [nine-case scenario deck](tests/scenarios/evaluation.json) tests local troubleshooting, access decisions, escalation, and unavailable inventory. The live Microsoft Learn check is a separate interactive walkthrough.

```sh
python3 -m scripts.ollama_pilot --output .runtime/ollama-pilot.json
python3 -m scripts.evaluate_agent --output .runtime/live-evaluation.json
```

The JSON reports record tool outcomes, answer checks, timings, and token counts. See the [baseline results](docs/model-evaluation.md) for the observed behavior on an Apple Silicon Mac with 16 GB of unified memory.

## Scope and further reading

The project uses fictional identities, devices, and application records. The CLI actor selector is for development. Real sign-in, enterprise connectors, and an external approval queue are future work. The model's explanations can vary, and the CLI displays the available evidence and the actual tool decisions alongside them.

- [Architecture and design decisions](docs/architecture.md) and [tool contracts](docs/tools.md)
- [Security design](docs/security.md), [threat model](docs/threat-model.md), and [authorization matrix](docs/authorization-matrix.md)
- [Demo guide](docs/demo-guide.md), [model evaluation](docs/model-evaluation.md), and [roadmap](docs/roadmap.md)
