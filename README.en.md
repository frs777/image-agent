# Image Agent

[Polska wersja](README.md)

A local, model-agnostic image agent with a basic CLI. The interpreter uses a local LLM configured in Lemonade; execution models are discovered dynamically through `GET /v1/models`. Runtime models are not included in this repository.

## Version 0.3.7 — native generation cancellation

Version 0.3.7 fixes cancellation of active image generation and refines GUI behavior.

- For the sd-cpp backend, generation uses Lemonade's native job API: the application tracks the job ID and sends a cancellation request to the backend.
- Cancellation interrupts the pending HTTP response read, requests job cancellation, and waits for backend confirmation. A missing confirmation is reported as an error rather than a successful cancellation.
- Models remain loaded after cancellation; the application does not automatically unload them.
- The Cancel button sits beside Generate image. Repository tests route default output into temporary directories instead of writing test artifacts into the user's output directory.
- The delegator plugin retains its independent version 1.0.2.

Install the GUI from a locally built wheel:

    pipx install './dist/local_image_agent-0.3.7-py3-none-any.whl[gui]'

See [CHANGELOG.md](CHANGELOG.md) for the release details.

## Version 0.3.6 — workflow fixes and generation cancellation

Version `0.3.6` improves temporary-file handling in delegated tasks and adds a cancellation control to the desktop generation workflow.

- Delegated tasks can use `--temporary-output`. Without an explicit `--output`, intermediate files are routed to `/tmp/image-agent-<request-id>/` rather than the configured persistent output directory.
- Temporary mode overrides an output path returned by the interpreter and disables automatic copying to the user's output directory.
- The GUI can request cancellation of generation and unload the models used by the current pipeline. Lemonade may finish an in-flight inference request before unloading; this is not a guaranteed immediate interruption.
- The Python wheel provides the GUI through the optional `gui` extra. The separately versioned delegator plugin package is `1.0.2`.

Install the GUI from a locally built wheel:

```bash
pipx install './dist/local_image_agent-0.3.6-py3-none-any.whl[gui]'
```

See [CHANGELOG.md](CHANGELOG.md) for the release details.

## Version 0.3.0 — desktop GUI and distribution

Version `0.3.0` adds a Qt Quick/QML desktop application alongside the existing CLI and prepares a `pipx` wheel distribution. The CLI remains independent of Qt; PySide6 is provided through the optional `gui` extra.

### Desktop interface

Launch the GUI with:

```bash
image-agent-gui
```

The GUI provides three workflows:

- **Generate** — enter a prompt, select an image-generation model and, independently, an interpreter LLM, configure model parameters, and choose the output format.
- **Upscale** — select a source image, an upscaling model (including local Real-ESRGAN v3), and a supported scale factor.
- **Convert** — select a source image and its target format.

Operations run outside the GUI's main thread. When an operation completes, its result is placed in a temporary preview area. The user can inspect the image and its metadata before choosing where to save it. Existing files are not overwritten without explicit confirmation. The GUI displays operation status, warnings, and error details. Polish and English, as well as light and dark themes, are supported.

### Install the GUI with pipx

Install the wheel with the optional `gui` extra (example for a locally built artifact):

```bash
pipx install './dist/local_image_agent-0.3.7-py3-none-any.whl[gui]'
```

After installation or upgrade, create a desktop menu entry, icon, and desktop shortcut for the current user with:

```bash
image-agent-desktop-install
```

Desktop integration writes to the user's XDG directories (application menu, Hicolor icon theme, and Desktop directory). It does not require `sudo`; the shortcut points directly to the GUI executable in the pipx environment. If `~/.local/bin` is not on `PATH`, run the integration command using its full path: `~/.local/bin/image-agent-desktop-install`.

### Command-line entry points

| Command | Purpose |
|---|---|
| `image-agent` | CLI and interactive wizard |
| `image-agent-gui` | Qt Quick/QML desktop application |
| `image-agent-desktop-install` | user-local menu entry, icon, and desktop shortcut |

See [Linux installation details](docs/installation-linux.md) and the [QML interface specification](docs/specs/2026-12-08-qml-interface-design.md).

## Installation — Linux

