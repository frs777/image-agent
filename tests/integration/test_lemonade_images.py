import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

from image_agent.adapters import GenerationAdapter, UpscaleAdapter
from image_agent.catalog import ModelCatalog
from image_agent.config import AppConfig
from image_agent.intent import ImageIntent, ImageOperation
from image_agent.lemonade import LemonadeClient
from image_agent.router import CapabilityRouter

pytestmark = pytest.mark.integration


@pytest.mark.skipif(os.getenv("IMAGE_AGENT_LIVE_TESTS") != "1", reason="set IMAGE_AGENT_LIVE_TESTS=1 to call local Lemonade")
def test_live_catalog_generation_and_upscale(tmp_path):
    client = LemonadeClient(AppConfig.from_env())
    catalog = ModelCatalog.from_api_payload(client.get_models())
    router = CapabilityRouter()

    generation_route = router.select(ImageOperation.GENERATE, catalog)
    generation_intent = ImageIntent.from_mapping({
        "operation": "generate",
        "prompt": "A simple blue geometric bird icon on a plain white background",
        "output_path": str(tmp_path / "live-generated.png"),
        "width": 256,
        "height": 256,
        "steps": 2,
        "seed": 17,
    })
    generated = GenerationAdapter(client).execute(generation_intent, generation_route.model)
    assert generated.path.is_file()
    assert generated.format == "PNG"
    assert generated.width == 256 and generated.height == 256
    assert generated.file_size_bytes == generated.path.stat().st_size

    upscale_route = router.select(ImageOperation.UPSCALE, catalog)
    upscale_intent = ImageIntent.from_mapping({
        "operation": "upscale",
        "input_path": str(generated.path),
        "output_path": str(tmp_path / "live-upscaled.png"),
    })
    upscaled = UpscaleAdapter(client).execute(upscale_intent, upscale_route.model)
    assert upscaled.path.is_file()
    assert upscaled.format == "PNG"
    assert upscaled.width > 0 and upscaled.height > 0
    assert upscaled.file_size_bytes == upscaled.path.stat().st_size


@pytest.mark.parametrize("model_id", ["SD-Turbo", "SDXL-Turbo"])
@pytest.mark.skipif(os.getenv("IMAGE_AGENT_LIVE_TESTS") != "1", reason="set IMAGE_AGENT_LIVE_TESTS=1 to call local Lemonade")
def test_live_cli_generation_returns_exact_requested_dimensions(tmp_path, model_id):
    project_root = Path(__file__).resolve().parents[2]
    output = tmp_path / f"{model_id.lower()}-300x480.png"
    command = [
        sys.executable,
        "-m",
        "image_agent",
        "Wygeneruj prosty obraz testowy: niebieski geometryczny ptak na białym tle",
        "--llm",
        "Qwen2.5-1.5B-Instruct-GGUF-Q6_K",
        "--model",
        model_id,
        "--width",
        "300",
        "--height",
        "480",
        "--output",
        str(output),
        "--json",
    ]
    environment = dict(os.environ)
    environment["PYTHONPATH"] = str(project_root / "src")
    completed = subprocess.run(
        command,
        cwd=project_root,
        env=environment,
        capture_output=True,
        text=True,
        timeout=240,
        check=False,
    )

    assert completed.returncode == 0, f"stdout={completed.stdout}\nstderr={completed.stderr}"
    payload = json.loads(completed.stdout)
    assert payload["status"] == "completed"
    assert payload["model_id"] == model_id
    assert payload["details"]["width"] == 300
    assert payload["details"]["height"] == 480
    assert output.is_file()
    with Image.open(output) as generated:
        assert generated.format == "PNG"
        assert generated.size == (300, 480)
