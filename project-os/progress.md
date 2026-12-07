# Progress ledger — finding snapshot

- Source baseline: installed `engineering-project-os` helper v2.3.0.
- Installed helper SHA-256: `31df2a4d1344d874af84f7a28747e4adc5461f1ca834d451af8882891705ec44`.
- Candidate code: `scripts/project_os.py`; plugin assets copied unchanged to `assets/`.
- Approved design: dedicated `finding snapshot` operation; exact registry-bound review; preserve original proof bytes in content-addressed archive; atomic registry update and validation.
- TDD RED: five initial integration tests failed because `finding snapshot` was not an available subcommand. After fixture correction, the failure was specifically argparse's invalid choice `snapshot`.
- TDD GREEN: initial implementation passed 5 tests; expanded negative, idempotency, corruption, collision and rollback coverage; 12 tests passed.
- Additional regression: a tampered non-content-addressed historical path initially passed; added a failing test, enforced the exact content-addressed path, then verified it passed.
- Final candidate suite: `PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -q -p no:cacheprovider` → **12 passed**.
- CLI smoke: `finding --help` and `finding snapshot --help` → `CLI_OK`.
- Approved target operation: recovered staged-index `README.md` bytes to `project-os/original-README.md`; SHA-256 matched the exact previously approved value `5e43235480c80fa1c8e88600f16b8d90589d4a6f8da9e49232ec2470652e1f54`.
- Dry-run showed exactly two writes: create `.agents/evidence/finding-proof-snapshots/<sha256>.bin`; update `.agents/findings/findings.json`.
- Applied the approved F-001 / README.md snapshot. Archive SHA-256 equals the approved original SHA-256. The live `README.md` was not changed by this operation.
- Target structural check: `Project OS check: PASS`.
- Repeated target operation: `already_preserved: true`, no writes.
- Installed plugin helper re-hash remained unchanged.
- Git staging/index was not changed; no commit, remote, push, install, update, publish or deploy.
- Existing project-level checkpoint remains stale: `brief` reports `Checkpoint Execution state must match the plan registry: running`. The active plan is 004; no `.agents/STATE.md` or plan-registry update was made because it is outside this candidate workspace.
- Final review: self-review of the candidate diff and tests; no Critical or Important defects found. A separate reviewer agent was not dispatched.
