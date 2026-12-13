# AI IT Support Agent

This local proof of concept demonstrates how an AI help desk can investigate requests employees describe in their own words. A language model running in Ollama chooses which tools to call, uses their results to guide the investigation, and explains its findings with practical next steps.

The agent draws on three kinds of company information. Simulated Microsoft Entra ID records provide identity, roles, and application access details. PowerShell tools read device compliance and encryption data from simulated Microsoft Intune and Jamf Pro inventories. A searchable Markdown knowledge base supplies troubleshooting steps and policy articles the agent can cite.

The demo covers device and sign-in troubleshooting, password recovery guidance, and application access checks. Python enforces permissions before running tools and records decisions in an audit log. The CLI lets employees preview and confirm simulated support tickets and application access requests.

## Quick start

Run these commands from the repository root. You need **Python 3.11+** and **PowerShell 7.4+**. The application uses the Python standard library. Live mode also requires Ollama and a locally installed `qwen3.5:4b` model.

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

```sh
python3 -m agent --actor ava --ask "I cannot access Microsoft 365 from my MacBook. Can you help me?"
```

The **LOCAL OLLAMA** banner identifies a live run. The model chooses tools based on the question and their results, so the wording and call sequence can vary. Omit `--ask` for an interactive session or `--actor` to choose a fictional user at startup.

The CLI normally starts a temporary Ollama process on loopback with cloud features disabled. To use your own cloud-disabled instance, add `--existing-server`. That mode uses `http://127.0.0.1:11434` by default. See [.env.example](.env.example) for settings. The model must already be installed.

## How it works

1. **Prepare the request.** Python sends the user's question, recent conversation, and system prompt to the local model, along with the read-only tool catalog. [System prompt](agent/prompts/system.txt)
2. **Choose a tool.** The model uses the system instructions and tool descriptions to decide what information it needs. It can propose a tool call with structured arguments.
3. **Check and run the call.** Python validates the arguments and checks the session user's permissions before running an allowed tool. It records the tool, decision, and outcome in the audit log.
4. **Use the result.** Python returns the tool result or error to the model. The model can use it to choose another tool or compose its final answer.
5. **Show the answer.** The CLI displays the response alongside the tool decisions and any retrieved knowledge sources.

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
    Policy -->|"Identity and application checks"| Entra["Fictional Entra records"]
    CLI -->|"Draft and explicit confirmation"| Workflow["Python request workflow"]
    Workflow -->|"Eligibility and approval route"| Entra
    Agent -->|"Tool decisions and outcomes"| DB[("Local SQLite")]
    Workflow -->|"Confirmed requests and audit events"| DB
```

### From question to diagnosis

Ava's question takes several steps because the compliance tool needs a device ID. The runtime sends each authorized result back to the model so it can decide what to do next.

```mermaid
sequenceDiagram
    actor Ava
    participant App as Python runtime
    participant Model as Local model
    participant Tools as Authorized tools
    Ava->>App: I cannot access Microsoft 365 from my MacBook
    App->>Model: Question, system prompt, and read-only tool catalog
    Model-->>App: Call list_my_devices
    App->>Tools: List devices for Ava's session identity
    Tools-->>App: PowerShell returns mac-1042
    App->>Model: Assigned device result
    Model-->>App: Check compliance for mac-1042
    App->>Tools: Validate device ID and check ownership
    Tools-->>App: PowerShell reports an overdue macOS 15.7.3 update
    App->>Model: Compliance result
    Model-->>App: Search for macOS update guidance
    App->>Tools: Search articles available to Ava
    Tools-->>App: Return KB-102 guidance
    App->>Model: Article excerpts
    Model-->>App: Explain the finding and suggest remediation
    App-->>Ava: Show answer, tool decisions, and evidence limits
