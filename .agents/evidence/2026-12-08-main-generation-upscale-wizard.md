# Evidence: upscale selection in the main generation wizard

Date: 2026-12-08
Target: Linux repository / Image Agent CLI

## Implemented behavior

- The no-argument interactive generation wizard now asks for an upscale factor directly after the model's generation parameters and before the prompt.
- Available choices are 0x (default), 2x, 3x, 4x, 8x, 16x and a custom factor.
- For 0x, the wizard skips processing validation and post-processing. The generated image is returned unchanged at its generated dimensions.
- For a positive factor, the wizard validates the local Real-ESRGAN plan before generation, then passes the exact output path returned by the completed generation to `ImageApplication.process_file`.
- The main generation wizard does not ask for a source path or output format. Output format remains the generator's native format.
- Dry-run validates and displays the selected scale but never runs generation post-processing.
- The standalone `-r` file wizard remains separate and continues to accept external source files.

## Regression coverage

- `test_interactive_generation_zero_x_keeps_generated_image_unscaled` verifies that 0x does not validate or call post-processing.
- `test_interactive_generation_positive_scale_uses_generated_output_without_source_prompt` verifies that positive scaling consumes the generated output path, requests the expected preset, and does not ask for a format or source path.
- Existing CLI wizard tests were updated to verify that the scale parameter appears before the prompt in Polish and English flows.

## Verification

Focused CLI regression suite:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src /tmp/image-agent-venv-core-r009-1549/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_cli.py tests/unit/test_cli_image_processing.py
```

Result: **57 passed**.

Full suite:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src /tmp/image-agent-venv-core-r009-1549/bin/python -m pytest -q -rs -p no:cacheprovider
```

Result: **352 passed, 14 skipped**. All skips are opt-in live Lemonade/Qwen integration tests.

Additional checks:
- Ruff `check src tests`: PASS.
- Ruff production security rules `check --select S src/image_agent`: PASS.
- Python AST parse for all source and test files: PASS.
- `git diff --check`: PASS.

No packages, models, persistent configuration, services, processes, remotes or deployments were changed.