The project currently supports Linux and requires Python 3.14.x. The basic CLI only needs Pillow. Lemonade Server and downloaded models are a separate runtime; Image Agent does not install or start them.

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install https://github.com/frs777/image-agent/releases/download/v0.2.0/local_image_agent-0.2.0-py3-none-any.whl
```

To install from a source checkout instead:

```bash
python -m pip install .
```

Optional dependency groups:

```bash
# tests
python -m pip install -e '.[test]'

# local Real-ESRGAN v3 (`-r` / local.realesrgan_v3)
# CPU-only PyTorch (for example, on a system without CUDA):
python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch>=2.15,<3'
python -m pip install -e '.[realesrgan]'

# For a GPU, first install a PyTorch build compatible with CUDA/ROCm,
# then install the project extra:
python -m pip install -e '.[realesrgan]'

# development tools (tests, linting, wheel build)
python -m pip install -e '.[test,lint,build]'

# tests and local Real-ESRGAN (CPU-only):
python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch>=2.15,<3'
python -m pip install -e '.[test,realesrgan]'

# For a GPU: install the appropriate PyTorch build first, then:
# python -m pip install -e '.[test,realesrgan]'
```

`realesrgan` is optional and includes PyTorch, NumPy, and headless OpenCV. It is not required for Lemonade generation or local Pillow operations (resize, convert, palette, compress, inspect). The extra constrains the PyTorch version range, but does not select a CPU/GPU build, install drivers, or configure an accelerator. On Linux, the default PyPI PyTorch wheel may include a large CUDA stack; on a CPU-only machine, install the CPU build from the official PyTorch index first (command above), then install the extra. In a GPU environment, select and install a PyTorch build compatible with the accelerator before installing the extra. On Arch Linux, the system package `python-opencv` may provide the `cv2` module; in an isolated venv, use the pip extra.

The `0.2.0` release wheel bundles both Real-ESRGAN checkpoints under `share/image-agent/models/realesrgan/`; the backend discovers them automatically. A source installation requires the weight files under `models/realesrgan/`. Lemonade runtime models are not included. Missing optional Real-ESRGAN packages do not prevent the basic CLI from starting; a local upscale attempt without them returns a clear dependency error. The `0.3.0` wheel provides the desktop GUI through the optional `gui` extra; the GUI is not a mandatory dependency of the CLI.

## Supported operations

- `generate` — image generation through the Lemonade Images API.
- `upscale` — model-based operation through the Lemonade API; CLI processing with `-r` uses local Real-ESRGAN v3 in Python.
- `resize` — exact dimension changes using Pillow, without AI.
- `convert` — local format conversion.
- `palette` — local palette/color-count reduction.
- `inspect` — reads the actual dimensions, format, mode, and file size.
- `compress` — local PNG/JPEG/WEBP compression; if the requested byte limit cannot be reached, the agent saves the smallest variant it achieved and returns the `limit_not_met` status.

## Division of responsibilities

- **Local interpreter LLM** (selected from downloaded `chat` models in the wizard, by default from `~/.config/image-agent/configure`, or explicitly with `--llm`) interprets the request, selects the operation type, extracts the image description, and resolves natural-language phrasing. For `generate`, it returns an English prompt, translating from any language it supports; it does not perform file operations.
- **Python** validates the structure and parameters, converts explicitly supplied size units to bytes based on the original text, normalizes format aliases (`jpg` → `jpeg`), and performs resize, conversion, palette reduction, compression, and inspection.
- **Lemonade** performs image generation. The local Python/PyTorch backend runs Real-ESRGAN v3 for the `-r` flag, without querying the Lemonade model catalog.
- If a request is ambiguous, required data is missing, or no adapter/capability is available, the agent must not guess or execute an operation on unvalidated data.

## Running without installing the package

From the project directory:

```bash
PYTHONPATH=src python3 -m image_agent --dry-run "Inspect /full/path/to/image.png"
PYTHONPATH=src python3 -m image_agent "Resize /full/path/to/input.png to 512x512"
# Output is saved automatically to the user's pictures directory
# (for example, ~/Pictures/lemonade or ~/Obrazy/lemonade).
# An explicit path is still supported:
PYTHONPATH=src python3 -m image_agent "Resize /full/path/to/input.png to 512x512 and save as /full/path/to/output.png"

