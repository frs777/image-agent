# Quality and security audit — Linux

Date: 2026-12-07
Repository: `/home/frs/Projekty/image-agent`

## Automated verification

- Full application suite: **321 passed, 14 skipped**. The 14 skips are opt-in live Lemonade/interpreter cases; live interpreter and live generator tests were run separately earlier in this session.
- Project OS helper suite: **12 passed**.
- `ruff check src tests` — **All checks passed**.
- `ruff check --select S src/image_agent` — **All checks passed** for production source security rules.
- Project OS structural check — **PASS**.
- Focused interpreter/delegator/storage-security tests — **34 passed**.

Ruff preserves three byte-anchored F-001 proof files without formatting-only changes: `src/image_agent/application.py` (`I001`, `UP035`), `tests/unit/test_application.py` (`I001`, `F401`) and `tests/unit/test_storage.py` (`I001`, `F401`). The per-file ignores are documented in `pyproject.toml`; original file hashes were restored and Project OS check passes. The four CLI `BLE001` broad catches are intentionally retained at user-facing CLI boundaries to serialize errors; each has a local rationale comment and does not silently swallow exceptions.

## Security controls reviewed

- `OutputWriter.write_new` creates destinations exclusively via a temporary file and hard link; existing files and symlink destinations are not replaced. New tests prove existing bytes and symlink targets remain unchanged.
- `OutputWriter.copy_new` uses collision-safe names; prior tests verify the original source and existing destination remain intact.
- The plugin delegator constructs a fixed argument list, invokes the current Python executable with `shell=False`, inserts `--` before arbitrary user text, and validates the JSON response/request ID.
- The intent interpreter validates JSON/schema and supported operation values, checks explicit paths against the user's request, rejects unsupported operations and arbitrary command fields, and does not execute model-produced shell commands.
- Real-ESRGAN checkpoint loading uses `torch.load(..., weights_only=True)` and validates checkpoint structure.
- Base CLI import was separately tested with `torch`, `numpy` and `cv2` imports blocked.

No Bandit, Semgrep or pip-audit executable was present. No security scanner or package was installed. This report therefore records Ruff's production security rules plus source review and targeted tests, not a third-party SAST/SCA scan.

## Confirmed remaining resource-safety issue — F-005

Image dimensions have no explicit upper bound:

- `ImageIntent` accepts any positive integer width/height.
- `image_ops._validate_dimensions` checks positivity/type only.
- `GenerationAdapter` resizes the decoded PNG to any explicit requested dimensions.
- `ImageInspector.inspect` calls `image.load()` even though it only returns metadata.
- Processing and local Real-ESRGAN paths load image pixels without an application-level pixel budget.

Pillow has its own decompression-bomb warning/error thresholds, but the application does not define a consistent image pixel/dimension budget and does not convert the warning threshold into a hard application-level limit. Large or malicious inputs/requests can therefore consume excessive memory or cause process termination. This is recorded as F-005 and remains unresolved pending an owner decision on the maximum supported dimensions/pixel count and behavior for larger inputs.

## Conclusion

The existing path/output/prompt-injection controls and static checks pass. The quality/security gate remains pending because F-005 requires an explicit resource-limit policy before the application can claim bounded image-memory behavior. No code change was made to impose an arbitrary maximum without owner direction.
