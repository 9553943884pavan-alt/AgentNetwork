# Contributing to AgentNetwork

Use the [quick start](README.md) for local development and the [testing guide](docs/TESTING.md) for isolation. For UI or API changes, run the [frontend checks](frontend/README.md) and reconcile the pinned OpenAPI document.

## Before changing code

- Branch from the current `main`. Check `git status --short --branch` and preserve other work.
- Read the [architecture](docs/ARCHITECTURE.md) and affected route, worker step and tests together. Preserve the Coordinator → Analyst → independent Verifier flow.
- Keep tools allowlisted. Only the evaluation path may update reputation. Never trust a submitted owner ID, competence score, model verdict alone or unverified review.
- Use a new Alembic revision for schema changes. The bootstrap revision loads current ORM metadata, so check both a fresh installation and an upgrade from a previous database before changing models. Use disposable databases.

## Before opening a pull request

1. Add a regression test for each bug. Run SQLite for local logic and PostgreSQL for leases, locking, idempotency or concurrent scoring. Use the simulator unless a live call is necessary and authorized.
2. Update the affected contract and documentation. Record commands, database, mode, passes, failures, skips and evidence limits. Keep historical results distinguishable from new runs.
3. Stage individual paths. Inspect `git diff --cached --stat` and the staged content locally. Scan the staged files for secrets before committing. Never paste unredacted scanner output into an issue.
4. Exclude local environment files, tokens, private keys, uploaded data, database files, volumes, raw traces and notebook outputs. Only the deterministic synthetic sample belongs under `examples/`. Keep private Drive URLs out of the repository.
5. Describe the change, tests and any migration or rollback requirements. Push the branch normally and request review. Avoid history rewrites.

If a sensitive value appears in the index, unstage it and remove it from the proposed change. If it has already been shared, notify the maintainer privately and rotate the affected credential.
