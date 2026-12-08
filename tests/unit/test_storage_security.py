import pytest

from image_agent.storage import OutputWriter


def test_write_new_refuses_symlink_destination_without_touching_target(tmp_path):
    original = tmp_path / "original.png"
    destination = tmp_path / "output.png"
    original.write_bytes(b"original-image")
    destination.symlink_to(original)

    with pytest.raises(FileExistsError):
        OutputWriter().write_new(destination, b"replacement-image")

    assert destination.is_symlink()
    assert original.read_bytes() == b"original-image"


def test_write_new_refuses_existing_destination_without_partial_replacement(tmp_path):
    destination = tmp_path / "output.png"
    destination.write_bytes(b"original-image")

    with pytest.raises(FileExistsError):
        OutputWriter().write_new(destination, b"replacement-image")

    assert destination.read_bytes() == b"original-image"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["output.png"]
