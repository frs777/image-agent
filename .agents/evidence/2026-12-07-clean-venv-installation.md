# Clean Linux virtual-environment installation — R-009

Date: 2026-12-07
Repository: `/home/frs/Projekty/image-agent`
Python: 3.14.10
Owner approval: R-009 (`masz zgode test przeprowadzimy jak zakonczysz`)

## Clean environment and successful installation

A new disposable environment was created at `/tmp/image-agent-venv-core-r009-1549` (separate from the user's active Python environment).

Commands:

```bash
python3.14 -m venv /tmp/image-agent-venv-core-r009-1549
/tmp/image-agent-venv-core-r009-1549/bin/python -m pip install -e '.[test,lint,build]'
/tmp/image-agent-venv-core-r009-1549/bin/python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch>=2.15,<3'
/tmp/image-agent-venv-core-r009-1549/bin/python -m pip install -e '.[realesrgan]'
/tmp/image-agent-venv-core-r009-1549/bin/python -m pip check
```

The CPU PyTorch variant was selected because this host has no CUDA device (`torch.cuda.is_available() == False`). The project extra's declared `torch>=2.15,<3` constraint accepts `2.15.0+cpu`; NumPy and OpenCV were installed through the project extra. After preinstalling CPU PyTorch, the complete one-command resolver check `pip install -e '.[test,lint,build,realesrgan]'` also completed successfully. `pip check` reported: `No broken requirements found.`

Installed versions:

- Python 3.14.10
- local-image-agent 0.1.0 (editable)
- Pillow 13.0.0
- pytest 9.2.0
- Ruff 0.17.6
- build 1.6.1
- PyTorch 2.15.0+cpu (CUDA unavailable)
- NumPy 2.5.5
- OpenCV 5.1.0

## Verification in the clean venv

- `python -m pip check` — **PASS**, no broken requirements.
- `python -m image_agent --help` — **PASS**.
- `python -m ruff check src tests` — **PASS**.
- `python -m ruff check --select S src/image_agent` — **PASS**.
- `python -m compileall -q src tests` — **PASS**.
- `python -m pytest -q -rs -p no:cacheprovider` — **334 passed, 14 skipped**. Skips are opt-in live Lemonade/Qwen tests; they were not run.
- `python -m pytest -q -rs -p no:cacheprovider tests/unit/test_realesrgan_v3.py tests/unit/test_cli_image_processing.py tests/unit/test_application_postprocess.py` — **37 passed** including local checkpoint inference.
- `python -m build --wheel --no-isolation --outdir /tmp/image-agent-dist-r009` — **PASS**.

## Failed default CUDA-wheel installation attempt (reported, not hidden)

A separate disposable venv at `/tmp/image-agent-venv-clean-r009-1548` attempted the one-command install `pip install -e '.[test,lint,build,realesrgan]'`. On this Linux host, the default PyPI PyTorch wheel selected CUDA 13 runtime packages including CUDA toolkit, cuDNN, cuBLAS and related libraries. Installation ended with `[Errno 28] No space left on device` on the 7.6-GB `/tmp` filesystem. The attempt had partially populated the venv before failure.

The partial venv was **not deleted or cleaned**, and the existing pip cache was not purged. The successful CPU-only installation above proves the project extras and local Real-ESRGAN CPU inference without downloading the CUDA stack. At the final check, `/tmp` had approximately 406 MB free (95% used); avoid further large downloads/builds until the owner reviews temporary storage. The incomplete path is preserved at `/tmp/image-agent-venv-clean-r009-1548`.

## Boundaries

- No packages were installed into the user's active/system Python environment.
- No model weights were downloaded; tests used the repository's existing local checkpoint files.
- No Lemonade service or model was started, stopped, loaded or switched.
- No files, caches, virtual environments or packages were removed.
- The owner's interactive Real-ESRGAN TTY acceptance was deliberately not run; the user will perform it after agent work is complete.
- Hosted GitHub Actions remains unverified because no remote is configured and R-009 does not authorize remote configuration, push, PR or hosted CI trigger.
