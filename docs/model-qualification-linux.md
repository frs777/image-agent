# Linux model qualification matrix

Last verified: 2026-12-07

## Lemonade catalog snapshot

The local Lemonade `2026.50.7` catalog returned 15 downloaded model records at the time of this audit:

- 10 chat-capable LLM records;
- 3 image-generation records: `SD-Turbo`, `SDXL-Turbo`, `SDXL-Base-1.0`;
- 2 upscaling records: `RealESRGAN-x4plus`, `RealESRGAN-x4plus-anime`.

The `chat` label means that a model can be called through the chat API. It does not certify instruction following, JSON correctness, Polish understanding or semantic fidelity for image-intent extraction. The CLI intentionally exposes downloaded chat models as selectable; selection is not equivalent to qualification.

## Interpreter candidates

| Model | Current qualification | Evidence / limitation |
|---|---|---|
| `Qwen2.5-1.5B-Instruct-GGUF-Q6_K` | **Qualified for current Linux Image Agent suite** | Full live interpreter suite: 12 passed (11 live cases plus one deterministic semantic-contract test). Tram case repeated 3 times, 3/3 passed. The raw model still emitted `A old`; the application narrowly normalizes `a old` to `an old` for generated prompts. |
| `Qwen3-0.6B-GGUF` | Not qualified | On the blue geometric bird request, returned `A blue geometric red fox on a white background`. The scene object and colour were not preserved. |
| `Bonsai-4B-gguf` (Q1_0) | Not qualified | On the same request, returned `A white geometric bird flying in the sky`: omitted blue and added an unrequested action. Earlier TODO records also document unstable prompt-injection behavior. |
| `TranslatePsy-AfriSLM-0.8B-Q8_0-imat` | Not qualified | Earlier recorded test did not return usable structured intent for a Polish image request and made incorrect assumptions about the operation. |
| `Qwen2-0.5B-Instruct` | Not qualified / incomplete historical test | Earlier TODO record: 10/11 passed; the palette case omitted required `input_path` and explicit `output_path`. It was not re-run in the 2026-12-07 live session. |
| Other chat-labelled models | Discovered, not qualified | No full semantic suite has been run for these candidates in this audit. Large candidates were not loaded because of current memory headroom. |

### Interpreter selection contract

- Persistent selection: `~/.config/image-agent/configure` (`[interpreter].model`).
- One-run override: `--llm ID`.
- `--list-llm` lists downloaded models labelled `chat`.
- Unknown IDs return a clear error and available choices.
- `--llm` selects the interpreter only; `--model` selects the image/upscale execution model independently.
- No model is downloaded automatically and no persistent Lemonade configuration is changed.

## Image generation candidates

| Model | Route | Live generation | Qualification |
|---|---|---|---|
| `SD-Turbo` | Lemonade `sd-cpp`, `sd-server`, Vulkan | Yes, CLI; requested 300×480; saved PNG 300×480 | Primary image-generation test model |
| `SDXL-Turbo` | Lemonade `sd-cpp`, `sd-server`, Vulkan | Yes, CLI; requested 300×480; saved PNG 300×480 | Regression backend; previous generation success preserved |
| `SDXL-Base-1.0` | Catalog/router recognizes `image` capability | Dry-run route only | No live generation: model size 6.46 GB and only about 3.4 GiB memory was available at the time; not loaded to avoid memory pressure |

Both live-tested generators used the same Polish request, Qwen2.5 interpreter and explicit 300×480 dimensions. The backend had previously returned 320×512; the application now resamples the final PNG to the exact explicit dimensions. Live subprocess CLI regression: 2 passed.

## Upscaling candidates

- Lemonade API upscaling: `RealESRGAN-x4plus` and `RealESRGAN-x4plus-anime` are dynamically discovered from the catalog. CLI live test selected `RealESRGAN-x4plus-anime` and produced a 1280×2048 PNG.
- Local Python/PyTorch Real-ESRGAN v3: bundled `realesr-general-x4v3` and WDN weights; unit inference tests passed at 2×, 3× and 4×. The local adapter is separate from Lemonade upscaling.
- Local interactive `-r -f` wizard is not yet TTY-verified; see the Linux acceptance scope.

## Runtime backend observation

At the last read-only health check, Lemonade `2026.50.7` reported:

- SDXL-Turbo: recipe `sd-cpp`, process `sd-server` from Lemonade's Vulkan path;
- Qwen2.5: recipe `llamacpp`, process `llama-server` from Lemonade's Vulkan path.

These are separate model backends. The application routes using catalog capability/recipe metadata and does not hard-code Vulkan as a universal requirement.

## Qualification policy

Do not label a model as an Image Agent interpreter solely because Lemonade marks it `chat`. A candidate must preserve operation, exact user paths, numeric values and scene semantics; return valid structured output; reject prompt injection; and pass repeated live cases. Until that matrix is complete, Qwen2.5 is the only qualified interpreter in this environment. No candidate model was downloaded or installed for this audit.
