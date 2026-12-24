# RTVS2 AI Context Package

This directory contains a source-grounded, portable reference for future development and review work in RTVS2.

## Documents and reading order

1. [RTVS2_CONTEXT.md](RTVS2_CONTEXT.md) - architecture, workflows, configuration, database, GUI, browser lifecycle, build history and developer playbooks.
2. [RTVS2_TEST_CATALOG.md](RTVS2_TEST_CATALOG.md) - test functions, markers, internal logical case IDs, coverage and page-object public API inventory.
3. [RTVS2_TECHNICAL_DEBT.md](RTVS2_TECHNICAL_DEBT.md) - prioritized evidence-backed defects, risks and remediation suggestions.
4. [RTVS2_MANIFEST.json](RTVS2_MANIFEST.json) - machine-readable inventory and selected contracts.

## Authority and use

- Audited branch: `bug-fixes`
- Audited commit: `a5e54661bc43cbb6b39e8cb23f178b60951cec82`
- Audit date: 2026-12-22
- Baseline worktree status: tracked files clean; one pre-existing untracked `AGENTS.md`.
- The context package is documentation, not a replacement for source inspection. For current behavior, inspect the referenced source at the branch/commit in use.
- `AGENTS.md` is the project working-agreement source read for this audit. It was untracked at audit time and was not changed.

## Investigation limitations

This was a static audit. No test suite, live Cozeva account, production workflow, packaged executable, GitHub release record or external service was run/validated. Customer configuration files, `.misc` material, local SQLite data, screenshots, reports, browser profiles, credentials and MFA data were deliberately excluded to protect restricted data. Some test IDs are dynamic and several unannotated page methods do not define reliable return contracts. These limitations are called out in the detailed documents.

No application source or existing configuration was modified. The five context-package files are new audit deliverables and remain uncommitted. The pre-existing untracked `AGENTS.md` was preserved.

## Maintaining this package

There is no repository generator for these documents. To refresh them, repeat a source-first static audit on the target branch, update all source references/counts/contracts, reconcile tests against marker/package configuration, regenerate the JSON from verified findings, and rerun JSON/path/reference validation. Do not copy customer or runtime data into the package. Update the audited commit/date and worktree notes whenever refreshing it.

Because the workflow, source and generated context can diverge, treat these documents as a checked-in snapshot only after a maintainer reviews and commits them.
