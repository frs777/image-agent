# Plan 004: SVG compatibility and staged whitespace cleanup

## Outcome

Completed on 2026-12-07. The current image-agent pipeline and Real-ESRGAN adapter do not accept SVG input: source paths are opened through Pillow and no SVG rasterization stage exists. A runtime probe returned `PIL.UnidentifiedImageError`, and `.svg` is not a registered Pillow extension. SVG must be rasterized externally to a supported raster format before processing. No SVG support or image-processing behavior was added or changed.

The reported whitespace defects were corrected in exactly four files: `README.md`, `docs/specs/2026-11-22-image-agent-research-and-architecture.md`, `image4.svg` and `src/image_agent/normalization.py`. The exact paths were re-staged after explicit owner approval; `git diff --cached --check` passed before commit. The work is committed in `19cc898` (`chore: prepare image-agent repository`) and `fea9a01` (`chore: clean snapshot whitespace checks`). Final `git show --format= --check HEAD` passed.

## Evidence preservation

`README.md` was proof for verified finding F-001 with original SHA-256 `5e43235480c80fa1c8e88600f16b8d90589d4a6f8da9e49232ec2470652e1f54`. After explicit owner approval, the original bytes were recovered from the Git index and preserved at `.agents/evidence/finding-proof-snapshots/5e43235480c80fa1c8e88600f16b8d90589d4a6f8da9e49232ec2470652e1f54.bin`; the archive digest matches exactly. The finding proof hash was not repinned. `.gitattributes` treats these byte-preserving `.bin` snapshots as binary.

## Scope and constraints

No dependencies, models, runtime configuration, SVG features, or application behavior were changed. No remote was configured and no push, publication, or deployment occurred. The intentionally excluded `image-agent-delegator.zip` remains untracked.

## Acceptance

All plan 004 gates are verified. See `.agents/evidence/2026-12-07-plan004-completion.md` and the adjacent JSON contract (revision 2).
