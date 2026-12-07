# Output-copy behavior implementation evidence

Date: 2026-12-06.
Evidence class: local implementation and automated verification.
Target: repository `/home/frs/Projekty/image-agent`.

## Owner decision

The user confirmed that an explicit output path outside the configured output directory must keep the requested primary file and create an additional copy in the configured output directory.

## Implementation

- `src/image_agent/storage.py`: `OutputWriter.copy_new` copies through a temporary file and atomic hard link, never replaces an existing destination, and selects `-2`, `-3`, etc. on collisions.
- `src/image_agent/application.py`: after a successful write operation, if the output path was explicit and resolves outside `AppConfig.output_dir`, the application creates the additional copy and returns its path in `details.additional_output_path`. The primary `output_path` remains unchanged.
- No second copy is made when the primary result is already within the configured output directory. Dry-run and inspect do not create copies.
- The configured directory remains `AppConfig.output_dir` (default `/home/frs/Obrazy/lemonade`, override `IMAGE_AGENT_OUTPUT_DIR`).

## Documentation alignment

Updated:
- `README.md`
- `docs/specs/2026-11-22-image-agent-design.md`
- `image-agent-delegator/README.md`
- `image-agent-delegator/skills/image-agent-delegation/SKILL.md`
- `.opencode/agents/image-agent.md`

The CLI owns the copy operation. Delegators/agents must not create another copy; they report the CLI-provided `details.additional_output_path`.

## Verification

Focused command:
```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider tests/unit/test_application.py tests/unit/test_storage.py
```
Result: exit 0, **31 passed**.

Full suite:
```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider
```
Result: exit 0, **294 passed, 12 skipped** in 5.68s. The 12 skipped tests are opt-in live Lemonade/model integration tests; they were not run.

CLI:
```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m image_agent --help
```
Result: exit 0.

The focused tests verify byte-identical copies, preservation of the primary file, non-overwriting collision suffixes, no copy for an output already inside the configured directory, and no files created by dry-run.

## Boundaries

No model was downloaded, removed or switched. No global, Lemonade or OpenCode configuration was changed. No service/process was started, stopped or restarted. No files were deleted. No Git staging, commit, push, deployment or publication was performed.

A Project OS check was attempted after the documentation updates and correctly rejected the stale F-001 evidence hashes. The finding proof must be refreshed through the finding helper before the final structural/readiness checks.
