# Real-ESRGAN general x4v3 weights

Source: https://github.com/xinntao/Real-ESRGAN
Release: v0.2.5.0

Expected files:
- `realesr-general-x4v3.pth` — general model checkpoint.
- `realesr-general-wdn-x4v3.pth` — WDN checkpoint used for denoise interpolation.

Both files are loaded by the local Python backend in `src/image_agent/adapters/realesrgan_v3.py`.
The `0.2.0` release wheel bundles both files under `share/image-agent/models/realesrgan/`. A source checkout uses this directory directly. No weights are downloaded at runtime.

SHA-256:
- `realesr-general-x4v3.pth`: `8dc7edb9ac80ccdc30c3a5dca6616509367f05fbc184ad95b731f05bece96292`
- `realesr-general-wdn-x4v3.pth`: `1641f8c4464b9f097c9fdda5589273713f67cf59f3d909e0bd688f0cee269dca`

The local implementation uses PyTorch, NumPy, OpenCV and Pillow already present in the runtime.