# A request can also be supplied through stdin:
echo "Inspect /full/path/to/image.png" | PYTHONPATH=src python3 -m image_agent
```

CLI input is ordinary natural language, supplied either as a single positional argument or through stdin. The former `--request "…"` option remains supported for compatibility. `--json` returns the machine-readable operation result; the intent JSON remains an internal interpreter/Python contract.

## Delegation contract

A wrapper with request/response validation is available for the `image-agent-delegator` plugin:

```bash
REQUEST_ID="$(python3 -c 'import uuid; print(uuid.uuid4())')"
PYTHONPATH=src python3 -m image_agent.delegator --request-id "$REQUEST_ID" "Inspect /full/path/to/image.png"
# After reviewing the dry run and obtaining the user's explicit approval:
PYTHONPATH=src python3 -m image_agent.delegator --request-id "$REQUEST_ID" --execute "Inspect /full/path/to/image.png"
```

Without `--execute`, the wrapper performs only `--dry-run`. It invokes the CLI using an argument array, without a shell, validates the JSON response and exit code, and returns a single envelope: `protocol_version`, `request_id`, `status`, `exit_code`, `result`, `error`. Protocol version: `1`. Statuses: `dry_run`, `completed`, `needs_selection`, `error`, `protocol_error`. Exit codes: `0` (dry run/completed), `3` (model selection), `2` (CLI error), `70` (wrapper/protocol error). Errors are not retried automatically.

The wrapper accepts one natural-language command and optional CLI parameters. It does not replace the interactive TTY wizard for a combined `-r` + `-f` operation on an existing file.

Start the interactive wizard with:

```bash
PYTHONPATH=src python3 -m image_agent
```

Direct generation from the program:

```bash
PYTHONPATH=src python3 -m image_agent "Generate a spaceship above a planet"
PYTHONPATH=src python3 -m image_agent "Generate a spaceship" --model SDXL-Turbo --width 512 --height 512 --steps 4
PYTHONPATH=src python3 -m image_agent "Generate a blue bird icon" --model SD-Turbo --width 512 --height 512 --dry-run
# Generate, locally upscale x3, denoise at 0.7, and save as WEBP:
PYTHONPATH=src python3 -m image_agent "Pink dog" -m SDXL-Turbo -W 1024 -H 1024 -n 30 -c 7.5 -f webp -r 3x -dn 0.7
# Upscale an existing file:
PYTHONPATH=src python3 -m image_agent -r 2x
# Custom AI upscale factor:
PYTHONPATH=src python3 -m image_agent -r 5.5x
# Explicitly disable AI upscale with 0x:
PYTHONPATH=src python3 -m image_agent -r 0x
PYTHONPATH=src python3 -m image_agent "Generate a retro poster" --json
# Example interpreter LLM selection:
PYTHONPATH=src python3 -m image_agent "Generate a pink dog" --llm Qwen2.5-1.5B-Instruct-GGUF-Q6_K --dry-run
# List downloaded chat models available as interpreters:
PYTHONPATH=src python3 -m image_agent --list-llm
```

Starting the CLI without arguments in a terminal opens the interactive generation wizard. First, the wizard retrieves the current list of downloaded Lemonade models tagged as `chat` and displays them for selection as the **interpreter LLM**. By default, it selects the model from the configuration if that model is available; otherwise, it selects the first model in the list. You can select a model by number or full ID. The `chat` label confirms API support, but does not guarantee interpretation quality.

Next, the wizard independently displays image-generation models and the `auto` option; Enter selects the default. With `auto`, the first compatible model in the order returned by the Lemonade catalog is selected. If only one generation model is available, it is selected automatically without asking for a number. The wizard then asks for the parameters declared in the selected model's `recipe_options`, using catalog values as defaults, and requests the prompt last. After displaying a summary, it requires explicit confirmation (`t`); Enter cancels. The wizard does not call the generator before confirmation. The `--llm NAME` parameter skips interpreter selection and uses the specified interpreter; choosing an LLM does not change the image-generation model.

In non-interactive mode, the CLI does not start the wizard or wait for input. If model selection is required, it returns `status=needs_selection`, the `available_models` list, and exit code `3`. The selection can be supplied explicitly using `--model ID`.

Generation options include `--width` (`-w`/`-W`) and `--height` (`-H`), which must be supplied together; other options are `--model` (`-m`), `--steps` (`-n`), `--cfg-scale` (`-c`), `--seed` (`-s`), `--output` (`-o`), `--json` (`-j`), and `--dry-run` (`-d`). For local Real-ESRGAN v3, `-dn`/`--denoise-strength` sets denoising strength from 0 to 1 (default: 0.5) and requires `-r`. The interpreter has a separate `--llm NAME` option, which selects a Lemonade chat model only for request interpretation; it does not change the image-generation model specified by `--model`. `--llm` accepts a full ID or an unambiguous ID prefix (for example, `Bonsai` → `Bonsai-4B-gguf`). If the model is ambiguous or unavailable, the agent reports an error and lists matching/available IDs. `--list-llm` prints downloaded models tagged by Lemonade as `chat`. Help is available through `--help` or `-h`. The application validates generation options against the selected model's `recipe_options`. An unsupported option produces a clear error; it is not silently ignored. `--output` specifies the destination file; otherwise, the default output directory is used.

## Image-processing flags

Flags can be combined in one CLI invocation with generation parameters:

```bash
image-agent "Pink dog" -m MODEL -n 30 -s 123 -W 1024 -H 1024 -c 7.5 -f webp -r 4x
```

- `-W` is an alias for generation width; `-w` and `--width` remain supported. `-H` means height.
- `-f FORMAT` sets the final file format. Supported formats are detected from the encoders available in the current Pillow installation; `jpg` and `jpe` aliases are normalized to JPEG.
- `-r PRESET` performs local AI upscale after generation or on a specified file. Supported presets are `2x`, `3x`, `4x`, `8x`, `16x`, and custom factors greater than `1x` (for example, `5x`, `5.5x`, `12x`). `-r 0x` explicitly disables upscaling.
- The backend uses `realesr-general-x4v3`: it performs one x4 reconstruction and then adjusts the result to the requested factor using the Lanczos4 filter. Factors such as `5.5x`, `8x`, and `16x` therefore mean exactly one model invocation, not a chain of successive inferences. There is no global factor limit; actual limits depend on available resources and memory controls.
- `-r` without a value opens a selection menu: default `0x` (no AI upscale), exact dimensions, `2x`, `3x`, `4x`, `8x`, `16x`, or a custom factor. An empty response selects `0x`. In the interactive file wizard, scaling is selected first. With `0x`, questions about format and source file are skipped, but a summary and final confirmation are still displayed — no processing or file changes take place. For a factor greater than `1x` (or exact dimensions), the wizard asks for the format first and then the source file, displays a preview/summary, and requests confirmation. `-f` without a value displays formats supported by Pillow only after a positive scale has been selected. `-dn`/`--denoise-strength` accepts values from 0 to 1; the default is 0.5.
- Without a prompt, `-r`, `-f`, or both flags start the source-file wizard. When `-r -f` are combined, the source path is requested only once.
- With a prompt, the generated result becomes the source for further processing; the program does not ask for an input path.
- Before a combined operation, the CLI displays a dry-run preview and requires explicit confirmation. `--dry-run` displays the plan without generating, upscaling, or saving anything.
- Results are saved to the default output directory. Existing files are not overwritten.

Examples for processing an existing image:

```bash
image-agent -r
image-agent -r 4x
image-agent -f
image-agent -f webp
image-agent -r 8x -f webp
```

## Interface language

The CLI supports two languages: Polish (default) and English. Select a language explicitly using `--lang PL` or `--lang EN` (short form: `-l PL` / `-l EN`). This option also works on its own; for example, `image-agent --help --lang EN` prints help in English without starting the wizard.

In interactive mode (starting the CLI without arguments in a terminal), the wizard asks for a language at the beginning (`Język / Language [1]:`). An empty response or `1` selects Polish; `2` selects English. If `--lang` is supplied, the language prompt is skipped and the explicit selection is respected. The selected language applies to all subsequent messages: model menus, parameter prompts, summaries, generation confirmation, validation errors, and argparse help. Machine-readable text (JSON output, flag names, result keys) remains untranslated.

In the main generation wizard, after image parameters, a scaling selection is shown (`0x`, `2x`, `3x`, `4x`, `8x`, `16x`, or a custom factor). `0x` is the default and leaves the image at its native resolution without running post-processing. A positive factor automatically processes the file just generated by Image Agent — it does not ask for a format or source path. The separate `-r` wizard remains available for scaling an external file.

The default output directory is `lemonade` inside the user's pictures directory detected through XDG (for example, `~/Obrazy/lemonade` or `~/Pictures/lemonade`). If the XDG configuration is missing, an existing `~/Obrazy` directory is preferred; otherwise, `~/Pictures` is used. If a command does not contain a destination path, the application chooses a descriptive name based on the operation and source file (for example, `source-resized-512x512.png`, `source-converted.jpg`, or `generated.png`). If a file with that name already exists, the next available name with a `-2`, `-3`, etc. suffix is selected. Existing files are never overwritten.

An explicit path supplied by the user takes priority. If it points outside the configured output directory, after a successful save the application keeps the file at that location and creates an additional copy in the output directory. The copy never overwrites an existing file; if the name collides, it receives a `-2`, `-3`, etc. suffix. Its path is returned in `details.additional_output_path`. If the explicit output is already inside the output directory, no second copy is created. `--dry-run` creates neither the main file nor a copy.

The output directory can be changed locally using the `IMAGE_AGENT_OUTPUT_DIR` environment variable.

`--dry-run` does not generate or save an image. For generation, it retrieves the Lemonade model catalog and requires an available interpreter chat model. For local file processing, it checks the local Real-ESRGAN v3 weights and parameters without running inference.

## Local configuration

The interpreter model is persistently configured in `~/.config/image-agent/configure`. The file uses TOML syntax, although it has no `.toml` extension:

```toml
[interpreter]
model = "Qwen2.5-1.5B-Instruct-GGUF-Q6_K"
```

The `model` value can be a full Lemonade model ID or an unambiguous ID prefix. The program searches only downloaded models tagged as `chat` and passes their canonical IDs to the API. Run `image-agent --list-llm` to check available models. The temporary `--llm NAME` option takes precedence over the configuration file for one invocation; it does not save changes to the file.

The `chat` label confirms chat API support, but does not guarantee interpretation quality. Quality depends on the selected model and should be evaluated in the target environment.

If the file does not exist, the existing default model `Qwen2.5-1.5B-Instruct-GGUF-Q6_K` is used. There is no need to set `IMAGE_AGENT_INTERPRETER_MODEL`.

Other environment settings:

| Variable | Default | Description |
|---|---|---|
| `IMAGE_AGENT_LEMONADE_URL` | `http://127.0.0.1:13305` | Base URL of Lemonade Server |
| `IMAGE_AGENT_OUTPUT_DIR` | User's XDG pictures directory + `/lemonade` (for example, `~/Obrazy/lemonade` or `~/Pictures/lemonade`) | Default output directory for operations that save files |
| `IMAGE_AGENT_CONNECT_TIMEOUT` | `5` | Connection timeout (seconds) |
| `IMAGE_AGENT_READ_TIMEOUT` | `120` | Response read timeout (seconds) |
| `LEMONADE_API_KEY` | unset | Optional Bearer token |

