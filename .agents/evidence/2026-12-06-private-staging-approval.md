# Private initial-commit scope and staging approval

Date: 2026-12-06
Repository: `/home/frs/Projekty/image-agent`
Plan: 003, contract revision 1

## Owner decisions

- The initial commit is for a private repository.
- Both Real-ESRGAN model weights are included because they are required local backend assets. Their SHA-256 values were previously verified against `models/realesrgan/README.md`.
- The stale `image-agent-delegator.zip` is excluded; current plugin source under `image-agent-delegator/` is included.
- The owner explicitly approved staging this exact set and correcting the stale Project OS context entry.

## Approved staging paths

```text
.gitignore
AGENTS.md
.agents/
.opencode/
README.md
docs/
image-agent-delegator/
image4.svg
models/realesrgan/
progress.md
pyproject.toml
src/
tests/
todo.md
```

## Explicit exclusions

- `image-agent-delegator.zip` (stale generated archive)
- Ignored Python bytecode and cache directories, including `__pycache__/`, `.pytest_cache/` and `.ruff_cache/`
- Git metadata under `.git/`

## Context reconciliation

Updated `.agents/CONTEXT.md`:
- F-001 now records the verified CLI-owned secondary-output-copy behavior.
- The latest full-suite evidence is recorded as 294 passed and 12 skipped (opt-in live tests).

## Authorization boundary

This approval authorizes staging only the exact paths listed above. It does not authorize creating a commit, configuring a remote, pushing, publishing or deploying. No files outside the approved context/plan/request/evidence records and the Git index are to be changed as part of this step.

## Verification to follow

After staging, inspect Git status, the complete staged path list and staged diff statistics. Report any mismatch without committing.
