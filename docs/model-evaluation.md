# Model and integration evaluation

## Test environment

Verified on an ARM64 Mac with 16 GB of unified memory, Ollama 0.40.22, PowerShell 7.6.8 and Python 3.14/3.15. The installed `qwen3.5:4b` resolved to the MLX NVFP4 build with digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`. The catalog tag can change independently of this repository. A temporary loopback server logged that cloud features were disabled. Requests used 8192 context tokens, a 512-token generation cap, temperature 0, and a single loaded model.

## Protocol pilot

| Stage | Observed behavior | Inference HTTP time | Input / output tokens |
|---|---|---:|---:|
| Basic | Returned the requested single-word response | 6.12 s including model loading | 66 / 1 |
| Single tool and answer | Called `list_my_devices`, received PowerShell data, and returned `mac-1042` | 1.89 s over 2 calls | 836 / 30 |
| Dependent tool sequence | Used the ID from `list_my_devices` as `get_device_compliance` input and reported macOS 15.7.3 as overdue | 6.62 s over 3 calls | 1,472 / 140 |

Ollama reported a loaded-model size of approximately 4.20 GB after the pilot. macOS reported 16% system-wide memory free in the sample taken after the run. These are point-in-time measurements. Model size varies with context and runtime allocations.

## Local scenario baseline

Reproduce the local pilot and scenario deck with the [commands in the README](../README.md#tests-and-evaluation). [The scenario deck](../tests/scenarios/evaluation.json) checks two macOS troubleshooting paraphrases, FileVault, Windows compliance, access eligibility, self-service password reset, a denied lookup, escalation, and unavailable inventory. It records selected tools, policy and execution statuses, article IDs, expected phrases, the evidence display, per-inference latencies, and token counts. Review the saved answers for misleading claims or missed remediation.

Assisted troubleshooting, application policy, and model-generated prose are evaluated together in the live run. SQLite idempotency, confirmation integrity and controlled untrusted content are covered by deterministic pytest cases. The live evaluator makes zero workflow writes and uses a temporary database.

The recorded baseline run before the Microsoft Learn integration passed **9 of 9** cases with zero workflow writes. The model chose the correct dependent steps for both Microsoft 365 paraphrases. The denial was enforced by the dispatcher. The unavailable endpoint was tried twice and the agent offered escalation. Earlier runs exposed weak escalation guidance, a skipped password-reset lookup, and irrelevant retrieval results. Tool guidance, platform filtering, and the compliance evidence note were then improved.

| Scenario | Time | Input / output tokens |
|---|---:|---:|
| A1 Microsoft 365 on Mac | 13.29 s | 4,983 / 311 |
| A2 Microsoft 365 paraphrase | 11.46 s | 5,039 / 286 |
| B FileVault | 3.39 s | 3,427 / 84 |
| C Windows | 9.20 s | 4,968 / 256 |
| D Application eligibility | 2.84 s | 2,244 / 76 |
| E Password reset | 2.99 s | 2,303 / 80 |
| F Authorization denial | 3.40 s | 2,214 / 97 |
| G Escalation guidance | 3.01 s | 1,087 / 90 |
| H Endpoint service failure | 2.84 s | 2,236 / 78 |

The tool loop repeats conversation context across inference calls, so input token totals are summed per scenario. The loaded-model snapshot at the end of the suite was about 5.91 GB according to Ollama. Scenario times include local processing and vary with caching and system load. Only the installed 4B model was measured.

## Two-turn Microsoft Learn MCP check

The local `qwen3.5:4b` asked for the error code without using a tool on the first turn. After the user supplied `AADSTS53000`, the agent queried the live Microsoft Learn MCP server with the public code and fixed search terms. The server returned two matching excerpts in one lookup. The next tool calls found the simulated Mac, checked its compliance, and retrieved internal guidance including KB-102. The audit recorded `microsoft_learn_mcp` as the lookup source. The CLI displayed the documentation links and identified the limits of the device evidence.

## Correcting an unmatched error code

A three-turn check with the same local model and live MCP service found no exact match for `AADSTS99999999`. The runtime displayed a request to verify the code and waited for the next message. The corrected `AADSTS53000` lookup returned two matching excerpts. The model retained the original Mac context, checked the simulated device, and retrieved KB-102. The audit recorded `not_found` and `ok` in the same session with separate correlation IDs. Offline checks covered an unrelated search result and an unavailable MCP service.

The model's explanation was more certain about the cause of the sign-in failure than the inventory supported. The CLI evidence note identified the actual Conditional Access decision as unknown. Use the [live demo walkthrough](demo-guide.md#correct-a-microsoft-365-error-code-with-live-mcp) to reproduce the integration check.

### Earlier format-based behavior

A manual run supplied `8x000438234` after the model requested a Microsoft 365 error code. The code fell outside the AADSTS lookup format. The model continued with local tools and incorrectly presented a device finding as the code's meaning. After the runtime check was added, replaying the same dialogue with local Ollama produced a clarification and an `unsupported_error_code` audit event before inference or tool execution on that turn. A corrected `AADSTS53000` continued the same session through an offline MCP test double.

### Arbitrary error replies

The original free-form search was exercised with the MCP SDK over simulated HTTP. The outbound requests contained the exact submitted text and fixed search terms. A symbol-only reply, a free-text error message, and a reply containing `8x000438234` each received unrelated documentation and produced `not_found`. The corrected `AADSTS53000` produced `ok` in the same session and passed a matching excerpt and the original issue to a deterministic model stub. The audit contained four outcomes with distinct correlation IDs and omitted the queries. The offline regression suite also covers blank and over-limit replies, an unavailable MCP service, and an explicit `skip`.

The CLI regression test launches Ollama mode with a model stub and no Microsoft Learn flag. It observes no MCP traffic on startup or while asking for the error, then follows a failed lookup and a successful correction over simulated HTTP. A separate test exercises the local-only Ollama option with the SDK unavailable.

### AADSTS codes inside conversational replies

A manual run returned `not_found` for `Okay, I found yet another one: AADSTS53000`. The client searched the sentence and required a match for the sentence in the returned documentation. The CLI regression test reproduced the miss even when the response contained the documented numeric code `53000`. It now replays four replies through the MCP SDK with simulated HTTP and verifies three misses followed by a match.

### Local model extraction

The local `qwen3.5:4b` asked for the error before doing a lookup and then selected the expected text in all six replies against a lookup stub. These included `8x0002342311` inside a conversational reply, the identifier `Glass Orchid/7!` alongside an earlier code, and the Cyrillic message `Синяя комета` alongside a ticket number.

The same model and live Microsoft Learn MCP then handled two conversational replies in one session. Only the extracted codes and fixed search terms went to the server. `AADSTS99999999` recorded `not_found`. The correction, `AADSTS53000`, recorded `ok` and returned the Conditional Access troubleshooting and Entra error-code references.
