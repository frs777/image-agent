# F-005 — dynamic model and resource policy verified

Date: 2026-12-07
Repository: `/home/frs/Projekty/image-agent`
Plan: 005, contract revision 2
Owner request: R-008 (`zgoda na polityke`)

## Approved contract

- No fixed application-wide maximum width, height or total pixel count.
- Generation enforces only explicit hard constraints published by the selected model/backend.
- `soft_pixel_cap` is advisory: warn when exceeded, do not reject or silently clamp the requested size.
- Local image processing uses current host/container memory headroom; Real-ESRGAN also checks free CUDA memory.
- Metadata inspection must not decode all image pixels.
- Report allocation failures and do not silently reduce image dimensions.

## Implementation

- Added `image_agent.resources`: Linux `MemAvailable`, cgroup v1/v2 headroom, dynamic minimum-working-set checks, and actionable `ImageResourceError` translation for Python/PyTorch memory failures.
- Removed Pillow's fixed `MAX_IMAGE_PIXELS` threshold in favor of dynamic checks before pixel decoding. All Image Agent pixel-decoding paths now perform resource preflight; metadata inspection uses header metadata and `verify()` without `load()`.
- `GenerationAdapter` enforces explicit `image_constraints` (`max_width`, `max_height`, `max_pixels`) or corresponding direct model metadata keys. It does not interpret `soft_pixel_cap` as a hard cap.
- `GenerationAdapter` emits a `UserWarning` when requested pixels exceed model `soft_pixel_cap`; it keeps the requested dimensions unchanged. The advisory is also exposed by `generation_advisories()` for structured callers.
- Generation output normalization, Lemonade upscale input preparation, Pillow resize/convert/palette/compress and local Real-ESRGAN use live resource checks. Real-ESRGAN checks host memory and CUDA free memory when CUDA is active.
- PNG/JPEG/WEBP compression candidates are processed sequentially instead of retaining all encoded candidate buffers at once.
- Detailed policy: `docs/image-size-resource-policy.md`; acceptance scope: `docs/acceptance-scope-linux.md`.

## TDD evidence

The new regression tests were run before implementation and failed for the expected reasons:

- hard model constraints were not enforced;
- metadata inspection called `image.load()`;
- resource-error translation module did not yet exist.

After implementation, focused tests passed: **77 passed** (generation, image operations, Real-ESRGAN, resource handling and Lemonade upscale adapter). Additional advisory and resource tests were then added and included in the final full-suite result below.

## Final verification

- `ruff check src tests` — **All checks passed**.
- `ruff check --select S src/image_agent` — **All checks passed**.
- `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -rs -p no:cacheprovider` — **334 passed, 14 skipped**. Skips are opt-in live Lemonade generation/upscale and Qwen interpreter tests.
- Project OS helper suite — **12 passed**.
- `PYTHONPATH=src python3 -m image_agent --help` — passed.
- Wheel build: `python3 -B -m build --wheel --no-isolation --outdir /tmp/image-agent-dist-acceptance-20261207-f005-final3` — **success**; no package installation or build isolation.
- Wheel metadata — verified Python `<3.15,>=3.14` and base dependency `Pillow==13.0.0`.
- `.github/workflows/ci-linux.yml` — parsed successfully; required `jobs` structure present.
- Plugin parity recheck — all **6** source files matched the fresh archive byte-for-byte; archive SHA-256 `31cc4449eee34ea0d7f3f00dfd3e2512fe9c2d82d0e7f8a722359f86d496dd2e` (`/tmp/image-agent-delegator-f005.zip`). Existing untracked `image-agent-delegator.zip` was not modified.
- Live Lemonade model metadata was read without loading/switching models. SD-Turbo reports `soft_pixel_cap=525625`; SDXL-Base-1.0 and SDXL-Turbo report `soft_pixel_cap=1048576`. These are advisory metadata fields, not explicit hard limits.

## Boundaries and limitations

- No extreme-resolution live generation was run. Tests prove that a 20,000×20,000 request passes the application option builder when the model publishes no hard limit; they do not prove that a specific backend can generate that size.
- Live Qwen and generator integration tests were not forced because they would request different models and could change Lemonade's currently loaded model state. Existing F-002/F-003 live evidence was re-read; the corresponding code paths remain covered by the current full suite.
- The dynamic estimate is a minimum/working-set estimate, not a guarantee. A later allocation can still fail; Python/PyTorch allocation errors are reported. A kernel OOM kill can terminate the process before Python can report it.
- Clean-venv package installation remains pending separate approval. Hosted CI remains pending remote/PR approval. Interactive Real-ESRGAN TTY acceptance remains pending a real terminal.
- No dependency/model was installed or downloaded. No service/model was started, stopped, loaded or switched. No persistent user configuration was changed. No push, publication, release or deployment occurred.
