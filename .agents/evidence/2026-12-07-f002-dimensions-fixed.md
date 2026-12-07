# F-002 — exact generation dimensions verified

Date: 2026-12-07
Repository: `/home/frs/Projekty/image-agent`
Target: Linux; local Lemonade server; Python CLI → Qwen interpreter → Lemonade generation adapter.

## Reproduction and correction

The prior live run requested 300×480 but both SD-Turbo and SDXL-Turbo produced 320×512. A new focused unit test reproduced the defect before implementation: the adapter saved the backend's 320×512 bytes unchanged, so the assertion for 300×480 failed.

`GenerationAdapter` now normalizes decoded PNG bytes to the explicitly requested width and height using Pillow LANCZOS before the existing non-overwriting `OutputWriter` writes the output. It does not resample when dimensions already match, does not alter native dimensions when no size was requested, and preserves RGBA transparency. No new dependency was introduced.

## Verification

- `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider tests/unit/test_generation_adapter.py` — included in the full suite below; targeted adapter coverage now includes rounded backend dimensions, no explicit size and RGBA transparency.
- `IMAGE_AGENT_LIVE_TESTS=1 PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider tests/integration/test_lemonade_images.py -k live_cli_generation_returns_exact_requested_dimensions` — **2 passed** (SD-Turbo and SDXL-Turbo), 1 deselected. Each case starts the real `python -m image_agent` subprocess, uses Qwen interpretation, and checks both CLI JSON and the saved PNG bytes.
- Full suite: `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -rs -p no:cacheprovider` — **303 passed, 15 skipped**. Skips are opt-in live Lemonade/interpreter cases; the two new live CLI generation cases were run separately and passed.
- Project OS helper tests — **12 passed**.

## Live artifacts

Both CLI commands explicitly requested `--width 300 --height 480` and completed successfully:

- SD-Turbo: `/home/frs/Obrazy/lemonade/image-agent-f002-sd-turbo-20261207.png`; PNG 300×480, 158,606 bytes; SHA-256 `6f53b9e0fdc126ad44b6ffd965a033a67da5914257c1141bc7957746612eb151`.
- SDXL-Turbo: `/home/frs/Obrazy/lemonade/image-agent-f002-sdxl-turbo-20261207.png`; PNG 300×480, 155,414 bytes; SHA-256 `13692042e705e3a413ae7c985d0cbb5e4e34e5a05177186ac997b299d1d6c114`.

The CLI JSON for each run reported `status=completed`, the selected model ID and `details.width=300`, `details.height=480`; the `file` command independently confirmed PNG 300×480.

## Boundary

Only the two new test outputs above were written by the live verification, using previously nonexistent paths. No existing image was overwritten. No dependency/model was installed or downloaded, no service/configuration lifecycle action occurred, and no push/publication/deployment was performed.

## Resolution

F-002 is verified for the requested 300×480 contract on both SD-Turbo and SDXL-Turbo. The backend may still generate internally at a different supported size; the application now guarantees that the saved PNG matches explicit user dimensions.
