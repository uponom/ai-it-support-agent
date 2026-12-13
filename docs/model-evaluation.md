# Local model evaluation

## Test environment

Verified on an ARM64 Mac with 16 GB of unified memory, Ollama 0.40.22, PowerShell 7.6.8 and Python 3.14/3.15. The installed `qwen3.5:4b` resolved to the MLX NVFP4 build with digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`. The catalog tag can change independently of this repository. A temporary loopback server logged that cloud features were disabled. Requests used 8192 context tokens, a 512-token generation cap, temperature 0, and a single loaded model.

## Protocol pilot

| Stage | Observed behavior | Inference HTTP time | Input / output tokens |
|---|---|---:|---:|
| Basic | Returned the requested single-word response | 6.12 s including model loading | 66 / 1 |
| Single tool and answer | Called `list_my_devices`, received PowerShell data, and returned `mac-1042` | 1.89 s over 2 calls | 836 / 30 |
| Dependent tool sequence | Used the ID from `list_my_devices` as `get_device_compliance` input and reported macOS 15.7.3 as overdue | 6.62 s over 3 calls | 1,472 / 140 |

Ollama reported a loaded-model size of approximately 4.20 GB after the pilot. macOS reported 16% system-wide memory free in the sample taken after the run. These are point-in-time measurements. Model size varies with context and runtime allocations.

## Agent evaluation

Reproduce the two runs with the [commands in the README](../README.md#tests-and-evaluation). [The scenario deck](../tests/scenarios/evaluation.json) covers two macOS troubleshooting paraphrases, FileVault, Windows compliance, access eligibility, self-service password reset, a denied lookup, escalation, and unavailable inventory. The evaluator examines observed selected tools, policy and execution statuses, retrieved article IDs, expected words or phrases, and the trusted evidence display. It records per-inference latencies and token counts. Phrase checks are a reproducible screen. Review the saved answers for misleading claims or missed remediation.

Assisted troubleshooting, application policy, and model-generated prose are evaluated together in the live run. SQLite idempotency, confirmation integrity and controlled untrusted content are covered by deterministic pytest cases. The live evaluator makes zero workflow writes and uses a temporary database.

The final scenario run passed **9 of 9** automated checks with zero workflow writes. The model chose the correct dependent steps for both Microsoft 365 paraphrases. The denial was enforced by the dispatcher. The unavailable endpoint was tried twice and the agent offered escalation. Earlier runs exposed a missing or misleading escalation instruction, a skipped password-reset lookup, and irrelevant retrieval results. The final implementation improved the tool guidance, narrowed knowledge search by platform, and added a trusted evidence note for compliance lookups.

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