Runtime models are not distributed in this repository; downloading them into Lemonade is a separate environment setup step. Image Agent uses models exposed by the Lemonade catalog. The application does not start or restart the server and does not change the global OpenCode configuration. File paths may point outside the project directory, but must be explicitly supplied by the user; the OpenCode project subagent requires an `external_directory` approval for external directories.

## OpenCode integration

Image Agent exposes a CLI that can be invoked from OpenCode workflows. OpenCode agent configurations and private orchestration files are not part of this repository.

## Tests and quality checks

```bash
python3 -m pytest -q -rs -p no:cacheprovider
ruff check src tests
ruff check --select S src/image_agent
python3 -m compileall -q src tests
```

Local Real-ESRGAN inference tests require the `.[realesrgan]` extra; without it, three checkpoint tests are skipped while the base CLI contract tests still run. Live integration tests with a real Lemonade instance are skipped by default. They run when `IMAGE_AGENT_LIVE_TESTS=1` is explicitly set; they do not download models. Before running them, Lemonade must respond at `127.0.0.1:13305`.

The Linux CI workflow is located at `.github/workflows/ci-linux.yml`. The base job runs tests, Ruff, and a wheel build without Lemonade. A separate job checks local Real-ESRGAN with optional dependencies. Lemonade live tests are not run in CI.

