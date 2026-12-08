import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from image_agent.adapters.realesrgan_v3 import RealESRGANV3Upscaler

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_realesrgan_dependencies_are_optional_and_declared_separately():
    project = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    runtime_dependencies = {
        dependency.split(";")[0].split("==")[0].split(">=")[0].split("<")[0]
        for dependency in project["project"]["dependencies"]
    }
    optional = project["project"]["optional-dependencies"]["realesrgan"]
    optional_names = {
        dependency.split(";")[0].split("==")[0].split(">=")[0].split("<")[0]
        for dependency in optional
    }

    assert runtime_dependencies == {"Pillow"}
    assert {"torch", "numpy", "opencv-python-headless"} <= optional_names


def test_base_cli_imports_without_optional_realesrgan_packages():
    script = """
import sys

class BlockOptionalRuntime:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.', 1)[0] in {'torch', 'numpy', 'cv2'}:
            raise ModuleNotFoundError('optional runtime blocked', name=fullname)

sys.meta_path.insert(0, BlockOptionalRuntime())
import image_agent.cli
print('BASE_CLI_IMPORT_OK')
"""
    environment = dict(os.environ)
    environment["PYTHONPATH"] = str(PROJECT_ROOT / "src")
    completed = subprocess.run(
        [sys.executable, "-B", "-c", script],
        cwd=PROJECT_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "BASE_CLI_IMPORT_OK" in completed.stdout


def test_missing_realesrgan_runtime_error_names_all_optional_packages(monkeypatch):
    real_import = __import__

    def block_opencv(name, *args, **kwargs):
        if name == "cv2":
            raise ModuleNotFoundError("blocked optional OpenCV", name="cv2")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", block_opencv)

    with pytest.raises(
        RuntimeError,
        match="torch, numpy and opencv-python-headless",
    ):
        RealESRGANV3Upscaler._runtime()
