# Resolved: output-path behavior aligned with owner decision

Date: 2026-12-06.
Evidence class: owner decision, implementation and automated verification.
Target: local repository source.

## Owner decision

The user confirmed: an explicit output path outside the configured output directory must preserve the primary output and create an additional copy in the configured output directory.

## Resolution

- Implemented the copy in the Python CLI, not as a second independent agent-side copy.
- The CLI preserves the original output path and returns the additional path in `details.additional_output_path`.
- Existing files are not overwritten; collisions use numeric suffixes.
- No duplicate is made if the primary result is already in the configured output directory.
- Dry-run creates no files.
- README, design specification, delegator README/skill and OpenCode agent instructions now describe the same behavior and explicitly prevent duplicate agent-side copying.

## Verification

See `.agents/evidence/2026-12-06-output-copy-behavior.md` for the focused/full test commands and observed results. Focused tests: 31 passed. Full suite: 294 passed, 12 opt-in live tests skipped. CLI help exited 0.

The initial Project OS check after changing source evidence detected stale hashes in this finding. The proof is being refreshed with the Project OS finding helper before final validation.
