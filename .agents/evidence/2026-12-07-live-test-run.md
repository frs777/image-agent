# Live test run — 2026-12-07

## Scope and boundaries

- Target: Linux, repository `/home/frs/Projekty/image-agent`.
- All real user-level image requests in this run were sent through the Python CLI and the configured Qwen interpreter before routing to adapters.
- No source code, project configuration, model files, package installation, service configuration, or Git history was changed.
- Generated test artifacts were written under `/home/frs/Obrazy/lemonade/` using new filenames; existing outputs were not overwritten.

## Automated tests

- `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -rs -p no:cacheprovider` — **294 passed, 12 skipped**. Skips are the opt-in Lemonade generation/upscale test and 11 live Qwen interpreter cases.
- `IMAGE_AGENT_LIVE_TESTS=1 PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -rs -p no:cacheprovider tests/integration/test_qwen_interpreter.py` — **10 passed, 1 failed** in 49.06 s. The failing tram prompt case expected exactly `An old red tram traveling through rainy Krakow at night`; Qwen returned `A old red tram running through a rainy Kraków night`. The operation was correctly `generate` and the prompt retained the same core meaning, but wording differed and included a grammar issue (`A old`). The current exact-string assertion failed.
- `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -rs -p no:cacheprovider tests/unit/test_realesrgan_v3.py tests/unit/test_delegator.py tests/integration/test_cli_e2e.py tests/integration/test_end_to_end.py` — **24 passed**. Includes local Real-ESRGAN v3 checkpoint inference tests at 2x, 3x and 4x, denoise validation, and no-overwrite behavior.
- Project OS candidate helper suite — **12 passed**.
- Project OS structural check — **PASS**.

## Live CLI flow and Lemonade

- Lemonade `/api/v1/health` and `/api/v1/models` responded HTTP 200. The catalog exposed the configured Qwen chat model, SD-Turbo, SDXL-Turbo, and Real-ESRGAN upscaling models.
- `image-agent --list-llm` returned 10 downloaded chat-capable models.
- CLI dry-run routed the natural-language bird request through Qwen to SD-Turbo with requested dimensions 300x480.
- SD-Turbo generation completed in 36.0 s. CLI reported requested generation parameters 300x480, but the actual PNG is **320x512**, 357,105 bytes.
- SDXL-Turbo generation completed in 55.1 s. The actual PNG is also **320x512**, 223,734 bytes.
- CLI `inspect` independently confirmed both files are PNG/RGB, 320x512.
- The 300x480 request therefore does not produce an exact 300x480 file on either tested backend. The aspect ratio is preserved; the effective output dimensions differ from the requested values.

## CLI processing operations

All following operations completed through the CLI and Qwen interpreter:

| Operation | Result |
|---|---|
| Resize | PNG 256x384, 171,573 bytes |
| Convert | WEBP 320x512, 27,030 bytes |
| Palette | PNG 320x512, 114,507 bytes |
| Compress | PNG 320x512, 89,699 bytes; original 357,105 bytes; 250 KiB limit met |
| AI upscale | Lemonade model `RealESRGAN-x4plus-anime`; PNG 1280x2048, 3,025,274 bytes |

## Static checks and limitations

- `ruff check --statistics src tests` — **47 findings**: I001=17, UP035=10, TRY004=5, BLE001=4, F401=4, RUF012=2, SIM102=1, SIM114=1, SIM103=1, PLW1510=1, F841=1. These are lint findings; not all are confirmed functional defects.
- Both plugin manifests under `image-agent-delegator/` parse as valid JSON.
- The local Real-ESRGAN v3 adapter was exercised by its actual checkpoint inference tests. Its interactive CLI file-processing wizard was not exercised: the available desktop capture reported `failed to create display`, and the terminal session could not be opened in this environment. No TTY was simulated.
- The live direct-adapter Lemonade integration test was not used as a substitute for CLI testing; real generation and upscale were exercised through the CLI instead.

## Generated artifacts

- `/home/frs/Obrazy/lemonade/image-agent-test-sd-turbo-20261207.png` — SHA-256 `43cbd2de9fe9ead0395934cba4b3a91e40fb3a9ce3dea6d96dbbb37387c1b147`
- `/home/frs/Obrazy/lemonade/image-agent-test-sdxl-turbo-20261207.png` — SHA-256 `9367080883283824e4725f71c1d5fb6ca2c7e70ceb880b67cc03ae0e29ccf774`
- `/home/frs/Obrazy/lemonade/image-agent-test-resize-20261207.png`
- `/home/frs/Obrazy/lemonade/image-agent-test-convert-20261207.webp`
- `/home/frs/Obrazy/lemonade/image-agent-test-palette-20261207.png`
- `/home/frs/Obrazy/lemonade/image-agent-test-compress-20261207.png`
- `/home/frs/Obrazy/lemonade/image-agent-test-upscale-20261207.png`

## Conclusion

The main CLI → Qwen → Lemonade generation path works for both SD-Turbo and SDXL-Turbo. CLI processing and Lemonade AI upscale also passed. Remaining verified issues/limitations are the effective-size mismatch for 300x480, one live interpreter prompt regression assertion failure, 47 Ruff findings, and the untested interactive local Real-ESRGAN CLI wizard due to unavailable display. No code fix has been made in this test run.
