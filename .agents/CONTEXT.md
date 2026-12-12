# Current project context

Updated: 2026-12-08. Repository: `image-agent`.

## Authority and source precedence

- `AGENTS.md` is the repository-level operational and permission boundary. Its bounded authorization for image-generation tests does not authorize software/model installation or download, deletion, configuration changes, service/process restarts or stops, code changes, commits, publication or deployment; those require separate explicit approval.
- `.agents/WORKFLOW.md` governs Project OS intake, evidence, checkpoint and closure procedures. Current user instructions and `AGENTS.md` take precedence over managed workflow text.
- `docs/specs/2026-11-22-image-agent-design.md` records approved product and architecture decisions. `README.md` documents the current user-facing CLI. `pyproject.toml` is the packaging and pytest configuration source. Current source and tests determine implemented behavior.
- `docs/specs/2026-11-22-image-agent-research-and-architecture.md`, `docs/plans/2026-11-22-image-agent-implementation-plan.md`, `progress.md` and `todo.md` contain research, historical implementation notes and backlog. Their historical results must not be presented as current live verification without rerunning the relevant check.
- `.opencode/agents/image-agent.md` is a project-local OpenCode subagent definition. `image-agent-delegator/` is a separate skills-only plugin source package; its presence in this repository does not establish that it is installed or connected in a host.
- F-001 (output-copy behavior) is resolved and verified: when an explicit output path is outside the configured output directory, the CLI preserves the primary output and creates a byte-identical secondary copy in the configured output directory. The CLI owns this behavior; agents must not create duplicate copies. No secondary copy is made during `--dry-run` or when the primary output is already inside the configured output directory. Existing files are not overwritten; collisions use numeric suffixes. Evidence: `.agents/evidence/2026-12-06-output-copy-behavior.md`.

## Verified stack and packaging

- Python requirement: `>=3.14,<3.15`.
- Build backend: setuptools, requirement `setuptools>=68`.
- Declared runtime dependency: `Pillow==13.0.0`.
- Optional test dependency: `pytest==9.2.0`.
- Observed local runtime on 2026-12-06: Python 3.14.10, pytest 9.2.0 and Pillow 13.0.0; these match the declared project constraints.
- Console entry point: `image-agent = image_agent.cli:main`.
- Package layout: `src/image_agent`; prompt Markdown is package data.
- The local Real-ESRGAN v3 backend uses already-available PyTorch, NumPy and OpenCV in addition to Pillow; these are not declared as install-time project dependencies and are not installed automatically by the project.
- `pyproject.toml` configures pytest test discovery under `tests` and the `integration` marker. No separate CI workflow, lockfile, requirements file, tox/ruff/mypy configuration or standalone pytest.ini was found in the inspected repository tree.

## Architecture and runtime responsibilities

- `cli.py`: human-facing command-line interface, natural-language positional request, JSON output, dry-run, interactive generation/file wizards and PL/EN messages.
- `application.py`: application orchestration, interpretation, capability routing, operation execution and structured result construction.
- `interpreter.py`, `intent.py`, `normalization.py`: Lemonade chat-backed intent interpretation followed by Python schema validation and deterministic normalization of explicit paths, units and format aliases.
- `catalog.py`, `models.py`, `router.py`: dynamic Lemonade model catalog and capability-based model selection; a catalog label alone is not proof of an executable capability.
- `lemonade.py` and `adapters/generation.py`, `adapters/upscale.py`: HTTP client and Lemonade generation/upscale adapters.
- `image_ops.py`, `storage.py`, `adapters/realesrgan_v3.py`: local image inspection, resize, conversion, palette/compression operations, output writing and local Real-ESRGAN v3 inference.
- `delegator.py`, `delegation.py`: request/response wrapper around the CLI. It invokes the CLI without a shell, defaults to dry-run, validates a versioned JSON envelope (protocol v1) and does not retry automatically.
- The OpenCode subagent delegates to this Python CLI. The separate `image-agent-delegator` plugin package documents the wrapper and the supported interactive path. The documented combined post-processing path is Real-ESRGAN upscale plus format conversion; do not imply arbitrary multi-operation chains are supported.
- Supported operation set: `generate`, `upscale`, `resize`, `convert`, `palette`, `compress`, `inspect`. CLI `-r` uses local Real-ESRGAN v3; interpreter-routed upscale uses the Lemonade adapter. These are distinct backends.
- Local Real-ESRGAN v3 processes each requested upscale factor with one model inference call. The model's native x4 reconstruction is resized to the requested final multiplier inside that same adapter call; factors above 4x do not chain model passes. In the interactive standalone-file wizard, scale is selected first: `0x` skips format/source prompts but still displays a summary and asks for final confirmation before exiting without file changes; positive scale asks for output format then source file and retains preview/summary plus confirmation. In the main interactive generation wizard, scale is selected with generation parameters: `0x` skips post-processing; positive scale automatically processes the generated output path without format/source prompts. Evidence: `.agents/evidence/2026-12-07-single-pass-upscale-and-zero-x-flow.md` (R-011) and `.agents/evidence/2026-12-08-main-generation-upscale-wizard.md` (R-012/F-007).

