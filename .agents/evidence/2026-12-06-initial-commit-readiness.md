# Initial commit readiness review

Date: 2026-12-06.
Target: local repository /home/frs/Projekty/image-agent.
Review mode: read-only Git/source inspection plus test execution. No staging or commit performed.

## Git baseline

Observed via OmniCommander Git status:
- Repository root: /home/frs/Projekty/image-agent.
- Branch: main.
- No existing commits (branch.oid initial).
- No configured remotes.
- Entire project content is currently untracked; there are no staged files.
- Ordinary git diff --stat is empty because Git has no tracked baseline yet.

## Inventory and hygiene

- Source package: src/image_agent/.
- Tests: unit, integration and image fixtures.
- Project docs: README.md, docs/specs/, docs/plans/, docs/reports/, progress.md, todo.md.
- Agent/project instructions: AGENTS.md, .opencode/agents/, .agents/.
- Delegator plugin source: image-agent-delegator/.
- Two Real-ESRGAN weight files are present, each 4,885,111 bytes. Their SHA-256 values match models/realesrgan/README.md:
  - general: 8dc7edb9ac80ccdc30c3a5dca6616509367f05fbc184ad95b731f05bece96292
  - WDN: 1641f8c4464b9f097c9fdda5589273713f67cf59f3d909e0bd688f0cee269dca
- image-agent-delegator.zip is stale: embedded README (3,193 bytes) and skill (9,318 bytes) differ from current source files (4,673 and 11,007 bytes). Archive mode is owner-only (0600). Do not stage this archive as-is; retain it untouched until the owner decides whether to regenerate it.
- .pytest_cache/, .ruff_cache/ and Python __pycache__/ trees are ignored by current .gitignore. No cache files appear in normal git status.
- .gitignore covers Python bytecode, virtual environments, build artifacts, pytest/ruff caches and common OS metadata.
- No LICENSE or NOTICE file was present in the inspected root/tree inventory. The model README names the upstream Real-ESRGAN source and release, but this review did not establish redistribution terms for the weight files.
- Credential-like text scan found only API-key variable/parameter references and dummy values in tests (test-secret, do-not-leak); no .env/secret/credential/token files were found. This is a pattern scan, not a formal secret scanner.

## Documentation consistency issue

.agents/CONTEXT.md still contains the pre-implementation statement that F-001 is a candidate discrepancy and says the owner decision is pending. This is stale: F-001 is now verified and Plan 002 implemented the CLI-owned secondary copy. The CONTEXT section should be reconciled before staging the Project OS records.

## Verification

Command:

    PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider

Result: exit 0; 294 passed, 12 skipped in 5.91s. The skipped tests are opt-in live Lemonade/model tests.

Project OS brief --json: integrity PASS, structure PASS, checkpoint CURRENT; execution idle; no unresolved requests.
Git status was read-only. No files were staged, committed, deleted, moved, or rewritten during this review. No remote was configured or contacted.

## Owner decisions still required

1. Confirm the exact first-commit scope, including whether the two 4.9 MB Real-ESRGAN weights should be versioned.
2. Decide whether to regenerate the stale image-agent-delegator.zip or leave it out of Git (recommended: leave it out until an intentional release artifact is produced).
3. Reconcile the stale Project OS CONTEXT paragraph and decide whether to add repository licensing/attribution files before a public release.
4. Explicitly approve the exact file selection before staging. Staging and committing have not been performed.