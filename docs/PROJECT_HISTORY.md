# Project history

This repository begins with an import of the existing working folder on 2026-12-28. It contained no Git metadata, branches or remotes. The stages below reconstruct development from the preserved files and observed runs. They are not backdated commits.

## From experiment to service

| Stage | Evidence and outcome |
| --- | --- |
| Design | The [agentic](Agentic_Architecture_v1.md) and [security](Security_Architecture_v1.md) specifications define roles, objective verification, owner independence and the attack scenarios. The [backend design](Backend_Architecture_v1_Final.md) selects FastAPI, PostgreSQL, a separate worker and polling. |
| Colab | [Prototype v5](Validated_Colab_Prototype_v5.ipynb) retains v3 provider diagnostics and v4 dependency-aware tool selection notes. V5 adds resumable model decisions and evidence export. Its title and run ID identify v5 despite the older Colab metadata name. |
| First backend | The implementation introduced owner-scoped APIs, an [initial migration](../alembic/versions/0001_initial.py), 20 application tables, task events, a durable queue and three managed roles. The [original console summary](local_test_results.txt) records 20 passes without a run manifest. |
| Reliability pass | The original 22-test baseline ran on SQLite and PostgreSQL. Extended coverage exercised simultaneous HTTP requests, three worker processes, forced worker death, proof replay, stale decisions and live Stop. |
| Activation | Both application containers were rebuilt. A fresh GPT-OSS-120B placement task completed on the first attempt in 27.11 seconds with 12 actions and three receipts. Both independent checks passed. See the [task and receipt evidence](IMPLEMENTATION_STATUS.md). |
| Private import | Removed embedded password fallbacks, generated test-only demo tokens at runtime, preserved the notebook and added a [synthetic sample](../examples/placement-demo.csv) generated directly from `demo_csv()`. No live database export was used. |

## Colab evidence

The [exported v5 summary](COLAB_V5_SUMMARY.md) for `dumroo-agent-network-experiment-v5`, dated 2026-12-28 05:51:13 UTC, matched the latest summary in the same export. It reports 18/18 agentic assertions, 15/15 security assertions, three blocked attacks, G1–G10 passing and live collaboration validated. These are the experiment's reported outcomes. The notebook has no saved cell outputs. The complete run archive, assertion-level traces and hash manifest were not independently verified during import. Seeded competence and initial histories are fictional.

## Bugs and safeguards

| Observation | Change and regression coverage |
| --- | --- |
| Concurrent first login and duplicate task submission could raise unique-key errors | Recover the winning account or task after rollback. Handle the event's implicit flush inside the protected transaction. |
| A claim locked the ready queue | Limit each locking select to one row. A second session must claim the next task before the first commits. |
| Expired decisions could act before reclaim | Reject expired leases even if the owner and version match. Reject an old generation even when its worker ID is reused. |
| Outstanding proofs could repeat enrollment or override suspension | Lock the agent, challenge and key, check pending state and reject revoked keys. Only one concurrent proof succeeds. |
| Registration silently ignored unexpected ownership and trust fields | Return HTTP 422 for unknown registration fields. Only the authenticated owner and evaluation process establish identity and scores. |
| A changed report could pass a previous comparison | Recheck the bound work, input, analyst, result digest and oracle differences under lock before scoring. |

See [backend regressions](../tests/test_backend.py) and [PostgreSQL regressions](../tests/test_postgres.py). The [testing guide](TESTING.md) separates historical evidence from fresh checks.

## Next milestones

1. Exercise production OIDC with a real issuer and isolate API and worker database privileges.
2. Implement independent developer certification and controlled trials before making new agents eligible.
3. Broaden live testing across datasets, agent combinations and provider failure modes. Validate durable storage recovery and remote connector controls before external execution.
4. Review the [UI/UX specification](AgentNetwork_UI_UX_Frontend_Spec_v1_Final.md) and its API gaps separately before implementing any frontend.
