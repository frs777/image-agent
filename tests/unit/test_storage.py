from pathlib import Path

import pytest

from image_agent.storage import OutputWriter


def test_write_new_creates_parent_and_writes_exact_bytes(tmp_path):
    target = tmp_path / "nested" / "result.bin"

    result = OutputWriter().write_new(target, b"image-data")

    assert result == target
    assert target.read_bytes() == b"image-data"


def test_write_new_never_overwrites_existing_file(tmp_path):
    target = tmp_path / "existing.bin"
    target.write_bytes(b"original")

    with pytest.raises(FileExistsError):
        OutputWriter().write_new(target, b"replacement")

    assert target.read_bytes() == b"original"


def test_write_new_rejects_non_bytes_payload(tmp_path):
    with pytest.raises(TypeError):
        OutputWriter().write_new(tmp_path / "result.bin", "not-bytes")


def test_write_new_leaves_no_temporary_files_after_success(tmp_path):
    OutputWriter().write_new(tmp_path / "result.bin", b"complete")

    assert sorted(path.name for path in tmp_path.iterdir()) == ["result.bin"]


def test_write_new_cleans_temporary_file_when_target_exists(tmp_path):
    target = tmp_path / "existing.bin"
    target.write_bytes(b"original")

    with pytest.raises(FileExistsError):
        OutputWriter().write_new(target, b"replacement")

    assert sorted(path.name for path in tmp_path.iterdir()) == ["existing.bin"]


def test_copy_new_preserves_source_and_chooses_non_overwriting_name(tmp_path):
    source_dir = tmp_path / "custom"
    output_dir = tmp_path / "lemonade"
    source_dir.mkdir()
    output_dir.mkdir()
    source = source_dir / "result.png"
    source.write_bytes(b"exact-image-bytes")
    (output_dir / "result.png").write_bytes(b"keep-existing")

    copied = OutputWriter().copy_new(source, output_dir)

    assert copied == output_dir / "result-2.png"
    assert copied.read_bytes() == source.read_bytes()
    assert source.read_bytes() == b"exact-image-bytes"
    assert (output_dir / "result.png").read_bytes() == b"keep-existing"


def test_copy_new_creates_output_directory_and_does_not_leave_temp_files(tmp_path):
    source = tmp_path / "result.webp"
    source.write_bytes(b"webp-bytes")
    output_dir = tmp_path / "nested" / "lemonade"

    copied = OutputWriter().copy_new(source, output_dir)

    assert copied == output_dir / "result.webp"
    assert copied.read_bytes() == b"webp-bytes"
    assert sorted(path.name for path in output_dir.iterdir()) == ["result.webp"]
