from pathlib import Path

from PIL import Image

from image_agent.application import ImageApplication
from image_agent.intent import ImageIntent


class FakeClient:
    def get_models(self):
        return {"data": []}


class FakeInterpreter:
    def __init__(self, intent):
        self.intent = intent

    def interpret(self, text, catalog):
        return self.intent


def test_end_to_end_local_resize_and_inspect_with_mocked_runtime(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (9, 4), (80, 90, 100)).save(source)
    output = tmp_path / "final.png"
    intent = ImageIntent.from_mapping({
        "operation": "resize", "input_path": str(source), "output_path": str(output),
        "width": 17, "height": 8,
    })
    app = ImageApplication(client=FakeClient(), interpreter=FakeInterpreter(intent))

    result = app.run(f"Zmień rozmiar {source} na 17x8 i zapisz {output}")

    assert result.status == "completed"
    assert Path(result.output_path) == output
    with Image.open(output) as image:
        assert image.size == (17, 8)
    assert source.exists()
