# ADR 001: Local inference and restricted PowerShell tools

Use native Ollama chat as the first live protocol. It supports non-streaming tool calls, named tool results, context and generation limits, and inference timing. Start with `qwen3.5:4b` at 8192 tokens and test actual conversation behavior before adopting it. A deterministic mock will use the same provider interface. Keep an optional OpenAI-compatible provider outside the pilot until external use is approved.

Use Python standard library HTTP and SQLite to minimize runtime dependencies, pytest for Python tests, and Pester for the PowerShell functions. Use lexical search over small, categorized Markdown articles. A hybrid index may be useful when the corpus grows. Keep the tool catalog and policy independent of provider choices.

Run Ollama on loopback with cloud functions disabled, one concurrent request, and one loaded model. Use a project-owned process for reproducible pilot settings rather than changing the user's service or profile. [Ollama Chat API](https://docs.ollama.com/api/chat) · [Ollama tool calling](https://docs.ollama.com/capabilities/tool-calling) · [Ollama local settings](https://docs.ollama.com/faq)

Normal Ollama sessions can use Microsoft Learn MCP as a source while inference stays local. The CLI discloses the external lookup. The model identifies the code or displayed message and the runtime verifies it against the latest user turn before querying Microsoft. Use `--no-microsoft-learn` for a session with local sources only. [Microsoft Learn MCP boundary](../architecture.md#microsoft-learn-mcp-boundary)
