# CLI operation matrix — Linux acceptance

Date: 2026-12-07
Repository: `/home/frs/Projekty/image-agent`
Entry point: `python -m image_agent` / installed `image-agent` command; natural-language requests are interpreted by the configured Qwen model before adapter routing.

## Live CLI operation results

The live CLI run recorded in `.agents/evidence/2026-12-07-live-test-run.md` exercised the seven declared operations through the Python CLI:

| Operation | Live result |
|---|---|
| `generate` | SD-Turbo generated a PNG; SDXL-Turbo regression also generated a PNG. Follow-up F-002 live CLI regression proves both save exact 300×480 when requested. |
| `upscale` | Lemonade `RealESRGAN-x4plus-anime` generated a PNG at 1280×2048. |
| `resize` | PNG saved at 256×384. |
| `convert` | PNG converted to WEBP. |
| `palette` | PNG quantized to 48 colours. |
| `compress` | PNG reduced from 357,105 B to 89,699 B; 250 KiB limit met. |
| `inspect` | CLI inspected both generated PNGs and independently reported their format, mode and dimensions. |

The F-002 correction is separately covered by `.agents/evidence/2026-12-07-f002-dimensions-fixed.md`, which contains two live subprocess CLI tests (SD-Turbo and SDXL-Turbo) that both pass at exactly 300×480.

## Output safety and CLI regression

Focused command:

`PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -rs -p no:cacheprovider tests/unit/test_storage.py tests/unit/test_image_ops.py tests/unit/test_application_postprocess.py tests/unit/test_realesrgan_v3.py tests/integration/test_cli_e2e.py tests/integration/test_end_to_end.py`

Result: **63 passed**.

Coverage includes:

- `OutputWriter.write_new` refuses to overwrite an existing destination and preserves original bytes.
- `OutputWriter.copy_new` chooses a non-colliding numeric suffix and preserves source and existing destination bytes.
- Image processing and compression do not overwrite existing outputs.
- Local Real-ESRGAN v3 checkpoint inference succeeds at 2×, 3× and 4× and rejects invalid denoise values.
- CLI entrypoint, flags, JSON envelope, help and invalid parameter handling pass regression tests.

The full application suite after F-002/F-003 changes: **304 passed, 14 skipped**. The skips are opt-in live Lemonade/interpreter tests; the live interpreter suite (12 passed) and live generation model tests (2 passed) were run separately.

## Conclusion

The complete seven-operation CLI matrix has been exercised. Explicit output paths are non-overwriting; automatic paths use unique names. All live test artifacts were written to new paths. The matrix gate is verified for the current Linux/Lemonade environment; local Real-ESRGAN interactive wizard acceptance remains a separate plan gate because the desktop/TTY was unavailable.


## Revision-2 revalidation

- Current full suite after F-005 implementation: **334 passed, 14 skipped**.
- Ruff full source/tests and production security rules: **All checks passed**.
- The current suite includes dynamic memory preflight, model hard-limit and soft-cap advisory tests.
