from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


HELPER = Path(__file__).resolve().parents[1] / "scripts" / "project_os.py"


def run_helper(*args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run(
        [sys.executable, "-B", str(HELPER), *args],
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )


def prepare_target(tmp_path: Path) -> tuple[Path, Path, Path, Path, bytes, str]:
    root = tmp_path / "repo"
    root.mkdir()
    initialized = run_helper(
        "init", "--target", str(root), "--packs", "none", "--overlays", "none"
    )
    assert initialized.returncode == 0, initialized.stdout + initialized.stderr

    original = b"# Original proof bytes\n\nOriginal text.\n"
    live = root / "README.md"
    live.write_bytes(original)

    source_dir = root / "project-os"
    source_dir.mkdir()
    source = source_dir / "original-README.md"
    source.write_bytes(original)

    finding_input = tmp_path / "finding.json"
    finding_input.write_text(
        json.dumps(
            {
                "title": "Evidence file changed after capture",
                "status": "confirmed",
                "impact": "The original proof bytes are no longer in the live evidence path.",
                "evidence": ["README.md"],
                "required_check": "Verify the historical bytes remain available and checked.",
            }
        ),
        encoding="utf-8",
    )
    recorded = run_helper(
        "finding", "record", "--target", str(root), "--input", str(finding_input)
    )
    assert recorded.returncode == 0, recorded.stdout + recorded.stderr

    live.write_bytes(b"# Current README\n\nUpdated content.\n")
    registry_path = root / ".agents" / "findings" / "findings.json"
    registry_bytes = registry_path.read_bytes()
    registry_digest = hashlib.sha256(registry_bytes).hexdigest()
    source_digest = hashlib.sha256(original).hexdigest()

    review = source_dir / "review.json"
    review.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "registry_sha256": f"sha256:{registry_digest}",
                "finding_id": "F-001",
                "evidence_path": "README.md",
                "source_path": "project-os/original-README.md",
                "source_sha256": f"sha256:{source_digest}",
                "snapshot_evidence": {"README.md": f"sha256:{source_digest}"},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return root, live, source, review, original, source_digest


def snapshot_command(
    root: Path, source: Path, review: Path, *extra: str
) -> list[str]:
    return [
        "finding",
        "snapshot",
        "--target",
        str(root),
        "--id",
        "F-001",
        "--evidence",
        "README.md",
        "--source",
        str(source.relative_to(root)),
        "--review",
        str(review.relative_to(root)),
        *extra,
    ]


def test_finding_snapshot_preserves_original_bytes_and_updates_proof(tmp_path: Path) -> None:
    root, live, source, review, original, digest = prepare_target(tmp_path)
    live_before = live.read_bytes()
    registry_path = root / ".agents" / "findings" / "findings.json"
    registry_before = registry_path.read_bytes()

    preview = run_helper(*snapshot_command(root, source, review, "--dry-run"))
    assert preview.returncode == 0, preview.stdout + preview.stderr
    assert "dry-run: no files written" in preview.stdout
    assert registry_path.read_bytes() == registry_before
    assert not (root / ".agents" / "evidence" / "finding-proof-snapshots" / f"{digest}.bin").exists()

    applied = run_helper(*snapshot_command(root, source, review))
    assert applied.returncode == 0, applied.stdout + applied.stderr

    archive = root / ".agents" / "evidence" / "finding-proof-snapshots" / f"{digest}.bin"
    assert archive.read_bytes() == original
    assert live.read_bytes() == live_before
    assert source.read_bytes() == original

    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    proof = registry["findings"][0]["project_os_finding_proof"]
    assert proof["evidence_sha256"]["README.md"] == f"sha256:{digest}"
    assert proof["evidence_snapshots"]["README.md"]["path"] == (
        f".agents/evidence/finding-proof-snapshots/{digest}.bin"
    )

    checked = run_helper("check", "--target", str(root))
    assert checked.returncode == 0, checked.stdout + checked.stderr


def test_finding_snapshot_rejects_stale_registry_review_without_writes(tmp_path: Path) -> None:
    root, live, source, review, _, digest = prepare_target(tmp_path)
    registry_path = root / ".agents" / "findings" / "findings.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    registry["findings"][0]["impact"] = "Changed after review creation."
    registry_path.write_text(json.dumps(registry, indent=2) + "\n", encoding="utf-8")
    before = registry_path.read_bytes()

    result = run_helper(*snapshot_command(root, source, review))
    assert result.returncode != 0
    assert "registry" in (result.stdout + result.stderr).lower()
    assert registry_path.read_bytes() == before
    assert not (
        root / ".agents" / "evidence" / "finding-proof-snapshots" / f"{digest}.bin"
    ).exists()


def test_finding_snapshot_rejects_source_digest_mismatch_without_writes(tmp_path: Path) -> None:
    root, live, source, review, _, digest = prepare_target(tmp_path)
    source.write_bytes(b"not the approved original bytes")
    registry_path = root / ".agents" / "findings" / "findings.json"
    before = registry_path.read_bytes()

    result = run_helper(*snapshot_command(root, source, review))
    assert result.returncode != 0
    assert "source" in (result.stdout + result.stderr).lower()
    assert registry_path.read_bytes() == before
    assert not (
        root / ".agents" / "evidence" / "finding-proof-snapshots" / f"{digest}.bin"
    ).exists()


def test_finding_snapshot_rejects_symlink_source_without_writes(tmp_path: Path) -> None:
    root, live, source, review, original, digest = prepare_target(tmp_path)
    alias = root / "project-os" / "source-link"
    alias.symlink_to(source)
    review_data = json.loads(review.read_text(encoding="utf-8"))
    review_data["source_path"] = "project-os/source-link"
    review.write_text(json.dumps(review_data, indent=2) + "\n", encoding="utf-8")
    registry_path = root / ".agents" / "findings" / "findings.json"
    before = registry_path.read_bytes()

    result = run_helper(*snapshot_command(root, alias, review))
    assert result.returncode != 0
    assert "symlink" in (result.stdout + result.stderr).lower()
    assert registry_path.read_bytes() == before
    assert not (
        root / ".agents" / "evidence" / "finding-proof-snapshots" / f"{digest}.bin"
    ).exists()


def test_finding_snapshot_rejects_content_addressed_collision(tmp_path: Path) -> None:
    root, live, source, review, _, digest = prepare_target(tmp_path)
    archive_dir = root / ".agents" / "evidence" / "finding-proof-snapshots"
    archive_dir.mkdir(parents=True)
    archive = archive_dir / f"{digest}.bin"
    archive.write_bytes(b"conflicting content")
    registry_path = root / ".agents" / "findings" / "findings.json"
    before = registry_path.read_bytes()

    result = run_helper(*snapshot_command(root, source, review))
    assert result.returncode != 0
    assert "collision" in (result.stdout + result.stderr).lower()
    assert archive.read_bytes() == b"conflicting content"
    assert registry_path.read_bytes() == before



def test_finding_snapshot_is_idempotent_for_an_existing_valid_archive(tmp_path: Path) -> None:
    root, live, source, review, original, digest = prepare_target(tmp_path)
    first = run_helper(*snapshot_command(root, source, review))
    assert first.returncode == 0, first.stdout + first.stderr
    registry_path = root / ".agents" / "findings" / "findings.json"
    registry_after_first = registry_path.read_bytes()
    archive = root / ".agents" / "evidence" / "finding-proof-snapshots" / f"{digest}.bin"

    second = run_helper(*snapshot_command(root, source, review))
    assert second.returncode == 0, second.stdout + second.stderr
    assert '"already_preserved": true' in second.stdout
    assert registry_path.read_bytes() == registry_after_first
    assert archive.read_bytes() == original


def test_finding_snapshot_rejects_incomplete_review_consent_without_writes(tmp_path: Path) -> None:
    root, live, source, review, _, digest = prepare_target(tmp_path)
    review_data = json.loads(review.read_text(encoding="utf-8"))
    review_data["snapshot_evidence"] = {}
    review.write_text(json.dumps(review_data, indent=2) + "\n", encoding="utf-8")
    registry_path = root / ".agents" / "findings" / "findings.json"
    before = registry_path.read_bytes()

    result = run_helper(*snapshot_command(root, source, review))
    assert result.returncode != 0
    assert "snapshot_evidence" in (result.stdout + result.stderr)
    assert registry_path.read_bytes() == before
    assert not (
        root / ".agents" / "evidence" / "finding-proof-snapshots" / f"{digest}.bin"
    ).exists()


def test_finding_snapshot_rejects_duplicate_review_json_keys(tmp_path: Path) -> None:
    root, live, source, review, _, digest = prepare_target(tmp_path)
    review.write_text(
        '{"schema_version":1,"schema_version":1,"registry_sha256":"invalid"}\n',
        encoding="utf-8",
    )
    registry_path = root / ".agents" / "findings" / "findings.json"
    before = registry_path.read_bytes()

    result = run_helper(*snapshot_command(root, source, review))
    assert result.returncode != 0
    assert "duplicate json key" in (result.stdout + result.stderr).lower()
    assert registry_path.read_bytes() == before
    assert not (
        root / ".agents" / "evidence" / "finding-proof-snapshots" / f"{digest}.bin"
    ).exists()


def test_finding_snapshot_rejects_source_path_traversal_without_writes(tmp_path: Path) -> None:
    root, live, source, review, _, digest = prepare_target(tmp_path)
    registry_path = root / ".agents" / "findings" / "findings.json"
    before = registry_path.read_bytes()

    result = run_helper(
        "finding", "snapshot", "--target", str(root), "--id", "F-001",
        "--evidence", "README.md", "--source", "../outside.bin",
        "--review", str(review.relative_to(root)),
    )
    assert result.returncode != 0
    assert "repository-relative" in (result.stdout + result.stderr).lower()
    assert registry_path.read_bytes() == before
    assert not (
        root / ".agents" / "evidence" / "finding-proof-snapshots" / f"{digest}.bin"
    ).exists()


def test_finding_snapshot_rejects_corrupt_existing_archive(tmp_path: Path) -> None:
    root, live, source, review, _, digest = prepare_target(tmp_path)
    first = run_helper(*snapshot_command(root, source, review))
    assert first.returncode == 0, first.stdout + first.stderr
    archive = root / ".agents" / "evidence" / "finding-proof-snapshots" / f"{digest}.bin"
    archive.write_bytes(b"corrupted after preservation")

    second = run_helper(*snapshot_command(root, source, review))
    assert second.returncode != 0
    assert "missing or corrupt" in (second.stdout + second.stderr).lower()


def test_finding_snapshot_rolls_back_archive_and_registry_after_validation_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import importlib.util

    root, live, source, review, _, digest = prepare_target(tmp_path)
    registry_path = root / ".agents" / "findings" / "findings.json"
    registry_before = registry_path.read_bytes()
    archive = root / ".agents" / "evidence" / "finding-proof-snapshots" / f"{digest}.bin"

    spec = importlib.util.spec_from_file_location("project_os_candidate", HELPER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    def fail_validation(_root: Path, _operation: str) -> None:
        raise module.ProjectOSError("forced post-write validation failure")

    monkeypatch.setattr(module, "require_passing_check", fail_validation)
    with pytest.raises(module.ProjectOSError, match="changes were rolled back"):
        module.snapshot_finding(
            root, "F-001", "README.md",
            source.relative_to(root).as_posix(),
            review.relative_to(root), False,
        )

    assert registry_path.read_bytes() == registry_before
    assert not archive.exists()
    assert not archive.parent.exists()



def test_finding_snapshot_rejects_non_content_addressed_historical_path(tmp_path: Path) -> None:
    root, live, source, review, _, digest = prepare_target(tmp_path)
    first = run_helper(*snapshot_command(root, source, review))
    assert first.returncode == 0, first.stdout + first.stderr

    registry_path = root / ".agents" / "findings" / "findings.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    registry["findings"][0]["project_os_finding_proof"]["evidence_snapshots"]["README.md"][
        "path"
    ] = "project-os/original-README.md"
    registry_path.write_text(json.dumps(registry, indent=2) + "\n", encoding="utf-8")
    before = registry_path.read_bytes()

    result = run_helper(*snapshot_command(root, source, review))
    assert result.returncode != 0
    assert "content-addressed" in (result.stdout + result.stderr).lower()
    assert registry_path.read_bytes() == before
