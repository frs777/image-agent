# Image Agent — Complete Linux Acceptance Plan

## Baseline and scope

- Source commit: `55a62fa` (`test: record live image-agent acceptance results`).
- Target platform: Linux only; Windows and macOS are out of scope.
- Goal: complete the Image Agent's already-declared capabilities, with the Python CLI as the sole user-facing execution entry point and the local Qwen interpreter routing requests to supported adapters.
- Primary live generator: SD-Turbo at 300×480. SDXL-Turbo is a required regression backend because it has previously generated successfully.
- Existing confirmed defects: F-002 (both generators return 320×512 for a 300×480 request) and F-003 (one live Qwen prompt assertion failed and output contained the grammar defect `A old`).
- Preserve user and other-agent work. Never overwrite user files or the existing untracked `image-agent-delegator.zip`.

## Global constraints

- Follow `AGENTS.md` and `.agents/WORKFLOW.md`; route all real image commands through the Python CLI and configured Qwen interpreter.
- Use TDD for behavioral changes. Run focused tests after each change and the complete suite before closure.
- No package/model installation or download, service/process start/stop/restart, configuration changes, destructive Git operation, push, publication, deployment or release without separate explicit approval.
- Local commits are authorized after each independently verified logical deliverable; commit only this plan's own changes.
- Report limitations honestly. Do not weaken tests merely to obtain a green result.

## Implementation sequence

### Task 1 — Exact generated dimensions (F-002)

**Status:** verified. Evidence: `.agents/evidence/2026-12-07-f002-dimensions-fixed.md`; both live CLI backends passed exact 300×480 regression.

**Files:** `tests/unit/test_generation_adapter.py`, `src/image_agent/adapters/generation.py`, and live CLI integration coverage under `tests/integration/`.

- Add a failing adapter test where Lemonade returns a valid PNG whose dimensions differ from requested width/height; assert the saved file and `ImageResult` use the exact requested dimensions.
- Add a no-size-request test proving the backend's native dimensions are preserved.
- Implement deterministic Pillow LANCZOS normalization only when both dimensions were explicitly requested and the returned image size differs. Preserve PNG output, transparency and the non-overwriting `OutputWriter` behavior.
- Add live CLI regression cases for SD-Turbo and SDXL-Turbo at 300×480. Verify file bytes, PNG format and actual dimensions after completion.

### Task 2 — Interpreter prompt contract (F-003)

**Status:** verified. Evidence: `.agents/evidence/2026-12-07-f003-interpreter-prompt-fixed.md`; 12 live interpreter tests passed and the tram case passed three consecutive runs. The model still emits `A old`; a narrow normalizer corrects this known article error in the returned generate intent.

**Files:** `src/image_agent/prompts/intent_system.md`, `tests/integration/test_qwen_interpreter.py`, and focused interpreter unit tests if required.

- Replace the brittle exact-sentence assertion with checks for the operation and required semantic content: old, red, tram, rainy, Krakow/Kraków and night.
- Do not accept malformed English such as `A old`; improve the system prompt with explicit grammatical-English translation rules and a small-grammar example without forcing a single synonym or sentence order.
- Add deterministic unit tests for the prompt contract and semantic assertion helper. Run the live case repeatedly and record every result; if the small local model remains inconsistent, report the limitation instead of masking it.
- Preserve all existing path-literal, operation allowlist, schema-validation and prompt-injection safeguards.

### Task 3 — CLI operation acceptance

**Status:** verified. Evidence: `.agents/evidence/2026-12-07-cli-operation-matrix.md`, `.agents/evidence/2026-12-07-single-pass-upscale-and-zero-x-flow.md` and `.agents/evidence/2026-12-08-main-generation-upscale-wizard.md`; all seven operations exercised through the CLI. The current focused CLI regression suite passed 57 tests; the full suite passed 352 tests with 14 opt-in live tests skipped.

**Files:** existing CLI/application/adapters and their unit/integration tests; `.agents/evidence/`.

- Verify generate, upscale, resize, convert, palette, compress and inspect through `python -m image_agent`, with Qwen interpretation for natural-language requests.
- Verify exact output format/dimensions, output paths, output-directory secondary-copy rules, numeric collision suffixes, dry-run no-write behavior and no-overwrite guarantees.
- In the interactive standalone-file wizard, choose scaling first; for `0x`, skip output-format and source-file prompts but still display a summary and request final confirmation before exiting without file changes. For positive scaling or exact dimensions, ask for format before source path, then show the preview/summary and request final confirmation.
- In the main interactive generation wizard, ask for the scale as part of the generation parameters. `0x` skips post-processing; positive scale uses the just-generated image as its implicit source and must not ask for a source path or output format. Keep the standalone `-r` external-file workflow separate.
- Require exactly one Real-ESRGAN inference call for each requested factor, including factors above 4x. Verify real local checkpoint output at 8x and 16x and application-level 5.5x output dimensions.
- Keep Lemonade AI upscale and local Real-ESRGAN v3 as distinct adapters; test each separately.

