# AI assistance and live model record

## Engineering assistance

This is a summary of observable work. Private prompts, credentials, raw provider messages and internal reasoning are excluded.

| Stage | Assistance | Evidence and limits |
| --- | --- | --- |
| Experiment | The preserved Colab prototype defines the synthetic scenarios, provider checks and resumable workflow. | [Reported v5 results](COLAB_V5_SUMMARY.md). Complete authorship and individual assertion logs were unavailable. |
| Backend validation | Codex inspected FastAPI, the queue and evaluation path, reproduced concurrency and security failures, applied fixes and added regression tests. | [History](PROJECT_HISTORY.md) and [test evidence](TESTING.md). No original Git timeline was present. |
| Live activation | Codex rebuilt the two application containers, ran a live smoke task and checked the stored actions, original CSV, verdict and receipts. | [Activation record](IMPLEMENTATION_STATUS.md). The task used fictional seed agents and demo authentication. |
| Repository import | Codex used the authenticated GitHub CLI, reviewed the notebook and matching summaries, removed password fallbacks, generated the example CSV and reran SQLite tests. | Local credentials, live services and PostgreSQL records remained outside the import. No frontend changes. |

## What the runtime model did

In `LIVE_GROQ`, the [provider](../agentnetwork/provider.py) requests a JSON choice from the currently available tools. The [worker](../agentnetwork/worker.py) validates the response and performs the operation. The model has no direct database, scoring or shell access. The [trust policy](../agentnetwork/trust.py) and independent numeric checks determine what can count.

The recorded GPT-OSS-120B task used 3 Coordinator, 4 Analyst and 5 Verifier actions. It recorded 3,343 prompt and 2,337 completion tokens across the accepted actions. Two HTTP 429s led to deferred retries. These counts describe that task only.

`SIMULATOR` picks a permitted tool deterministically. Its outcomes support repeatable tests of controller behavior. They provide no independent evidence of model quality, production authentication or resistance to coordinated abuse.
