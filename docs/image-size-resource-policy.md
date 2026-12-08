# Image size and resource policy

Date: 2026-12-07
Decision: owner-approved request R-008 / plan 005 revision 2

## Policy

Image Agent has no fixed application-wide maximum width, height or total pixel count. Large requests are allowed when the selected backend and the resources available at execution time can support them.

### Generation

- Enforce only explicit hard constraints published by the selected model/backend (`image_constraints.max_width`, `max_height`, `max_pixels`, or the corresponding direct metadata keys).
- `recipe_options.soft_pixel_cap` is advisory. If a request exceeds it, report a warning; do not reject, clamp or silently resize the request.
- If no hard limit is published, pass the requested dimensions through to the backend. The backend may still reject the request or return a different size; the existing exact-output normalization remains in place when enough local memory is available.

### Local processing

- Before pixel decoding, estimate a minimum working set from the source and output dimensions and compare it with current host/container memory headroom.
- Host headroom is discovered from Linux `MemAvailable` and cgroup v1/v2 limits when available. Real-ESRGAN additionally checks free CUDA memory when running on a CUDA device.
- Estimates are minimum/working-set estimates, not promises of successful allocation. The actual cost depends on image mode, codec, backend, intermediate buffers and concurrent processes.
- Pillow's fixed `MAX_IMAGE_PIXELS` decompression-bomb threshold is disabled; the application uses the dynamic resource checks above before decoding instead.
- Metadata inspection reads dimensions/format/mode and verifies the container without loading all pixels.
- Memory allocation failures are converted into actionable errors. Requested dimensions are never silently reduced.
- Compression candidates are processed sequentially to avoid retaining all encoded alternatives simultaneously.

## Explicit limitations

- A resource estimate cannot guarantee that the OS will not reclaim memory or that another process will not consume it after the check. Runtime allocation failures are still handled and reported.
- A process terminated externally by the kernel's OOM killer cannot report a Python exception.
- Lemonade generation executes in its own server/backend process. Image Agent checks model-published hard limits and reports soft-cap advisories; the backend remains authoritative for actual inference capacity.
- No live test generated an extreme-resolution image during this implementation. Unit tests cover unbounded request pass-through, explicit model hard limits, soft-cap warnings, dynamic resource checks and allocation-failure reporting.

## Verification

See `.agents/evidence/2026-12-07-f005-dynamic-resource-policy.md` for test, lint, packaging and model-metadata evidence.