## AI upscale — local Real-ESRGAN v3

The CLI `-r` flag uses the local Python backend, not the Lemonade upscale endpoint. The integration uses the official `realesr-general-x4v3` and `realesr-general-wdn-x4v3` weights in `models/realesrgan/`.

Upstream repository: https://github.com/xinntao/Real-ESRGAN
Reference script: https://github.com/xinntao/Real-ESRGAN/blob/master/inference_realesrgan.py

- The model architecture is `SRVGGNetCompact` (32 convolutional layers, PixelShuffle x4).
- The local implementation reproduces this architecture in PyTorch and loads checkpoints using `torch.load(..., weights_only=True)`.
- It does not require the `basicsr` or `realesrgan` packages; it uses the existing PyTorch, NumPy, and OpenCV installations.
- If PyTorch detects CUDA, the GPU is used; otherwise, inference runs on the CPU.
- Inference is tiled (256 px by default, with a 10 px overlap) to limit memory consumption.
- The alpha channel is scaled separately and preserved.
- `-dn 0` selects the WDN variant, `-dn 1` selects the general variant, and intermediate values linearly blend the weights of both checkpoints. Default: `0.5`.

### Scales and what they mean

The network performs x4 reconstruction. The output `outscale` parameter applies the Lanczos4 filter afterward, as in the official upstream Python script. Therefore, x2 and x3 mean the final size after x4 reconstruction and resampling, not separate networks trained natively for those scales.

