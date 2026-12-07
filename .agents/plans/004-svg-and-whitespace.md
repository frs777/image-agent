# Plan 004: SVG compatibility and staged whitespace cleanup

## Baseline and scope

The initial private-repository file set is staged. A previous `git diff --cached --check` reported whitespace-only issues in `README.md`, `docs/specs/2026-11-22-image-agent-research-and-architecture.md`, `image4.svg` and `src/image_agent/normalization.py`.

The user asks whether the bundled Real-ESRGAN models support SVG and requests whitespace cleanup. Source inspection and a Pillow runtime probe confirm SVG is not supported as input; no rasterizer is present. The reported whitespace issues were corrected without changing non-whitespace content. This outcome does not add SVG support or change image-processing behavior.

## Implementation and interfaces

1. Inspect the Real-ESRGAN adapter, image input paths, dependencies and documentation for SVG parsing or rasterization.
2. Record whether SVG can be used as input by the current pipeline.
3. Remove trailing spaces and redundant blank lines at EOF in only the four reported files.
4. Pending: after separate explicit owner authorization, restage only the four files listed below and verify the cached whitespace check and Git status. Do not commit or push.

## Decisions and revisions

- Controlling request: R-006.
- Real-ESRGAN model weights are raster-image checkpoints; any SVG input would require a separate rasterization stage.
- Do not install dependencies, add SVG support, alter SVG drawing content, create a commit or push.
- `README.md` is also evidence for verified finding F-001, with original SHA-256 `5e43235480c80fa1c8e88600f16b8d90589d4a6f8da9e49232ec2470652e1f54`. Its whitespace-only cleanup changed those evidence bytes. On 2026-12-07 the owner approved preserving that exact original path/hash. The original bytes were recovered from the Git index and preserved at `.agents/evidence/finding-proof-snapshots/5e43235480c80fa1c8e88600f16b8d90589d4a6f8da9e49232ec2470652e1f54.bin`; the archive SHA-256 matches the approved digest. The helper-owned F-001 proof hash was not repinned. The Project OS structural check now passes.
- The whitespace-cleanup gate remains pending: the four working-tree edits have not been re-staged and `git diff --cached --check` has not yet been rerun. Restaging is not included in the current authorization. The four exact paths are `README.md`, `docs/specs/2026-11-22-image-agent-research-and-architecture.md`, `image4.svg` and `src/image_agent/normalization.py`.

## Acceptance and next action

The adjacent JSON contract owns acceptance. Evidence records the source-based SVG conclusion, whitespace-only working-tree cleanup and approved historical README proof snapshot. The remaining staged whitespace check is pending separate owner authorization. No commit or push is authorized.
