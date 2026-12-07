# Image Agent — Linux acceptance scope

Last updated: 2026-12-07

## Current product scope

The current product is an image-only local agent. The Python CLI is the primary entry point; OpenCode/plugin delegation is an optional client of the same application layer. The accepted runtime is Linux with Python 3.14.x and a separately managed Lemonade Server.

The complete image-only capability set includes:

1. `generate` through Lemonade Images API;
2. `upscale` through the Lemonade API adapter and the separate local Real-ESRGAN v3 adapter;
3. `resize`, `convert`, `palette`, `compress` and `inspect` through local Pillow processing;
4. dynamic discovery of downloaded chat, image and upscaling models;
5. explicit independent selection of interpreter (`--llm`) and execution model (`--model`);
6. dry-run, structured JSON, collision-safe output paths and no-overwrite guarantees;
7. the `image-agent-delegator` plugin source and protocol-v1 wrapper;
8. Linux installation/dependency documentation, tests, static checks and CI.

## Verified in this run

- SD-Turbo primary generation at requested 300×480: saved PNG is exactly 300×480.
- SDXL-Turbo regression generation at requested 300×480: saved PNG is exactly 300×480.
- Interpreter Qwen2.5: full live suite passed; the known `a old` article error is narrowly normalized in generated prompts.
- All seven CLI operations exercised through the Python CLI.
- Local Real-ESRGAN checkpoint inference tests at 2×, 3× and 4×; Lemonade AI upscale live CLI test.
- Dynamic model discovery, independent model selection, unknown-model errors and plugin delegator dry-run.
- Ruff, production-source security rules, application tests and Project OS checks.
- Fresh plugin archive byte-matches all six source files.

Evidence records are in `.agents/evidence/` and the current acceptance plan is `.agents/plans/005-complete-linux-image-agent.md`.

## Remaining acceptance blockers / owner decisions

- **F-005 resource policy (owner-approved R-008):** implemented and covered by tests. No fixed application-wide image dimension/pixel cap. Generation enforces only explicit hard model/backend constraints; `soft_pixel_cap` remains advisory. Local processing checks a minimum working-set estimate against live host/container memory; Real-ESRGAN also checks free CUDA memory. Metadata inspection avoids full pixel decoding. Pillow's fixed decompression-bomb pixel threshold is disabled in favor of these dynamic resource checks. Memory exhaustion is reported; requested dimensions are never silently reduced. Details: `docs/image-size-resource-policy.md`.
- **Clean installation:** base and optional dependency metadata, wheel build and install instructions are verified. A clean venv install has not been run because package installation requires separate approval.
- **Local Real-ESRGAN interactive wizard:** actual checkpoint inference is tested, but the interactive `-r -f` TTY flow could not be exercised in the available desktop environment. Do not simulate a TTY.
- **SDXL-Base-1.0:** catalog routing works, but live generation was not attempted because its 6.46 GB model exceeded the available memory headroom at the time.
- **Interpreter model quality:** F-004 is confirmed. Qwen2.5 is the only currently live-qualified interpreter; other chat-labelled models are selectable but not semantically equivalent. Qwen2-0.5B historical testing had one missing-path failure and needs retest if it remains a target.
- **Hosted CI:** Linux workflow is defined and statically validated, but no remote is configured and no push/PR was authorized, so GitHub-hosted execution has not occurred.
- **Plugin host installation:** source/package parity is verified; installation/update in ChatGPT/Codex requires separate approval.
- **Public release/licensing:** no public publication, release or distribution is authorized by this scope.

## Future / explicitly not part of current image-only completion

- Audio/music/SFX, TTS, ASR/transcription, video and 3D: TODO section 5 already marks these as future modalities requiring a separate decision and their own contracts/adapters/tests.
- GUI: CLI remains the primary interface. A future GUI may only be a second client of the existing application layer; it is not an acceptance requirement now.
- SVG input: currently unsupported; rasterize to PNG before processing. Native SVG support is an optional extension, not a current image-operation requirement.
- Lemonade registry search and automatic model download: not required for local operation. Any download/install always needs explicit user approval.
- Public marketplace/plugin release and remote deployment: separate owner decisions.

## TODO interpretation

Open TODO items are not all blockers for the current image-only scope. Items explicitly under future modal extensions, GUI, registry search/download and public distribution are deferred. Core image operations, CLI contracts, model discovery/selection, Linux dependencies, plugin source, security and acceptance evidence remain in plan 005. The model-qualification matrix is deliberately evidence-driven; an unqualified model is not silently treated as supported merely because Lemonade reports a `chat` or `image` label.


Documentation note: `README.md` still contains the older F-005 wording. It is also a protected evidence input for F-001; this implementation did not rewrite it or refresh that finding's evidence snapshot. The current F-005 policy is documented in `docs/image-size-resource-policy.md` and this acceptance scope. A README update should be paired with an explicit F-001 evidence/snapshot review.