| CLI preset | Model passes | Final scale relative to source |
|---|---|---:|
| `2x` | outscale 2 | 2× |
| `3x` | outscale 3 | 3× |
| `4x` | outscale 4 | 4× |
| `8x` | one x4 reconstruction, then resampling to 8× | 8× |
| `16x` | one x4 reconstruction, then resampling to 16× | 16× |

### Weights and dependencies

Model files:

- `models/realesrgan/realesr-general-x4v3.pth`
- `models/realesrgan/realesr-general-wdn-x4v3.pth`

The `0.2.0` release wheel bundles both checkpoints under `share/image-agent/models/realesrgan/`. Source installations use the files in `models/realesrgan/`. The runtime requires `torch`, `numpy`, `cv2`, and Pillow; optional dependencies are not installed automatically.

### Separation from Lemonade

The existing Lemonade `UpscaleAdapter` remains available for operations routed through the interpreter and router. The CLI `-r` flag instead uses `local.realesrgan_v3`, so scaling with this flag does not require an upscaling model in the Lemonade catalog or a running server. These are separate mechanisms.

## Current limitations

- Compression supports PNG/JPEG/WEBP output. It preserves dimensions; PNG may reduce the palette, while JPEG/WEBP test successive quality levels.
- Default output directory: `lemonade` inside the user's XDG pictures directory (for example, `~/Obrazy/lemonade` or `~/Pictures/lemonade`). If XDG configuration is missing, an existing `~/Obrazy` is preferred; otherwise, `~/Pictures` is used. An explicit path in the request overrides the default location for that task only.
- **LLM models:** availability and quality depend on the models installed in Lemonade. Verify the selected model's behavior in your environment.
- **Image size and memory (F-005):** there is no global limit on width, height, or pixel count. Generation respects only explicit hard limits imposed by the selected model/backend; `soft_pixel_cap` is a warning, not a blocking limit. Local operations dynamically check available host/container memory, and Real-ESRGAN additionally checks free CUDA memory. Metadata inspection does not decode the entire image; allocation errors are reported without automatically reducing dimensions. Resource estimates do not guarantee that a later allocation will succeed, and an external OOM kill may terminate the process without an application report. Details: `docs/image-size-resource-policy.md`.
- **SVG:** SVG input is not supported by the current Pillow/Real-ESRGAN pipeline. Rasterize SVG to PNG before use.
- **Interactive Real-ESRGAN CLI:** local 2×/3×/4× checkpoint inference passes tests, but the TTY wizard for combined `-r -f` has not been verified in an environment without an available terminal.

## Linux CI

The `.github/workflows/ci-linux.yml` workflow runs application tests, linting, and wheel builds on Ubuntu. Real-ESRGAN inference tests require separately supplied weights and are not run in CI. Lemonade live tests also require a separate environment.

## License

- **Image Agent:** MIT License. See the [`LICENSE`](LICENSE) file for details.
- **Real-ESRGAN code:** BSD 3-Clause, as stated by the [official upstream repository](https://github.com/xinntao/Real-ESRGAN) and its [license file](https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE).
- **Real-ESRGAN model weights (`.pth`):** the upstream materials reviewed do not contain a separate, unambiguous license statement for these files. The code license should not automatically be treated as confirmation of the weights' license. Verify the terms for the specific weights before redistributing them.
