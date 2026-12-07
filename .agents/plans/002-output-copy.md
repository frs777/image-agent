# Plan 002: Copy explicit external outputs into the configured output directory

## Baseline and scope

The OpenCode subagent already described a second copy for explicit output paths outside the default directory, but the Python application did not enforce it. The owner confirmed the intended behavior: preserve the requested output and create an additional copy in the configured output directory.

Outcome: every completed write operation with an explicit output path outside `IMAGE_AGENT_OUTPUT_DIR` creates a byte-identical, non-overwriting secondary copy. The primary output path remains unchanged; the secondary path is reported in `details.additional_output_path`. If the primary output is already inside the configured directory, no second copy is created. Dry-run remains side-effect free.

Scope: Python CLI application and output storage, unit tests, README/design documentation, delegator skill and OpenCode agent instructions. No model/runtime/configuration changes, no process/service actions, no installation, no file deletion, no staging or commit.

## Implementation and interfaces

1. Added `OutputWriter.copy_new`: temporary-file copy plus atomic no-overwrite link, with numeric suffixes on collisions.
2. Applied it after successful CLI write operations only when the output path was explicit and outside the configured output directory.
3. Preserved the primary `output_path`; exposed the copy path in `details.additional_output_path`.
4. Kept dry-run and inspect read-only; avoided a second copy when the primary result is already in the configured output directory.
5. Aligned README, design spec, delegator README/skill and OpenCode agent instructions. The CLI owns copying; agents do not create duplicate copies.
6. Verified focused tests, the full suite, CLI help and Project OS structural validation.

## Decisions and revisions

- Controlling request: R-002 (`dodatkową kopię pliku do katalogu wynikowego`).
- The configured output directory is `AppConfig.output_dir`, defaulting to `/home/frs/Obrazy/lemonade` and overridable by `IMAGE_AGENT_OUTPUT_DIR`.
- Existing files are never overwritten. Collision naming uses `-2`, `-3`, etc.
- F-001 is resolved and verified by implementing this behavior in the CLI and aligning the relevant instructions/documentation.
- No commit, push, deployment, publication, global configuration change, or runtime service action was performed.

## Acceptance and next action

All gates are verified. Evidence: `.agents/evidence/2026-12-06-output-copy-behavior.md`. The full suite reported 294 passed and 12 skipped (opt-in live Lemonade/model tests); CLI help exited 0; Project OS check passed. Close this plan through the Project OS completion helper.