### Task 4 — Model discovery and capability routing

**Status:** discovery/routing verified. Evidence: `.agents/evidence/2026-12-07-model-capability-independence.md`. F-004 remains confirmed: Lemonade `chat` capability does not guarantee semantic quality; Qwen3-0.6B and Bonsai changed the requested scene. SDXL-Base was route-tested only, not loaded for generation due current memory headroom.

**Files:** `src/image_agent/catalog.py`, `models.py`, `router.py`, `config.py`, and relevant tests/docs as evidence requires.

- Inventory the live Lemonade catalog and distinguish downloaded, available and capability-labelled models.
- Verify interpreter selection and image-generator selection independently; exercise an alternate downloaded chat model and all currently supported downloaded image generators where compatible.
- In the interactive generation CLI, query the live Lemonade catalog, show downloaded `chat`-capable LLMs and prompt for the interpreter; default to the configured model only when it is in the list, otherwise default to the first available model. Keep `--llm` as an explicit prompt bypass and do not prompt in non-interactive/JSON flows. Clearly distinguish API chat capability from semantic qualification (F-004).
- Ensure unavailable or incompatible models fail with a clear selection/error result and do not silently substitute a different capability.
- Do not download models or change persistent model/configuration state.

### Task 5 — Linux dependency and installation contract

**Status:** verified in a clean Python 3.14 venv. Base, test, lint, build and Real-ESRGAN extras installed successfully with CPU PyTorch 2.15.0+cpu; `pip check` clean, full suite 334 passed/14 opt-in live tests skipped and focused Real-ESRGAN/CLI suite 37 passed. Evidence: `.agents/evidence/2026-12-07-clean-venv-installation.md` and `.agents/evidence/2026-12-07-linux-dependency-contract.md`. The default CUDA PyTorch installation exceeded the 7.6-GB `/tmp` filesystem; the CPU wheel path is documented.

**Files:** `pyproject.toml`, `README.md`, and installation documentation.

- Separate base CLI dependencies from optional local Real-ESRGAN dependencies (PyTorch, NumPy, OpenCV) using appropriate extras or documented optional installation groups.
- Define the supported Python/Linux environment and a clean-environment verification procedure.
- Do not install dependencies in the user's active/system environment. The owner-approved disposable `/tmp` venv is the only installation target for R-009.

### Task 6 — Code quality and security

**Status:** F-005 dynamic resource policy implemented and verified. Evidence: `.agents/evidence/2026-12-07-f005-dynamic-resource-policy.md`; no fixed application-wide dimension/pixel cap, explicit model hard limits, soft-cap warnings, live memory checks and allocation-failure reporting.

**Files:** only files implicated by Ruff findings or concrete security/test gaps; corresponding tests.

- Review all existing Ruff findings individually. Fix genuine issues; do not make blanket edits or suppress rules without evidence and rationale.
- Test explicit path validation, output collision handling, symlink/parent-path behavior where applicable, prompt injection, invalid interpreter output, malformed image responses and API failure handling.
- Require the full non-live test suite and focused live acceptance to pass; retain intentional opt-in live tests rather than disabling them.

### Task 7 — Plugin source and package parity

**Status:** source/package parity verified. Evidence: `.agents/evidence/2026-12-07-plugin-package-parity.md`; fresh six-file archive matches source byte-for-byte and live delegator dry-run protocol passes. Existing untracked ZIP remains untouched; host installation/update is not authorized.

**Files:** `image-agent-delegator/`, plugin manifests, packaging script/docs, and a new generated artifact path if required.

- Validate all manifests and skill references against the current CLI/delegator contract.
- Build a fresh package from current source to a new path; compare the exact source inventory and archive contents. Do not modify or delete the existing untracked `image-agent-delegator.zip`.
- Verify delegation invokes the CLI without shell expansion, uses the documented JSON envelope, defaults to dry-run and surfaces errors without retrying destructive operations.
- Actual host installation/update remains outside scope without separate approval.

### Task 8 — Documentation and Linux CI

