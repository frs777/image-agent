import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INSTALLER = ROOT / "Image-agent-install.sh"


def test_installer_is_valid_bash_and_exposes_usage():
    assert INSTALLER.is_file(), "single-command installer script is missing"

    syntax = subprocess.run(
        ["bash", "-n", str(INSTALLER)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert syntax.returncode == 0, syntax.stderr

    help_result = subprocess.run(
        ["bash", str(INSTALLER), "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert help_result.returncode == 0, help_result.stderr
    assert "Python 3.14" in help_result.stdout
    assert "~/.local/share/image-agent" in help_result.stdout


def test_installer_pins_the_published_wheel_and_verifies_its_digest():
    script = INSTALLER.read_text(encoding="utf-8")
    assert "local_image_agent-0.3.7-py3-none-any.whl" in script
    assert "releases/download/v0.3.7/" in script
    assert re.search(r'^WHEEL_SHA256="[0-9a-f]{64}"$', script, re.MULTILINE)
    assert "sha256sum" in script


def test_installer_does_not_use_privileged_or_system_package_installation():
    script = INSTALLER.read_text(encoding="utf-8")
    assert "sudo " not in script
    assert "apt " not in script
    assert "dnf " not in script
    assert "/usr/local" not in script


def _write_executable(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    path.chmod(0o755)


def test_installer_creates_private_install_and_is_idempotent(tmp_path):
    fake_bin = tmp_path / "fake-bin"
    home = tmp_path / "home"
    _write_executable(
        fake_bin / "python3.14",
        """#!/usr/bin/env bash
if [[ "${1:-}" == "-m" && "${2:-}" == "venv" ]]; then
    venv="$3"
    mkdir -p "$venv/bin"
    cat >"$venv/bin/python" <<'PY'
#!/usr/bin/env bash
exit 0
PY
    cat >"$venv/bin/image-agent" <<'CLI'
#!/usr/bin/env bash
[[ "${1:-}" == "--help" ]] && echo "fake image-agent help"
exit 0
CLI
    chmod +x "$venv/bin/python" "$venv/bin/image-agent"
else
    cat >/dev/null
    echo "Using Python 3.14.2"
fi
""",
    )
    _write_executable(
        fake_bin / "curl",
        """#!/usr/bin/env bash
while (($#)); do
    if [[ "$1" == "--output" ]]; then
        shift
        printf 'fake-wheel' >"$1"
        exit 0
    fi
    shift
done
exit 2
""",
    )
    _write_executable(
        fake_bin / "sha256sum",
        """#!/usr/bin/env bash
[[ "${1:-}" == "--check" && "${2:-}" == "--status" ]]
""",
    )

    env = {
        **os.environ,
        "HOME": str(home),
        "PATH": f"{fake_bin}:{os.environ['PATH']}",
    }
    first = subprocess.run(
        ["bash", str(INSTALLER)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert first.returncode == 0, first.stderr
    release = home / ".local/share/image-agent/releases/0.3.7"
    launcher = home / ".local/bin/image-agent"
    assert (release / "venv/bin/image-agent").is_file()
    assert (release / "local_image_agent-0.3.7-py3-none-any.whl").is_file()
    assert launcher.is_file()
    assert "installed successfully" in first.stdout

    second = subprocess.run(
        ["bash", str(INSTALLER)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert second.returncode == 0, second.stderr
    assert "already installed" in second.stdout


def test_installer_refuses_to_replace_an_unmanaged_command(tmp_path):
    fake_bin = tmp_path / "fake-bin"
    home = tmp_path / "home"
    launcher = home / ".local/bin/image-agent"
    _write_executable(launcher, "#!/usr/bin/env bash\necho user-command\n")
    _write_executable(
        fake_bin / "python3.14",
        """#!/usr/bin/env bash
cat >/dev/null
echo "Using Python 3.14.2"
""",
    )
    _write_executable(fake_bin / "curl", "#!/usr/bin/env bash\nexit 99\n")
    _write_executable(fake_bin / "sha256sum", "#!/usr/bin/env bash\nexit 99\n")
    env = {
        **os.environ,
        "HOME": str(home),
        "PATH": f"{fake_bin}:{os.environ['PATH']}",
    }

    result = subprocess.run(
        ["bash", str(INSTALLER)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert result.returncode == 1
    assert "refusing to replace it" in result.stderr
    assert "user-command" in launcher.read_text(encoding="utf-8")


def test_installer_rejects_a_wheel_with_a_bad_digest(tmp_path):
    fake_bin = tmp_path / "fake-bin"
    home = tmp_path / "home"
    _write_executable(
        fake_bin / "python3.14",
        """#!/usr/bin/env bash
cat >/dev/null
echo "Using Python 3.14.2"
""",
    )
    _write_executable(
        fake_bin / "curl",
        """#!/usr/bin/env bash
while (($#)); do
    if [[ "$1" == "--output" ]]; then
        shift
        printf 'tampered-wheel' >"$1"
        exit 0
    fi
    shift
done
exit 2
""",
    )
    _write_executable(
        fake_bin / "sha256sum",
        "#!/usr/bin/env bash\nexit 1\n",
    )
    env = {
        **os.environ,
        "HOME": str(home),
        "PATH": f"{fake_bin}:{os.environ['PATH']}",
    }

    result = subprocess.run(
        ["bash", str(INSTALLER)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert result.returncode == 1
    assert "SHA-256 mismatch" in result.stderr
    assert not (home / ".local/share/image-agent/releases/0.3.7").exists()
    assert not (home / ".local/bin/image-agent").exists()