```

If Ava asks for another employee's device, the dispatcher returns `access_denied` before PowerShell reads the requested record. The runtime sends the denial back to the model and records it in the audit log. The [authorization matrix](docs/authorization-matrix.md) shows how the rules depend on account state, role, and ownership.

### Where to find each component

| Component | Responsibility |
|---|---|
| [CLI](agent/__main__.py) | Selects the simulated actor, accepts questions and commands, and displays the results. |
| [Agent runtime](agent/runtime.py) and [providers](agent/providers.py) | Give the model the tool schemas, return observations to it, and limit how many calls one question can trigger. The [mock provider](agent/mock.py) supplies scripted calls for offline runs. |
| [Tool dispatcher](agent/tools.py) | Accepts only known tool names and valid arguments. Applies policy using the actor from the CLI session. |
| [PowerShell bridge](agent/endpoint.py) and [endpoint tools](powershell/EndpointTools.psm1) | Exchange JSON with a fixed PowerShell script and read device facts from the [Jamf and Intune fixtures](mock-data/). |
| [Knowledge and identity helpers](agent/support.py) | Search the [Markdown articles](knowledge-base/) by keyword and access level. Read [fictional Entra records](mock-data/entra/) for roles and application eligibility. |
| [Request and audit storage](agent/state.py) | Saves confirmed operations in `.runtime/support.sqlite`. A request and its creation event are stored in the same transaction. The audit log records tool decisions and outcome metadata. |

### Edit the system prompt

Edit [the system prompt](agent/prompts/system.txt) to adjust how the model uses tools and explains results. Start a new CLI session or type `/reset` to load the edited file. Reset also clears the conversation and discards any pending draft. The [tool dispatcher](agent/tools.py) enforces the tool catalog, argument validation, and permissions.

## Try other scenarios

Run any row by replacing `ACTOR`, `SCENARIO`, and `QUESTION` in the offline command below. In live mode, omit `--mode mock` and `--scenario` so the model selects its own tools.

```sh
python3 -m agent --mode mock --actor ACTOR --scenario SCENARIO --ask "QUESTION"
```

| Actor | Mock scenario | Example question | What to look for |
|---|---|---|---|
| `ava` | `filevault` | Is FileVault enabled on my Mac? | The inventory reports FileVault enabled. |
| `liam` | `windows` | Why is my Windows device non-compliant? | BitLocker protection is suspended. The answer cites KB-104. |
| `ava` | `password` | How can I reset my company password? | The answer gives the self-service procedure from KB-107. |
| `ava` | `access` | Can I get access to the Finance Reporting Portal? | Ava's fictional manager must approve the request. |
| `ava` | `denial` | Check compliance for another employee's device, mac-1043. | The tool trace shows `deny \| access_denied`. |

### Confirm a ticket and inspect the audit trail

Start a session with a separate demo database. The commands in this walkthrough also work in live mode.

```sh
python3 -m agent --mode mock --actor ava --db .runtime/readme-demo.sqlite
```

1. Ask the Microsoft 365 question, then type `/ticket Microsoft 365 access still fails` at the `IT support>` prompt.
2. Review the draft and paste the exact `/confirm` command printed by the CLI. The response includes an `IT-…` ID with status `open`.
3. Paste the same confirmation again in the same session. The response returns the same ID. Type `/status` followed by that ID to read the saved ticket.
4. Type `/access finance-reporting` and confirm the new draft. The `AR-…` record should show `pending_approval` and the fictional approval route `manager:mina`.
5. Type `/audit` to see the current actor's recent events, including `created` and `replayed` for the ticket. Use `/quit` to leave the session.

The access workflow saves the request for simulated review in the local database.

## Tests and evaluation

### Offline regression tests

Install the test dependencies in a virtual environment. The pip command requires version 25.1 or later. On Windows, use `.venv\Scripts\python.exe` for the virtual environment commands.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --group test
.venv/bin/python -m pytest
```

The Python suite checks the tool loop, ownership and role decisions, workflow confirmation, duplicate requests, and failure handling. Some tests invoke the real PowerShell dispatcher. To test the PowerShell functions directly, use Pester 6.0.1.

```sh
pwsh -NoProfile -Command 'Invoke-Pester -Path tests/powershell -CI -Output Detailed'
```

Both suites run without Ollama or API credentials. The [GitHub Actions workflow](.github/workflows/test.yml) configures the same suites for macOS, Linux, and Windows.

### Live model evaluation

Use the installed model to reproduce two levels of testing. The pilot checks basic inference and a dependent PowerShell tool call. The wider suite runs a [scenario deck](tests/scenarios/evaluation.json) that includes authorization denial, service failure, and a paraphrased Microsoft 365 question.

```sh
python3 -m scripts.ollama_pilot --output .runtime/ollama-pilot.json
python3 -m scripts.evaluate_agent --output .runtime/live-evaluation.json
```

The JSON reports record tool outcomes, answer checks, timings, and token counts. See the [baseline results](docs/model-evaluation.md) for the observed behavior on an Apple Silicon Mac with 16 GB of unified memory.

## Scope and further reading

The project uses fictional identities, devices, and application records. The CLI actor selector is for development. Real sign-in, enterprise connectors, and an external approval queue are future work. The model's explanations can vary, and the CLI displays the available evidence and the actual tool decisions alongside them.

- [Architecture and design decisions](docs/architecture.md) and [tool contracts](docs/tools.md)
- [Security design](docs/security.md), [threat model](docs/threat-model.md), and [authorization matrix](docs/authorization-matrix.md)
- [Short interview demo](docs/demo-guide.md), [interview guide](docs/interview-guide.md), and [roadmap](docs/roadmap.md)
