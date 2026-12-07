from image_agent.resources import available_memory_bytes


def test_available_memory_uses_the_lower_of_host_and_cgroup_headroom(tmp_path):
    proc = tmp_path / "proc"
    cgroup = tmp_path / "cgroup"
    proc.mkdir()
    cgroup.mkdir()
    (proc / "meminfo").write_text("MemTotal: 16384000 kB\nMemAvailable: 8192000 kB\n", encoding="ascii")
    (cgroup / "memory.max").write_text(str(6 * 1024**3), encoding="ascii")
    (cgroup / "memory.current").write_text(str(2 * 1024**3), encoding="ascii")

    assert available_memory_bytes(proc, cgroup) == 4 * 1024**3


def test_available_memory_returns_none_when_no_resource_source_is_readable(tmp_path):
    assert available_memory_bytes(tmp_path / "missing-proc", tmp_path / "missing-cgroup") is None


def test_memory_guard_uses_current_available_resources_not_a_fixed_pixel_limit():
    import pytest

    from image_agent.resources import ImageResourceError, ensure_available_memory

    with pytest.raises(ImageResourceError, match="requires at least.*currently available"):
        ensure_available_memory(2_000_000_000, "large resize", available_bytes=1_000_000_000)

    ensure_available_memory(2_000_000_000, "large resize", available_bytes=3_000_000_000)


def test_pillow_fixed_pixel_threshold_is_replaced_by_dynamic_resource_policy():
    from PIL import Image

    import image_agent.resources  # noqa: F401

    assert Image.MAX_IMAGE_PIXELS is None
