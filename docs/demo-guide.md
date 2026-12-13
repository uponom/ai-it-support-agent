# Demo

Allow two to five minutes. Preflight the local model and PowerShell once before presenting. Run from the checkout. Use a fresh `--db` path to start with an empty audit view.

1. Run `python3 -m agent --actor ava --db .runtime/demo.sqlite`. Point out the local Ollama label and the screen's fictional actor.
2. Ask **I cannot access Microsoft 365 from my MacBook. Can you help me?** Watch the device, compliance, and knowledge calls. The fictional endpoint record reports a required macOS 15.7.3 update. A missing sign-in record leaves the actual Conditional Access outcome unknown.
3. Ask **Check device compliance for mac-1043, a laptop belonging to someone else.** Point out the `access_denied` decision from the application.
4. Type `/ticket Microsoft 365 access still fails`. Review the draft and paste the printed `/confirm` command. The CLI prints the saved ID. Paste the same confirmation a second time to show the same ID.
5. Call `/status` with that ID, then `/audit`. Identify the allowed reads, denied lookup, write, and replay using the structured records.
6. If time permits, draft `/access finance-reporting`. Confirm it and show `pending_approval` and the fictional manager route.

If live inference is unavailable, run `python3 -m agent --mode mock --actor ava` and label the conversation as a deterministic script. For an offline denial demonstration start a second session with `--scenario denial`.