## Runtime configuration

- Default Lemonade API base: `http://127.0.0.1:13305`; override: `IMAGE_AGENT_LEMONADE_URL`.
- Default interpreter model in source: `Qwen2.5-1.5B-Instruct-GGUF-Q6_K`. Optional user-local TOML file: `~/.config/image-agent/configure`, section `[interpreter]`, key `model`. Per-run `--llm` overrides the interpreter model without writing configuration.
- Default output directory: `/home/frs/Obrazy/lemonade`; override: `IMAGE_AGENT_OUTPUT_DIR`. Explicit user output paths take priority in the CLI. Existing outputs are not overwritten; automatic names use a free numeric suffix on collision.
- Timeouts: `IMAGE_AGENT_CONNECT_TIMEOUT` (default 5 seconds) and `IMAGE_AGENT_READ_TIMEOUT` (default 120 seconds). Optional API credential variable: `LEMONADE_API_KEY`; never record its value.
- The project does not automatically install packages, download models, start/restart/stop Lemonade, or change global OpenCode/Lemonade configuration.

## Verified commands

Executed on 2026-12-06 from the repository root:

- `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider` — exit 0; **294 passed, 12 skipped** in 5.91s on the latest pre-staging verification. The skipped live integration tests are opt-in and were not run.
- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m image_agent --help` — exit 0; CLI help rendered.
- Project OS `check --target /home/frs/Projekty/image-agent` — exit 0; `Project OS check: PASS` after the current plan/request records were added.
- The first `brief --json` inspection reported `integrity: FAIL` solely because the initialized STATE had no unique helper receipt (`checkpoint: STALE`). Plan 001 completion wrote the receipt; subsequent `checkpoint --check --json` reported `CURRENT`, `brief --json` reported `integrity: PASS`, and ordinary Project OS `check` reported `PASS`.

- Executed on 2026-12-08 from the repository root in the existing disposable CPU-only venv: focused CLI regression suite `tests/unit/test_cli.py tests/unit/test_cli_image_processing.py` — **57 passed**; full non-live suite — **352 passed, 14 skipped** (opt-in Lemonade/Qwen integration tests). Ruff `check src tests`, production security `check --select S src/image_agent`, AST parse and `git diff --check` all passed. Evidence: `.agents/evidence/2026-12-08-main-generation-upscale-wizard.md`.

## Operational boundaries and verification limits

- Preserve user work, existing files and other agents' changes. Do not stage or commit, push, publish or deploy without explicit approval.
- No package/model installation or download, no service/process stop or restart, no global configuration changes and no destructive Git operations without separate explicit approval.
- Preserve source images and never overwrite existing output files without explicit approval.
- Live Lemonade/model tests require `IMAGE_AGENT_LIVE_TESTS=1`; they contact the local runtime and are not part of the default test run. Do not infer live model readiness from unit tests or historical progress notes.
- Structural Project OS validation does not prove live runtime, model, artifact or production acceptance.
