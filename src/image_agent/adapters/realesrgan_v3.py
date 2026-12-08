from __future__ import annotations

import sysconfig
from io import BytesIO
from math import isfinite
from pathlib import Path
from typing import Any

from PIL import Image

from ..resources import ensure_available_memory, translate_memory_errors
from ..storage import OutputWriter

MODEL_ID = "realesr-general-x4v3"
WEIGHT_FILENAMES = (
    "realesr-general-x4v3.pth",
    "realesr-general-wdn-x4v3.pth",
)


def _default_model_dir() -> Path:
    """Find packaged checkpoints, falling back to the source-tree model directory."""
    installed_dir = (
        Path(sysconfig.get_path("data"))
        / "share"
        / "image-agent"
        / "models"
        / "realesrgan"
    )
    source_dir = Path(__file__).resolve().parents[3] / "models" / "realesrgan"
    for candidate in (installed_dir, source_dir):
        if all((candidate / filename).is_file() for filename in WEIGHT_FILENAMES):
            return candidate
    return installed_dir


def _build_srvgg_model(torch: Any):
    """Build the official SRVGGNetCompact x4v3 topology without BasicSR."""
    nn = torch.nn
    functional = torch.nn.functional

    class SRVGGNetCompact(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            layers = [nn.Conv2d(3, 64, 3, 1, 1), nn.PReLU(64)]
            for _ in range(32):
                layers.extend((nn.Conv2d(64, 64, 3, 1, 1), nn.PReLU(64)))
            layers.append(nn.Conv2d(64, 3 * 4 * 4, 3, 1, 1))
            self.body = nn.Sequential(*layers)
            self.pixel_shuffle = nn.PixelShuffle(4)

        def forward(self, value):
            residual = functional.interpolate(value, scale_factor=4, mode="nearest")
            return self.pixel_shuffle(self.body(value)) + residual

    return SRVGGNetCompact()


class RealESRGANV3Upscaler:
    """Local inference for the official Real-ESRGAN general x4v3 checkpoints."""

    def __init__(
        self,
        model_path: str | Path | None = None,
        wdn_model_path: str | Path | None = None,
        *,
        tile_size: int = 256,
        tile_pad: int = 10,
        writer: OutputWriter | None = None,
    ) -> None:
        model_dir = _default_model_dir()
        self.model_path = Path(model_path) if model_path else model_dir / "realesr-general-x4v3.pth"
        self.wdn_model_path = (
            Path(wdn_model_path) if wdn_model_path
            else model_dir / "realesr-general-wdn-x4v3.pth"
        )
        if tile_size <= 0 or tile_pad < 0:
            raise ValueError("tile_size must be positive and tile_pad cannot be negative")
        self.tile_size = tile_size
        self.tile_pad = tile_pad
        self._writer = writer or OutputWriter()

    def validate(self, *, outscales=(2, 3, 4), denoise_strength: float = 0.5) -> None:
        self._validate_denoise_strength(denoise_strength)
        for outscale in outscales:
            self._validate_outscale(outscale)
        if not self.model_path.is_file() or not self.wdn_model_path.is_file():
            raise FileNotFoundError(
                "Real-ESRGAN v3 weights are missing; expected "
                f"{self.model_path} and {self.wdn_model_path}"
            )

    @translate_memory_errors("Real-ESRGAN upscaling")
    def upscale(
        self,
        input_path: str | Path,
        output_path: str | Path,
        *,
        outscale: float = 4,
        denoise_strength: float = 0.5,
    ) -> Path:
        self._validate_outscale(outscale)
        self._validate_denoise_strength(denoise_strength)
        source_path = Path(input_path)
        target_path = Path(output_path)
        if target_path.exists():
            raise FileExistsError(target_path)
        self.validate(outscales=(outscale,), denoise_strength=denoise_strength)

        torch, np, cv2 = self._runtime()
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        with Image.open(source_path) as probe:
            source_width, source_height = probe.size
        source_pixels = source_width * source_height
        target_width = max(1, round(source_width * float(outscale)))
        target_height = max(1, round(source_height * float(outscale)))
        target_pixels = target_width * target_height
        checkpoint_bytes = self.model_path.stat().st_size + self.wdn_model_path.stat().st_size
        if device.type == "cuda":
            host_required = source_pixels * 448 + target_pixels * 4 + checkpoint_bytes * 3
            ensure_available_memory(host_required, "Real-ESRGAN host-side buffers")
            free_gpu_bytes, _ = torch.cuda.mem_get_info(device)
            gpu_required = source_pixels * 192 + self.model_path.stat().st_size
            ensure_available_memory(
                gpu_required, "Real-ESRGAN inference", available_bytes=free_gpu_bytes,
                resource_name="GPU memory",
            )
        else:
            cpu_required = source_pixels * 512 + target_pixels * 4 + checkpoint_bytes * 3
            ensure_available_memory(cpu_required, "Real-ESRGAN CPU inference")
        model = _build_srvgg_model(torch)
        general = self._load_weights(torch, self.model_path)
        wdn = self._load_weights(torch, self.wdn_model_path)
        if general.keys() != wdn.keys():
            raise ValueError("Real-ESRGAN v3 and WDN checkpoints have different parameter keys")
        strength = float(denoise_strength)
        blended = {
            key: general[key] * strength + wdn[key] * (1.0 - strength)
            for key in general
        }
        model.load_state_dict(blended, strict=True)
        model.eval().to(device)

        with Image.open(source_path) as source:
            source.load()
            has_alpha = "A" in source.getbands() or (
                source.mode == "P" and "transparency" in source.info
            )
            rgba = source.convert("RGBA") if has_alpha else None
            rgb = source.convert("RGB")
            rgb_array = np.asarray(rgb, dtype=np.float32) / 255.0
            alpha_array = (
                np.asarray(rgba.getchannel("A"), dtype=np.uint8) if rgba else None
            )

        tensor = torch.from_numpy(rgb_array.transpose(2, 0, 1)).unsqueeze(0).to(device)
        with torch.inference_mode():
            upscaled = self._infer_tiled(torch, model, tensor)
        output_rgb = (
            upscaled.squeeze(0).clamp(0, 1).permute(1, 2, 0).cpu().numpy() * 255.0
        ).round().astype(np.uint8)

        final_width = max(1, round(rgb_array.shape[1] * float(outscale)))
        final_height = max(1, round(rgb_array.shape[0] * float(outscale)))
        if output_rgb.shape[1] != final_width or output_rgb.shape[0] != final_height:
            output_rgb = cv2.resize(
                output_rgb, (final_width, final_height), interpolation=cv2.INTER_LANCZOS4
            )

        result = Image.fromarray(output_rgb)
        if alpha_array is not None:
            alpha = cv2.resize(
                alpha_array, (final_width, final_height), interpolation=cv2.INTER_LANCZOS4
            )
            result.putalpha(Image.fromarray(alpha))

        buffer = BytesIO()
        result.save(buffer, format="PNG")
        return self._writer.write_new(target_path, buffer.getvalue())

    @staticmethod
    def _validate_outscale(outscale: float) -> None:
        if isinstance(outscale, bool) or not isinstance(outscale, (int, float)):
            raise TypeError("outscale must be a number greater than or equal to 1")
        if not isfinite(outscale) or outscale < 1:
            raise ValueError("outscale must be a finite number greater than or equal to 1")

    @staticmethod
    def _validate_denoise_strength(denoise_strength: float) -> None:
        if (
            isinstance(denoise_strength, bool)
            or not isinstance(denoise_strength, (int, float))
            or not isfinite(denoise_strength)
            or not 0 <= denoise_strength <= 1
        ):
            raise ValueError("denoise_strength must be a finite number between 0 and 1")

    @staticmethod
    def _runtime():
        try:
            import cv2
            import numpy as np
            import torch
        except ImportError as exc:
            raise RuntimeError(
                "Local Real-ESRGAN v3 requires optional Python packages torch, numpy and opencv-python-headless"
            ) from exc
        return torch, np, cv2

    @staticmethod
    def _load_weights(torch, path: Path):
        checkpoint = torch.load(path, map_location="cpu", weights_only=True)
        if not isinstance(checkpoint, dict):
            raise TypeError(f"Unsupported Real-ESRGAN checkpoint type: {path}")
        if "params" not in checkpoint:
            raise ValueError(f"Real-ESRGAN checkpoint is missing params: {path}")
        params = checkpoint["params"]
        if not isinstance(params, dict):
            raise TypeError(f"Real-ESRGAN checkpoint params must be an object: {path}")
        return params

    def _infer_tiled(self, torch, model, tensor):
        height, width = tensor.shape[-2:]
        output = torch.empty(
            (1, 3, height * 4, width * 4), dtype=tensor.dtype, device=tensor.device
        )
        for top in range(0, height, self.tile_size):
            for left in range(0, width, self.tile_size):
                bottom = min(top + self.tile_size, height)
                right = min(left + self.tile_size, width)
                padded_top = max(top - self.tile_pad, 0)
                padded_left = max(left - self.tile_pad, 0)
                padded_bottom = min(bottom + self.tile_pad, height)
                padded_right = min(right + self.tile_pad, width)
                tile = tensor[:, :, padded_top:padded_bottom, padded_left:padded_right]
                restored = model(tile)
                crop_top = (top - padded_top) * 4
                crop_left = (left - padded_left) * 4
                crop_bottom = crop_top + (bottom - top) * 4
                crop_right = crop_left + (right - left) * 4
                output[:, :, top * 4:bottom * 4, left * 4:right * 4] = restored[
                    :, :, crop_top:crop_bottom, crop_left:crop_right
                ]
        return output
