# Linux documentation, TODO classification and CI workflow

Date: 2026-12-07
Repository: `/home/frs/Projekty/image-agent`

## Documentation updates

- README now documents Linux/Python 3.14 base install, optional Real-ESRGAN dependencies, developer extras, CLI/model selection, exact 300×480 live generation behavior, model qualification limits, SVG input limitation, F-005 image-memory limitation, test commands and CI layout.
- `docs/model-qualification-linux.md` separates Lemonade API capability labels from actual interpreter quality and records the tested LLM/generator/upscaler matrix.
- `docs/acceptance-scope-linux.md` classifies current image-only acceptance, remaining blockers/owner decisions and future modalities/GUI/SVG/registry/publication work.
- `todo.md` records the 2026-12-07 live results, marks verified CLI/catalog/backend items and explicitly identifies future modality work as out of current image-only scope.

## CI workflow

Added `.github/workflows/ci-linux.yml` with two Ubuntu 24.04 jobs:

1. Core: Python 3.14, `[test,lint,build]` extras, Ruff, production security rules, CLI help, non-live application tests, Project OS tests/check and wheel build.
2. Optional Real-ESRGAN: `[test,realesrgan]` extras and local checkpoint/application integration tests.

The workflow YAML parsed successfully with the available YAML parser. `actionlint` was not installed and was not installed for this task. No live Lemonade service or model download is required by CI.

## Local equivalent verification

- Base suite with `torch`, `numpy` and `cv2` imports blocked: **317 passed, 18 skipped**. This confirms the base test suite does not require the optional Real-ESRGAN runtime; the four local inference cases skip cleanly.
- Full suite with the optional runtime present: **321 passed, 14 skipped**.
- Optional local Real-ESRGAN + application integration tests: **16 passed**.
- Ruff full source/tests: **All checks passed**.
- Production Ruff security rules: **All checks passed**.
- `compileall`, CLI `--help`, wheel build and Project OS structural check: passed.
- Project OS helper tests: **12 passed**.

## Execution boundary

The workflow was not run on GitHub because the repository has no configured remote and no push/PR was authorized. The YAML and equivalent commands were validated locally; hosted CI execution remains pending. No package was installed in the user's environment, no model was downloaded, no service was restarted, and no release/publication occurred.


## Revision-2 documentation revalidation

- Added `docs/image-size-resource-policy.md` with the approved F-005 contract and updated `docs/acceptance-scope-linux.md`.
- Re-parsed `.github/workflows/ci-linux.yml`; YAML and its `jobs` structure remain valid.
- `README.md` retains its older F-005 paragraph because it is a protected evidence input for F-001. It was not rewritten or had its snapshot refreshed as part of this F-005 change; the current policy is documented in the new policy document and acceptance scope.
