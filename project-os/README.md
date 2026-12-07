# Project OS helper — candidate workspace

This directory is an isolated working copy of the `engineering-project-os` helper, version **2.3.0**, sourced from the installed plugin bundle:

`skills://plugins/engineering-project-os/project-os/scripts/project_os.py`

Installed helper SHA-256:

`31df2a4d1344d874af84f7a28747e4adc5461f1ca834d451af8882891705ec44`

The installed plugin file was not modified. The candidate is in `scripts/project_os.py`; the plugin's `assets/` directory is copied unchanged so the helper can run from this workspace.

## Candidate change

Adds:

```bash
python3 scripts/project_os.py finding snapshot \
  --target /path/to/repository \
  --id F-001 \
  --evidence README.md \
  --source project-os/original-README.md \
  --review project-os/README-proof-review.json \
  --dry-run
```

The review JSON must bind the exact findings-registry SHA-256, finding ID, evidence path, source path, source digest and exact `snapshot_evidence` mapping. The source must be a regular, non-symlink file inside the target repository and its bytes must match the existing helper-owned proof. The command writes a content-addressed archive and updates only the helper-owned `evidence_snapshots` proof metadata in one rollback-capable transaction. It does not repin the proof to current evidence bytes.

## Tests

Run from this directory:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -q -p no:cacheprovider
```

No dependencies were installed. No commit, push, release, plugin update or deployment was performed.
