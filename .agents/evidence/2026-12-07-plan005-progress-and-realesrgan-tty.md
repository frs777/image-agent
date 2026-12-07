# Plan 005 progress and local Real-ESRGAN CLI TTY boundary

Date: 2026-12-07
Repository: `/home/frs/Projekty/image-agent`
Target: Linux; current source HEAD `60b93ed16bc9c8121ededd1f3f37b81634b8edfb`.

## Existing completed acceptance

The active plan's records and evidence already mark these five gates verified:

- exact generation-size contract (F-002): SD-Turbo and SDXL-Turbo saved exact 300x480 PNGs in live CLI subprocess tests;
- interpreter prompt quality (F-003): semantic contract, narrow `a old` normalization and 12 live Qwen tests passed in the recorded run;
- seven-operation CLI matrix;
- dynamic model discovery and capability routing;
- plugin source/package parity.

F-002 and F-003 were already implemented in the current Git history before this verification pass; no duplicate source edits were made.

## Fresh verification on current HEAD

- `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -rs -p no:cacheprovider` — **321 passed, 14 skipped** in 5.87 s. The skips are opt-in live Lemonade generation/upscale and live interpreter tests.
- `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -rs -p no:cacheprovider tests/unit/test_realesrgan_v3.py tests/unit/test_cli_image_processing.py tests/unit/test_application_postprocess.py` — **36 passed**. Local checkpoint inference tests cover 2x, 3x and 4x; CLI preset planning and application post-processing tests also passed. The 8x and 16x chained presets were not run as full local checkpoint inference in this pass.
- `ruff check src tests` — **All checks passed**.
- `ruff check --select S src/image_agent` — **All checks passed**.
- `python3 -B -m compileall -q src tests` — exit 0.
- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m image_agent --help` — exit 0 (`CLI_HELP_OK`). An initial invocation without `PYTHONPATH=src` failed with `No module named image_agent`; the documented source-tree invocation above passed.
- Wheel build: `PYTHONDONTWRITEBYTECODE=1 python3 -B -m build --wheel --no-isolation --outdir /tmp/image-agent-dist-acceptance-20261207` — success. No package installation or build isolation was run.
- Wheel metadata: `Requires-Python >=3.14,<3.15`; base dependency `Pillow==13.0.0`; optional extras declare pytest, Ruff, build and the Real-ESRGAN PyTorch/NumPy/OpenCV stack. Wheel SHA-256: `777513cc7a673f51da24dc51ab578898f03df3bbdef7239d3f5c1caaefcffcdf`.
- `.github/workflows/ci-linux.yml` parsed successfully; jobs `core` and `optional-realesrgan` were found.
- Project OS helper tests — **12 passed**; Project OS structural check — **PASS**.

The full suite's 14 live skips were not forced in this pass. The currently loaded Lemonade interpreter was `TranslatePsy-AfriSLM-0.8B-Q8_0-imat`, not the plan-qualified Qwen2.5 interpreter; no model was switched or loaded for this verification.

## Local Real-ESRGAN CLI acceptance boundary

The interactive file-processing wizard requires `sys.stdin.isatty()` and uses the real terminal for source selection and explicit confirmation. This execution shell has no TTY (`tty` reports `to nie jest terminal`), `DISPLAY` and `WAYLAND_DISPLAY` are unset, and X11 window enumeration is unavailable (`wmctrl is required`). A non-interactive invocation of:

`PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m image_agent -r 2x -f png`

exited with code 2 and the intended guard: `Source-file processing without a prompt requires an interactive terminal`.

No TTY was simulated and no interactive acceptance is claimed. The focused local Real-ESRGAN inference tests passed, but they do not replace the interactive CLI acceptance.

### Exact owner-run acceptance step

In a real Linux terminal, from the repository root, run:

```sh
PYTHONPATH=src python3 -m image_agent -r 2x -f png
```

At `Plik źródłowy:`, enter:

`/home/frs/Obrazy/lemonade/image-agent-test-sd-turbo-20261207.png`

Review the preview and confirm with `t`. The CLI chooses a collision-safe new output name under `/home/frs/Obrazy/lemonade`; it does not overwrite the source or an existing output. Record the reported output path, then verify the resulting file exists, is PNG and has dimensions 640x1024. This exact interactive step remains pending until executed in a real terminal.

## Remaining owner-controlled blockers

- F-005: owner decision required for maximum width, height and total pixel count before enforcing a shared resource budget.
- Linux dependency reproducibility: clean disposable-venv `pip install` remains pending separate explicit approval to install packages.
- Hosted CI: local workflow/YAML validation is complete; hosted GitHub Actions remains pending remote/PR authorization. No remote is configured and no push was performed.
- Local Real-ESRGAN CLI: manual TTY acceptance above remains pending; no fake TTY or isolated virtual desktop was substituted.

## Change and artifact boundary

No application source or persistent configuration was changed in this verification pass. The wheel build used the repository's ignored `build/` and `src/local_image_agent.egg-info/` working artifacts; they were left in place, not cleaned. Git tracked files remain unchanged; `image-agent-delegator.zip` remains the pre-existing untracked file and was not touched. No dependency/model was installed or downloaded. No persistent service or model lifecycle operation was performed, no pre-existing process was stopped or restarted, and no push, publication, deployment or release occurred.
