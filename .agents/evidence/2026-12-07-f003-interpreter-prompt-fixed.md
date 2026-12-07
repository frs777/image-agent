# F-003 — generation prompt semantics and article correction verified

Date: 2026-12-07
Repository: `/home/frs/Projekty/image-agent`
Target: Linux; local Lemonade Qwen interpreter; Python CLI interpretation pipeline.

## Reproduction

The original live regression expected one exact English sentence. Qwen returned `A old red tram running through a rainy Kraków night`; this differed lexically from the expected sentence and contained the grammatical error `A old`. After adding explicit grammatical-English and a/an guidance to the system prompt, the live model still returned `A old red tram traveling through rainy Krakow at night`. The model's compliance with the prompt instruction was therefore insufficient to resolve the known article defect on its own.

## Correction

- The brittle exact-sentence assertion was replaced by a semantic contract requiring a tram, red colour, old/aged/vintage age descriptor, rain, Krakow/Kraków and night/evening, while explicitly rejecting `a old`.
- The deterministic semantic-contract test now runs in the default suite; only tests that actually call the live model are opt-in.
- `intent_system.md` now requires natural, grammatical English, correct a/an selection, and proofreading without changing scene meaning or attributes.
- `normalize_intent` applies a narrow correction only to generated prompts: `a old` becomes `an old` (case preserved). It does not rewrite other wording, other operations or unrelated articles. The semantic assertion evaluates the final normalized intent returned to the CLI.
- Existing operation allowlisting, JSON schema validation, exact path reference checks and prompt-injection rejection remain in place.

## Verification

- RED: the new prompt-contract unit test failed before the system-prompt requirement was added.
- RED: the new article-normalization tests failed before the deterministic correction was implemented.
- Focused unit tests: `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider tests/unit/test_normalization.py tests/unit/test_interpreter.py` — **58 passed**.
- Semantic helper test in the default integration test module — **1 passed** (not skipped).
- Live tram interpretation regression repeated three times after the article correction — **3/3 passed**.
- Full live Qwen interpreter suite: `IMAGE_AGENT_LIVE_TESTS=1 PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -rs -p no:cacheprovider tests/integration/test_qwen_interpreter.py` — **12 passed**.
- Full default suite: `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -rs -p no:cacheprovider` — **304 passed, 14 skipped**. Remaining skips are opt-in Lemonade generation/upscale and live Qwen cases.
- Ruff on the changed F-003 Python files — **All checks passed**.

## Resolution boundary

F-003 is verified for the current known grammar defect and the required tram-scene semantics. The Qwen model itself continued to emit `A old` even after prompt guidance; the application fixes that exact unambiguous article error deterministically. This does not claim general-purpose English grammar correction for arbitrary prompts. The semantic test deliberately accepts meaningful wording variation instead of requiring a single exact sentence.

No dependency/model was installed or downloaded, no persistent configuration or service lifecycle action occurred, and no existing user image was overwritten. No push, publication or deployment was performed.
