from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def _desktop_directory() -> Path:
    configured = os.environ.get("XDG_DESKTOP_DIR")
    if configured:
        return Path(configured).expanduser()

    helper = shutil.which("xdg-user-dir")
    if helper:
        # Executable is resolved from PATH; arguments are constant and shell=False.
        result = subprocess.run(
            [helper, "DESKTOP"], check=False, capture_output=True, text=True
        )
        if result.returncode == 0 and result.stdout.strip():
            return Path(result.stdout.strip()).expanduser()

    return Path.home() / "Desktop"


def install_desktop_integration(
    *, executable: str | Path | None = None, icon_source: str | Path | None = None
) -> tuple[Path, Path]:
    """Install a user-local app-menu entry and a trusted desktop launcher."""
    executable_path = Path(executable or (Path(sys.executable).parent / "image-agent-gui"))
    source_icon = Path(icon_source) if icon_source else Path(__file__).parent / "assets/image-agent.svg"
    if not executable_path.is_file():
        raise FileNotFoundError(f"Image Agent GUI executable not found: {executable_path}")
    if not source_icon.is_file():
        raise FileNotFoundError(f"Image Agent icon not found: {source_icon}")

    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")).expanduser()
    icon_path = data_home / "icons/hicolor/scalable/apps/image-agent.svg"
    applications_dir = data_home / "applications"
    desktop_dir = _desktop_directory()
    app_entry = applications_dir / "image-agent.desktop"
    desktop_entry = desktop_dir / "Image Agent.desktop"

    for target in (app_entry, desktop_entry):
        if target.exists():
            existing = target.read_text(encoding="utf-8", errors="replace")
            if "X-Image-Agent-Managed=true" not in existing and "Name=Image Agent" not in existing:
                raise FileExistsError(f"Refusing to overwrite an unrelated desktop entry: {target}")

    icon_path.parent.mkdir(parents=True, exist_ok=True)
    applications_dir.mkdir(parents=True, exist_ok=True)
    desktop_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_icon, icon_path)

    entry = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Image Agent\n"
        "Comment=Local image generation and processing\n"
        f"Exec={executable_path}\n"
        f"Icon={icon_path}\n"
        "Terminal=false\n"
        "Categories=Graphics;\n"
        "StartupNotify=true\n"
        "X-Image-Agent-Managed=true\n"
    )
    app_entry.write_text(entry, encoding="utf-8")
    desktop_entry.write_text(entry, encoding="utf-8")
    desktop_entry.chmod(0o755)

    gio = shutil.which("gio")
    if gio:
        # Executable is resolved from PATH; arguments are fixed and shell=False.
        subprocess.run(
            [gio, "set", str(desktop_entry), "metadata::trusted", "true"],
            check=False,
            capture_output=True,
        )

    return app_entry, desktop_entry


def main() -> int:
    try:
        app_entry, desktop_entry = install_desktop_integration()
    except (OSError, ValueError) as exc:
        print(f"Image Agent desktop integration: ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Menu entry: {app_entry}")
    print(f"Desktop shortcut: {desktop_entry}")
    return 0
