# Evidence: single-pass upscaling and conditional CLI prompts

Date: 2026-12-07
Target: Linux repository and local Real-ESRGAN checkpoint

## Implemented behavior

- The upscale plan now contains one requested `outscale`; the application invokes Real-ESRGAN once per requested upscale.
- Real-ESRGAN still performs its native x4 reconstruction once, then resizes the resulting output to the requested final multiplier inside the same adapter invocation. Factors above 4x no longer chain multiple model inferences.
- The adapter accepts finite output scales greater than or equal to 1x. The host-memory preflight now includes an estimate for the requested final output buffer; CUDA preflight continues to check GPU headroom.
- In the interactive standalone-file wizard, scale selection happens first. For `0x`, output-format and source-file questions are skipped; the wizard still displays a summary and asks for final confirmation, then exits successfully without starting file processing or changing files. For positive AI scale or exact dimensions, the wizard asks for output format and then source file, displays the processing preview/summary and asks for final confirmation.

## Verification

Focused regression command:

```bash
PYTHONDONTWRITEBYTECODE=1 /tmp/image-agent-venv-core-r009-1549/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_application.py tests/unit/test_storage.py tests/unit/test_resources.py tests/unit/test_generation_adapter.py tests/unit/test_image_ops.py tests/unit/test_realesrgan_v3.py tests/unit/test_application_postprocess.py tests/unit/test_cli_image_processing.py
```

Result: **132 passed**.

Full suite:

```bash
PYTHONDONTWRITEBYTECODE=1 /tmp/image-agent-venv-core-r009-1549/bin/python -m pytest -q -rs -p no:cacheprovider
```

Result: **350 passed, 14 skipped**. Skips are opt-in live Lemonade/Qwen tests; no live service/model was started or changed.

The local Real-ESRGAN checkpoint tests exercised requested scales 2x, 3x, 4x, 8x and 16x. The application-level 5.5x checkpoint test passed and verified a 44x33 result from an 8x6 source. Mocked application tests assert exactly one upscaler call for 8x and 5.5x.

Additional checks:
- Ruff `check src tests`: PASS.
- Ruff production security rules `check --select S src/image_agent`: PASS.
- `pip check`: no broken requirements.
- CLI `--help`: exit 0.
- AST parsing of all Python files in `src` and `tests`: PASS.
- `git diff --check`: PASS.

No active/system Python packages, models, persistent configuration, services or processes were changed. No remote, push, publication or deployment was used.
