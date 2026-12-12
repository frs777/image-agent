
from image_agent.desktop import install_desktop_integration


def test_installs_pipx_launcher_and_icon_to_desktop_and_applications(
    tmp_path, monkeypatch
):
    desktop = tmp_path / "Desktop"
    data_home = tmp_path / "data"
    icon_source = tmp_path / "package" / "image-agent.svg"
    icon_source.parent.mkdir()
    icon_source.write_text("<svg/>", encoding="utf-8")
    desktop.mkdir()
    executable = tmp_path / "venv/bin/image-agent-gui"
    executable.parent.mkdir(parents=True)
    executable.write_text("#!/bin/sh\\n", encoding="utf-8")
    executable.chmod(0o755)

    monkeypatch.setenv("XDG_DESKTOP_DIR", str(desktop))
    monkeypatch.setenv("XDG_DATA_HOME", str(data_home))

    install_desktop_integration(
        executable=executable,
        icon_source=icon_source,
    )

    icon = data_home / "icons/hicolor/scalable/apps/image-agent.svg"
    app_entry = data_home / "applications/image-agent.desktop"
    desktop_entry = desktop / "Image Agent.desktop"

    assert icon.read_text(encoding="utf-8") == "<svg/>"
    assert app_entry.read_text(encoding="utf-8") == desktop_entry.read_text(
        encoding="utf-8"
    )
    contents = desktop_entry.read_text(encoding="utf-8")
    assert f"Exec={executable}" in contents
    assert f"Icon={icon}" in contents
    assert desktop_entry.stat().st_mode & 0o111
