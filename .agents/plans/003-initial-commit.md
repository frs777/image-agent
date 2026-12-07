# Plan 003: Prepare the initial image-agent commit

## Baseline and scope

The repository is on `main`, has no commits and has no configured remote. All project files are untracked; the working diff is therefore empty. The user requested preparation and explicitly approved staging the exact path set below. This is a private-repository initial commit.

Outcome: stage the owner-approved initial source set and verify the resulting index. This plan does not authorize commit, push, publication or deployment.

## Implementation and interfaces

1. Inventory source, tests, documentation, agent instructions, plugin package, model assets and generated artifacts.
2. Verify current test suite and inspect ignore rules, secrets indicators, archive freshness and licensing metadata.
3. Reconcile stale Project OS context text and record the private-repository scope decision.
4. Stage only the exact approved paths:
   - `.gitignore`, `AGENTS.md`, `.agents/`, `.opencode/`
   - `README.md`, `docs/`, `image-agent-delegator/`, `image4.svg`
   - `models/realesrgan/` (README and both model weights)
   - `progress.md`, `pyproject.toml`, `src/`, `tests/`, `todo.md`
5. Verify the complete staged path list, staged diff summary and Git status.

## Decisions and revisions

- Controlling request: R-003 (przyhgotuj projekt do commitu).
- Private-repository scope confirmed by R-004.
- Exact staging scope and CONTEXT correction explicitly approved by R-005.
- The repository has no initial commit or remote; this is a full initial source import, not a normal incremental commit.
- Current test evidence: 294 passed, 12 skipped; the skipped tests require opt-in live Lemonade/model integration.
- Include both Real-ESRGAN model weights because they are required local backend assets and their SHA-256 values match the repository README. This decision is limited to the private repository; public redistribution terms remain unreviewed.
- Exclude the stale `image-agent-delegator.zip`; include the current source directory.
- `.agents/CONTEXT.md` now records F-001 as resolved and reflects the latest full-suite result.
- No commit, push, publication or deployment is authorized.

## Acceptance and next action

All gates are verified. Evidence: `.agents/evidence/2026-12-06-initial-commit-readiness.md`, `.agents/evidence/2026-12-06-private-staging-approval.md` and `.agents/evidence/2026-12-06-initial-staging-verification.md`. The approved 14 path arguments resulted in 98 staged files (11,432 insertions). The stale ZIP remains untracked. No commit, remote configuration, push, publication or deployment occurred. Next action: await separate explicit user authorization before creating the first commit.
