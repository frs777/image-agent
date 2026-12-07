# Model discovery and capability routing — Linux acceptance

Date: 2026-12-07
Repository: `/home/frs/Projekty/image-agent`
Source: live Lemonade `/api/v1/models`, Image Agent catalog/router, and real Python CLI dry-runs.

## Live catalog

Lemonade returned 15 downloaded model records:

- 10 models labelled `chat` (all exposed by `image-agent --list-llm`).
- 3 image-generation models labelled `image`: `SD-Turbo`, `SDXL-Turbo`, `SDXL-Base-1.0`.
- 2 upscaling models labelled `upscaling` and `image`: `RealESRGAN-x4plus`, `RealESRGAN-x4plus-anime`.

Catalog and router select by live `downloaded` and `labels` metadata, not by a fixed generator list. Without an explicit generator, the router selected SD-Turbo from the catalog's available image models. Explicit `--model SDXL-Base-1.0` was accepted by CLI dry-run and routed to `lemonade.generate`.

## CLI selection and failure behavior

- `--llm Qwen3-0.6B-GGUF` selected a different downloaded chat model and completed CLI dry-run without loading or running an image generator.
- `--llm Bonsai-4B-gguf` likewise selected a different downloaded chat model and completed CLI dry-run.
- Unknown interpreter `--llm not-a-downloaded-model` returned exit code 2 and listed the 10 available downloaded chat models.
- Unknown generator `--model not-a-downloaded-image-model` returned exit code 2 with `ModelCapabilityError`, stating that a downloaded model labelled `image` is required.
- Automatic generation routing selected SD-Turbo.
- SDXL-Base-1.0 was route-tested only. No live generation was attempted: its catalog size is 6.46 GB and only about 3.4 GiB system memory was available at the time. This was a resource-protection decision, not a claim that the model fails.

## Interpreter quality qualification limitation (F-004)

The `chat` label establishes API capability, not instruction/semantic quality for Image Agent intent extraction:

- Qwen3-0.6B interpreted `blue geometric bird` as `A blue geometric red fox on a white background`.
- Bonsai-4B-gguf interpreted the same request as `A white geometric bird flying in the sky`, omitting blue and adding an unrequested action.
- The configured Qwen2.5-1.5B interpreter returned the expected `A blue geometric bird on a white background` in the same dry-run task.

Therefore, dynamic discovery and selection are verified, but these alternate models are not qualified as semantically equivalent Image Agent interpreters. The current Qwen2.5 model remains the only live-qualified interpreter in this run. Do not describe every chat-labelled model as quality-validated.

## Runtime state after testing

A final dry-run explicitly selected the configured Qwen2.5 model. Lemonade health then reported Qwen2.5 and SDXL-Turbo ready. No models were downloaded or installed, no persistent configuration was changed, and no service was restarted or stopped. All model changes were transient CLI selections.

## Conclusion

Model discovery, dynamic selection, automatic generator choice and unavailable-model errors are verified. Model output quality is model-dependent; F-004 records the observed alternate-interpreter semantic failures. SDXL-Base-1.0 remains route-verified but not live-generation-verified due available memory at test time.
