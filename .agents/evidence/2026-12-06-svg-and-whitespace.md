# SVG input capability and whitespace cleanup

Date: 2026-12-06
Repository: `/home/frs/Projekty/image-agent`
Plan: 004, contract revision 1

## SVG capability result

The bundled Real-ESRGAN checkpoints are raster-image models. The current application does not rasterize SVG before processing:

- `src/image_agent/adapters/realesrgan_v3.py` opens the source directly with `PIL.Image.open(source_path)`.
- `src/image_agent/image_ops.py` uses `PIL.Image.open` for inspect, resize, convert, palette and compression inputs.
- `pyproject.toml` declares Pillow as the only runtime dependency; no SVG parser/rasterizer is declared.
- Runtime probe against the repository's `image4.svg` returned `PIL.UnidentifiedImageError`; `.svg` is not present in Pillow's registered extensions.

Conclusion: SVG is not a supported input format for the current pipeline or Real-ESRGAN adapter. SVG must first be rasterized to PNG or another supported raster format by an external/explicitly added rasterization stage. No such stage was added in this task.

Verification command:
```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -B - <<'PY'
from pathlib import Path
from PIL import Image
try:
    with Image.open(Path("image4.svg")) as image:
        print(image.format, image.size)
except Exception as exc:
    print(type(exc).__name__, exc)
print(".svg" in Image.registered_extensions())
PY
```
Observed: `UnidentifiedImageError`; extension registration: `False`.

## Whitespace cleanup

Only the issues previously reported by `git diff --cached --check` were corrected:

- `README.md`: removed one extra blank line at EOF.
- `docs/specs/2026-11-22-image-agent-research-and-architecture.md`: removed trailing spaces from four lines.
- `image4.svg`: removed whitespace-only line contents; SVG elements and attributes were not changed.
- `src/image_agent/normalization.py`: removed one extra blank line at EOF.

The cleanup script only applied `rstrip()` to line endings, removed excess empty EOF lines and restored one final newline. A whitespace-insensitive diff confirmed no non-whitespace content changes in these four files.

**Pending proof-preservation gate:** `README.md` is also evidence for verified finding F-001. Its original evidence SHA-256 is `5e43235480c80fa1c8e88600f16b8d90589d4a6f8da9e49232ec2470652e1f54`. Project OS check now blocks because the whitespace-only README edit changes those proof bytes. The exact original bytes must be preserved through the maintenance snapshot/proof-review flow after owner approval. The other three files have no such finding-proof conflict. The four edits have not yet been re-staged.

No model, runtime dependency, application behavior, SVG artwork or configuration was changed.
