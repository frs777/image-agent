# Project OS baseline — verification evidence

Date: 2026-12-06.
Evidence class: local repository/static and local test execution.
Target: `/home/frs/Projekty/image-agent`.

## Sources inspected

- `AGENTS.md`, `.agents/WORKFLOW.md`, `.agents/SYSTEM.json`, `.agents/STATE.md`, `.agents/CONTEXT.md`.
- `pyproject.toml`, `README.md`, `docs/specs/2026-11-22-image-agent-design.md`, `docs/specs/2026-11-22-image-agent-research-and-architecture.md`.
- `docs/plans/2026-11-22-image-agent-implementation-plan.md`, `progress.md`, `todo.md`.
- `.opencode/agents/image-agent.md`, `image-agent-delegator/README.md`, both plugin manifests, and selected source modules including `config.py`, `application.py`, `delegator.py`, `delegation.py`.
- Test configuration and live-integration opt-in guards in `tests/conftest.py` and integration tests.
- Source/module inventory and test/tool configuration inventory from the repository tree.

## Environment and command results

- Runtime metadata probe: Python 3.14.10, pytest 9.2.0, Pillow 13.0.0; exit 0.
- `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider` — exit 0; **288 passed, 12 skipped** in 5.15s.
- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m image_agent --help` — exit 0; CLI help rendered.
- Project OS `check --target /home/frs/Projekty/image-agent` after plan/request/finding/context records were updated — exit 0; `Project OS check: PASS`.

## Limits and unresolved items

- The 12 skipped tests are opt-in live Lemonade/model integration tests. They were not run in this setup task; no live runtime or model readiness is claimed.
- No application code, model files, global configuration, Lemonade/OpenCode settings or services were changed. No package/model was installed or downloaded. No process was started, stopped or restarted. No Git staging, commit, push or publication occurred.
- Candidate finding F-001 records the unresolved output-copy instruction discrepancy between the OpenCode subagent and user-facing documentation. It requires an owner decision; no behavior was changed.
- This evidence establishes the inspected local baseline and the listed local checks only. It does not establish live model, hosted, artifact or production acceptance.
