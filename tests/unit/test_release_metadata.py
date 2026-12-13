import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP_VERSION = "0.3.6"
PLUGIN_VERSION = "1.0.2"


def test_release_versions_are_consistent_across_installable_surfaces():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    gui = (ROOT / "src/image_agent/gui/main.py").read_text(encoding="utf-8")
    installer = (ROOT / "Image-agent-install.sh").read_text(encoding="utf-8")
    plugin = json.loads(
        (ROOT / "image-agent-delegator/plugin.json").read_text(encoding="utf-8")
    )
    codex_plugin = json.loads(
        (ROOT / "image-agent-delegator/.codex-plugin/plugin.json").read_text(
            encoding="utf-8"
        )
    )

    assert project["project"]["version"] == APP_VERSION
    assert project["project"]["readme"] == {
        "file": "README.md",
        "content-type": "text/markdown",
    }
    assert "setApplicationVersion(app_version)" in gui
    assert 'version("local-image-agent")' in gui
    assert 'setContextProperty("appVersion", app_version)' in gui
    qml = (ROOT / "src/image_agent/gui/qml/Main.qml").read_text(encoding="utf-8")
    assert 'title: "Image Agent — " + appVersion' in qml
    assert 'text: "Desktop · " + appVersion' in qml
    assert "0.3.0" not in qml
    assert f'VERSION="{APP_VERSION}"' in installer
    assert f'local_image_agent-{APP_VERSION}-py3-none-any.whl' in installer
    assert f'releases/download/v{APP_VERSION}/' in installer
    assert re.search(r'^WHEEL_SHA256="[0-9a-f]{64}"$', installer, re.MULTILINE)
    assert plugin["version"] == PLUGIN_VERSION
    assert codex_plugin["version"] == PLUGIN_VERSION


def test_changelog_starts_with_the_prepared_release():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert changelog.startswith("# Changelog\n\n## [0.3.6]")


def test_source_manifest_excludes_private_project_state_and_includes_release_notes():
    manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
    assert "include CHANGELOG.md" in manifest
    assert "include README.en.md" in manifest
    assert "prune .agents" in manifest
    assert "prune .opencode" in manifest
    assert "prune project-os" in manifest
    assert "prune image-agent-delegator" in manifest
