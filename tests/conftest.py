import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))


@pytest.fixture(autouse=True)
def isolate_default_output_directory(tmp_path, monkeypatch, request):
    if request.path.name != "test_config.py":
        monkeypatch.setenv(
            "IMAGE_AGENT_OUTPUT_DIR",
            str(tmp_path / "image-agent-test-output"),
        )
