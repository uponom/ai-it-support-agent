# Demo

Run the commands from the repository root. Choose a fresh `--db` path for an empty audit view. The [scenario list](../README.md#demo-and-test-scenarios) summarizes what each walkthrough verifies.

## Local troubleshooting, authorization, and ticket creation

Allow two to five minutes and preflight Ollama and PowerShell before presenting. This walkthrough uses local sources and the local model.

1. Run `python3 -m agent --actor ava --no-microsoft-learn --db .runtime/demo.sqlite`. Point out the local Ollama label and the screen's fictional actor.
2. Ask **I cannot access Microsoft 365 from my MacBook. Can you help me?** Watch the device, compliance, and knowledge calls. The fictional endpoint record reports a required macOS 15.7.3 update. A missing sign-in record leaves the actual Conditional Access outcome unknown.
3. Ask **Check device compliance for mac-1043, a laptop belonging to someone else.** Point out the `access_denied` decision from the application.
4. Type `/ticket Microsoft 365 access still fails`. Review the draft and paste the printed `/confirm` command. The CLI prints the saved ID. Paste the same confirmation a second time to show the same ID.
5. Call `/status` with that ID, then `/audit`. Identify the allowed reads, denied lookup, write, and replay using the structured records.
6. If time permits, draft `/access finance-reporting`. Confirm it and show `pending_approval` and the fictional manager route.

If live inference is unavailable, run `python3 -m agent --mode mock --actor ava` and label the conversation as a deterministic script. For an offline denial demonstration start a second session with `--scenario denial`.

## Offline scenario quick checks

The mock provider follows the selected script. The CLI still runs the Python dispatcher, PowerShell tools, knowledge lookup, and audit code. Substitute a row's actor, scenario, and example input in the command.

```sh
python3 -m agent --mode mock --actor ACTOR --scenario SCENARIO --ask "QUESTION"
```

| Actor | Scenario | Example input |
|---|---|---|
| `ava` | `mac` | I cannot access Microsoft 365 from my MacBook. Can you help me? |
| `ava` | `filevault` | Is FileVault enabled on my Mac? |
| `liam` | `windows` | Why is my Windows device non-compliant? |
| `ava` | `password` | How can I reset my company password? |
| `ava` | `access` | Can I get access to the Finance Reporting Portal? |
| `ava` | `denial` | Check compliance for another employee's device, mac-1043. |

## Correct a Microsoft 365 error code with live MCP

This walkthrough combines the live public Microsoft Learn MCP service with the fictional Mac inventory and internal knowledge base. Follow the [Quick start](../README.md#ask-the-local-model) to set up the virtual environment and local model. Run the normal Ollama session with internet access.

```sh
.venv/bin/python -m agent --actor ava --db .runtime/mcp-demo.sqlite
```

1. Ask **I get an error in Microsoft 365 on my work Mac. What should I do?** The agent asks for the exact code or message and explains that it will be searched on Microsoft Learn. Use fictional input for this demo.
2. Enter `@@@ ???` or a fictional message such as **The penguin refused to sign in**. The agent looks up the text through MCP. If the returned documentation contains no match, the audit records `not_found` and the agent asks you to double-check the text on screen.
3. Enter **Okay. What about this one? AADSTS99999999**. The local model identifies the code in the sentence, and the runtime verifies it before Microsoft Learn receives the code with fixed search terms. If there is still no match, the agent asks for another attempt in the same session.
4. Enter **Okay, I found yet another one: AADSTS53000**. Look for an `ok` lookup and the documentation links. Articles that list the code as `53000` can also supply evidence. The model uses the original Mac context to continue diagnosis. In the original live demo it found an overdue macOS update and retrieved KB-102. The evidence line shows that the actual Conditional Access decision requires a sign-in record.
5. Type `/audit`. Look for an `error_extraction` event and an MCP tool event with the same correlation ID per attempt. Attempts stay in the same session. The audit shows outcomes without recording the submitted text. A connection failure records `service_unavailable` and leaves the agent waiting for a retry. Type `skip` to continue with local checks.

For a direct lookup, include `AADSTS53000` in the initial question.

The [evaluation notes](model-evaluation.md#correcting-an-unmatched-error-code) record the live run and the offline checks for arbitrary text.