**Status:** README, acceptance scope and workflow updated for F-005 and CPU-only PyTorch; YAML and equivalent local core/Real-ESRGAN checks validated. Hosted CI execution remains pending because no remote is configured and R-009 does not authorize remote/PR activity. Evidence: `.agents/evidence/2026-12-07-linux-docs-and-ci.md` and `.agents/evidence/2026-12-07-clean-venv-installation.md`.

**Files:** `README.md`, relevant docs/specs, and a new Linux CI workflow under `.github/workflows/`.

- Document Linux-only prerequisites, CLI usage, model capabilities, output dimension guarantees, optional Real-ESRGAN setup, all operations, failure modes and reproducible test commands.
- Add a Linux CI workflow for build/metadata validation, Ruff and non-live tests; do not require a local Lemonade service or download models in CI.
- Keep public licensing/release decisions separate; this plan does not authorize public publication.

### Task 9 — Local Real-ESRGAN CLI acceptance and final audit

**Files:** existing CLI/tests and `.agents/evidence/`.

- Verify the local Real-ESRGAN command path and presets 2×, 3×, 4×, 8× and 16× where the bundled weights and current runtime support them.
- Use the actual interactive terminal path if required; never simulate a TTY. If the host cannot provide a desktop/TTY, document the exact owner-run acceptance command and leave the gate pending.
- Run all automated tests, live CLI acceptance, Ruff, build/metadata checks, package parity and Project OS checks. Record exact commands, outputs and artifact hashes.

## Decisions and revisions

- **Contract revision 4 (R-010, 2026-12-07):** add an interactive, live-catalog LLM interpreter selection step to the generation CLI. The interpreter and image-generation model remain independent; explicit `--llm` and non-interactive/JSON operation do not prompt. Existing proof files were re-hashed and retained evidence was rebound to revision 4.
- **R-011 (2026-12-07, same outcome):** refine the existing CLI operation acceptance gate without changing the plan outcome or gate condition. The standalone file wizard now resolves scale before asking for format/source; `0x` skips both questions but still displays a summary and asks for final confirmation before exiting without file changes. Positive scale asks for format then source and retains preview/summary plus confirmation. Every requested upscale factor is handled by one Real-ESRGAN inference call. Evidence is appended to the existing revision-4 CLI gate.
- **R-012 (2026-12-08, same outcome):** add the scale choice to the main interactive generation parameters. `0x` leaves the generated image unchanged; a positive factor sends the generated output path directly to local Real-ESRGAN, with no format/source prompt. The standalone `-r` external-file workflow remains separate. Focused CLI regression tests: 57 passed; full suite: 352 passed, 14 opt-in live tests skipped. Evidence is appended to the existing revision-4 CLI gate; no plan outcome or acceptance condition changed.

- Exact output dimensions are the contract when the user explicitly supplies width and height; the backend may generate at a supported size internally, but the saved PNG must match the requested dimensions.
- Live prompt acceptance is semantic and grammatical, not exact synonym/word-order equality. Required entities and scene attributes remain mandatory.
- Platform support is Linux only.
- No fixed application-wide image dimension/pixel cap. Model/backend hard constraints are authoritative; soft caps are advisory. Resource constraints for local operations are dynamic and must be reported accurately.
- R-009 authorizes package installation only inside the disposable `/tmp/image-agent-venv-core-r009-1549` environment. No installation in the user's active/system environment, model download, persistent configuration change, service lifecycle action, remote operation, publication or deployment is included.
- **Contract revision 3 (R-009, 2026-12-07):** the dependency gate now requires verified installation of base and optional extras in a disposable Python 3.14 venv while keeping the user's active/system Python untouched. Evidence hashes were revalidated for revision 3. The owner reserved the interactive Real-ESRGAN TTY test for after agent work; hosted CI still requires separate remote/PR authorization.
- Plugin host installation and public license/release decisions require separate owner authorization.

## Acceptance and next action

The adjacent JSON contract owns the ten acceptance gates. Eight gates are verified: exact generation dimensions, interpreter prompt quality, seven-operation CLI matrix (including main generation upscale selection R-012), model capability routing, clean-venv dependency reproducibility, F-005 dynamic resource policy, plugin source/package parity and interactive LLM selection (R-010). Two gates remain pending: hosted CI execution (requires separate remote/PR authorization) and the owner's interactive Real-ESRGAN TTY acceptance. The user explicitly reserved the latter to perform after agent work is complete; the exact command and expected output are recorded in `.agents/evidence/2026-12-07-plan005-progress-and-realesrgan-tty.md`. Next action: owner runs the documented TTY test in a real terminal and reports the result; do not simulate it. Hosted CI remains blocked until separately authorized. No commit, push, publication or deployment was performed.
