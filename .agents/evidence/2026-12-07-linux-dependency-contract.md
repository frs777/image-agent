# Linux dependency and packaging contract — verification

Date: 2026-12-07
Repository: `/home/frs/Projekty/image-agent`
Target: Linux, Python 3.14.10.

## Dependency inventory

- Base runtime dependency remains only `Pillow==13.0.0`.
- Local Real-ESRGAN v3 imports PyTorch, NumPy and OpenCV only inside its runtime loader; the base CLI can import without any of those optional modules.
- Added optional extra `realesrgan` with constraints `torch>=2.15,<3`, `numpy>=2.5,<3`, `opencv-python-headless>=5.1,<6`.
- The local missing-dependency error now names all three packages.
- README documents Linux/Python 3.14 installation, base/test/Real-ESRGAN extras, the fact that Lemonade/model weights are separate, GPU-specific PyTorch selection and the Arch `python-opencv` alternative.

## Existing environment inventory (read-only)

- Python: 3.14.10
- Pillow: 13.0.0
- PyTorch: 2.15.0
- NumPy: 2.5.5
- OpenCV runtime: 5.1.0, supplied by Arch package `python-opencv 5.1.0-4` (not a pip distribution in this environment).
- `torch.cuda.is_available()` returned false. This does not disable Lemonade's separate Vulkan backend; it means local PyTorch Real-ESRGAN uses the CPU path in this environment.

## Verification

- New dependency-contract tests — **3 passed**:
  - base dependencies remain separate from optional Real-ESRGAN dependencies;
  - base `image_agent.cli` imports in an isolated subprocess while imports of `torch`, `numpy` and `cv2` are blocked;
  - missing optional runtime produces an actionable error naming all dependencies.
- Wheel build: `python3 -m build --wheel --no-isolation --outdir /tmp/image-agent-dist` — **success**; no package installation or build isolation was used.
- Built wheel metadata confirms:
  - `Requires-Python: >=3.14,<3.15`
  - base `Requires-Dist: Pillow==13.0.0`
  - extra `test`: `pytest==9.2.0`
  - extra `realesrgan`: torch, numpy and opencv-python-headless constraints as declared in `pyproject.toml`.
- Wheel SHA-256: `d70b1fe18a24f10a9a5ea1f526d6c195a7374de7d0f4285691c8ae7a30029d85` (`/tmp/image-agent-dist/local_image_agent-0.1.0-py3-none-any.whl`).
- Full application suite: **307 passed, 14 skipped**; Project OS helper suite: **12 passed**; Project OS check: PASS.

## Authorization boundary and remaining proof

At the time this initial dependency-contract evidence was recorded, no package, venv, model, driver or system dependency had been installed or removed, and the clean-venv `pip install` flow was still awaiting separate approval. The owner later approved R-009; the resulting clean-venv installation and verification are recorded in the subsequent **R-009 clean-venv acceptance** section and `.agents/evidence/2026-12-07-clean-venv-installation.md`. No package was installed in the user's active/system Python environment.


## R-009 clean-venv acceptance

A clean Python 3.14.10 venv was created at `/tmp/image-agent-venv-core-r009-1549`. Installed base plus `[test,lint,build]`, then CPU-only PyTorch 2.15.0+cpu from the official CPU wheel index, then `[realesrgan]`. The extra accepted the CPU build under its declared `torch>=2.15,<3` constraint. `pip check` reported no broken requirements. Full suite **334 passed, 14 skipped**; Real-ESRGAN/CLI focused suite **37 passed**; Ruff, production security checks, compileall, CLI help and wheel build passed. Exact commands and the failed default CUDA-wheel attempt are documented in `.agents/evidence/2026-12-07-clean-venv-installation.md`.

A separate attempt to install all extras in one command selected PyTorch's CUDA 13 dependency stack and failed with `Errno 28` on the 7.6-GB `/tmp` filesystem. The partial venv was preserved, not deleted. The successful CPU-only path is now documented in README and the optional Real-ESRGAN CI job.

## Revision-2 revalidation

- Rebuilt the wheel after F-005 changes with `python3 -B -m build --wheel --no-isolation --outdir /tmp/image-agent-dist-acceptance-20261207-f005-final3` — **success**.
- Inspected the new wheel metadata: `Requires-Python: <3.15,>=3.14` and base dependency `Requires-Dist: Pillow==13.0.0` remain correct.
- No installation or build isolation was used.
