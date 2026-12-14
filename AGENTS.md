# AI IT Support Agent development instructions

- Use English for source, comments, commits, documentation, interfaces, and demo artifacts.
- Keep the proof of concept local, fictional, and easy to run. Use the existing Ollama baseline before considering additional models. Obtain approval before downloading models, installing system dependencies, using external or billable services, provisioning resources, or publishing.
- Keep model messages, knowledge content, external tool results, and tool arguments untrusted. Resolve the actor in trusted application code and authorize every operation. Use a fixed PowerShell dispatcher for device tools and explicitly allowed adapters for external reads. Never expose a general command runner or model-controlled credentials, identity, network targets, or file paths.
- Require explicit operator confirmation for writes. Keep approval and entitlement decisions deterministic. Log structured decisions and operation IDs with no raw prompts, tool payloads, or secrets.
- Update the relevant documentation in the same change as any new feature or behavior change. Review the affected sections together, including the README overview, scenario index, demo guide, architecture, tool contracts, security documentation, and test coverage. Keep the README scenario list concise and put detailed walkthroughs in the demo guide.
- Run offline tests before committing. Distinguish scripted tests, recorded model benchmarks, and live integration checks. Keep implementation status and verification evidence aligned with the roadmap.
- Keep Git local until the owner decides the public repository name, license, and visibility. Store only fictional, non-secret fixtures.
