# Interactive CLI LLM interpreter selection

Date: 2026-12-07
Request: R-010
Plan: 005, contract revision 4

## Observed behavior

The interactive no-argument generation wizard selected the interpreter from the configured model setting without showing the user the current Lemonade chat-model catalog. The CLI already exposed `--list-llm` and `--llm`, but those interfaces did not provide an interactive choice during the generation wizard.

## Implemented behavior

- The interactive generation wizard queries `ImageApplication.interpreter_models()`, which returns downloaded Lemonade models marked with the `chat` capability.
- It displays the current list and accepts either a list number or an exact model ID.
- The configured interpreter is the default only when it is present in the catalog; otherwise the first available chat model is the default.
- The selected interpreter is applied only to the current run. No persistent configuration is written.
- The LLM interpreter remains independent of the image-generation model.
- Explicit `--llm` bypasses the interactive list. Non-interactive and JSON flows remain prompt-free. The local file-processing wizard does not ask for an LLM.
- An empty chat-model catalog stops the generation wizard with a clear error.
- The menu warns that Lemonade's `chat` capability label confirms API support, not semantic quality (F-004).

## Verification

- Red/green regression: the new alternate-model selection test failed before implementation because the CLI did not prompt; it passed after the change.
- CLI unit tests: `35 passed`.
- Full suite: `340 passed, 14 skipped` (the skipped tests are opt-in live tests).
- Ruff: `ruff check src tests` passed; `ruff check --select S src/image_agent` passed.
- Live read-only catalog query: `PYTHONPATH=src /tmp/image-agent-venv-core-r009-1549/bin/python -m image_agent --list-llm` exited 0 and returned ten downloaded chat-capable models, including `Qwen2.5-1.5B-Instruct-GGUF-Q6_K`.
- Unit coverage verifies alternate selection, configured-model fallback to the first available model, empty-catalog failure, and explicit `--llm` bypass.

## Boundaries

No model was downloaded, loaded, unloaded or switched. No persistent model or application configuration was changed. No service was started, stopped or restarted. The new selection path was verified with unit-level interactive input; a separate manual terminal session was not performed in this pass. The live catalog query was read-only.
