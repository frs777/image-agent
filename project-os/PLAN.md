# finding snapshot — implementation plan

**Goal:** Add a narrowly scoped `finding snapshot` command that preserves an already-changed finding evidence file from a separately supplied, hash-verified original source, then updates only the helper-owned historical proof metadata.

**Architecture:** Extend the existing single-file Project OS helper. Reuse its path-safety, proof-validation, transaction, rollback and structural-check primitives. The command will require an explicit review JSON bound to the exact findings-registry digest and the approved evidence path/hash map; it will never repin the historical proof to current bytes.

**Tech Stack:** Python 3.14 standard library; pytest already available in the host environment. No dependencies or installations.

**Spec:** Prior approved design in this conversation: dedicated `finding snapshot` operation; source SHA-256 must equal the existing finding proof; exact review must bind the current registry and approved evidence path/hash; archive under `.agents/evidence/finding-proof-snapshots/<sha256>.bin`; update `evidence_snapshots`; reject stale inputs, unsafe paths, symlinks, collisions and partial writes; validate the resulting Project OS state.

## Global Constraints
- Work only under `/home/frs/Projekty/image-agent/project-os` for candidate code, tests and review artefacts.
- Do not modify the installed plugin, other repository files, Git index or existing staged/untracked work.
- Preserve the existing `project_os_finding_proof` owner namespace and all historical proof hashes.
- No dependency installation, configuration changes, commits, pushes, releases or deployment.
- No writes to the target repository until the exact previously approved README proof snapshot is ready for its separately approved application.

## Review Focus
- Source path traversal, absolute paths and symlink components must be rejected.
- Review JSON must be exact, duplicate-key-free and bound to the current registry digest.
- The source bytes must match the existing proof digest; current evidence bytes may differ.
- Existing content-addressed archives must be byte-identical; collisions must fail without writes.
- Transaction failure or post-write validation failure must roll back both archive and registry changes.

---

### Task 1: Implement the finding snapshot transaction

**Files:**
- Modify: `project_os.py`
- Create: `tests/test_finding_snapshot.py`

**Interface:**
- CLI: `finding snapshot --target PATH --id ID --evidence REPO_PATH --source REPO_PATH --review REPO_PATH [--dry-run]`
- Review JSON schema: `schema_version`, `registry_sha256`, `finding_id`, `evidence_path`, `source_path`, `source_sha256`, `snapshot_evidence`.
- `snapshot_evidence` must equal exactly `{evidence_path: source_sha256}`.
- Archive path: `.agents/evidence/finding-proof-snapshots/<hex-sha256>.bin`.
- Proof entry: existing schema `{path, source_release, registry_sha256, review_sha256}`.

- [x] Write integration tests against a temporary initialized Project OS and verify original archive bytes, proof metadata, unchanged live evidence and checker result.
- [x] Run tests RED: the new CLI subcommand was absent.
- [x] Add source/review validation and an atomic transaction using existing helper primitives.
- [x] Add negative tests for stale registry review, source digest mismatch, incomplete/duplicate review, traversal/symlink paths, archive collision/corruption and rollback.
- [x] Re-run candidate tests and CLI smoke checks: 12 passed; CLI_OK.
- [x] Perform final self-review; no commit.
