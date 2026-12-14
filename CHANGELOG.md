# Changelog

## Unreleased

- Added a local Ollama and PowerShell pilot with basic, single-tool, and dependent multi-step scenarios.
- Added a CLI with a fictional actor, local and deterministic mock providers, endpoint and knowledge diagnostics, and structured audit events.
- Added trusted local confirmation and idempotent persistence for support tickets and application access requests.
- Added a fictional corporate application catalog, Markdown knowledge base, offline test workflow, local evaluation suite, and portfolio documentation.
- Added Microsoft Learn MCP lookups for sign-in errors, enabled by default in Ollama mode, and a demo that corrects an unmatched error code in the same conversation. Use `--no-microsoft-learn` for local sources only.
- Accept any nonblank error reply within the input limit for Microsoft Learn lookup. Ask for a correction when the returned documentation contains no match and keep the original issue in the same session.
- Use the local model to identify error codes and displayed messages in conversational replies, with verbatim validation before search. Recognize official excerpts that show the numeric form of an AADSTS code.
