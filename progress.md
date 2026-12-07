# Progress ledger

Plan: `docs/plans/2026-11-22-image-agent-implementation-plan.md`

## Task 1 — complete

- TDD red: focused tests failed against unimplemented intent/catalog/router contracts (`NotImplementedError`); config tests exposed and then fixed the dataclass-slots default access bug.
- TDD green: focused task-1 suite — 52 passed; compileall — exit 0.
- Live read-only catalog: `/v1/models` parsed successfully; `Qwen3-0.6B-GGUF` confirmed downloaded; router selected `SD-Turbo` for generation and `RealESRGAN-x4plus` for upscale.
- Regression: test first failed because the first `image`-labelled model was an upscaler; router now excludes models labelled `upscaling` from generation.

## Task 2 — complete

- Implemented atomic no-overwrite output writing, image inspection, exact resize, format conversion and palette reduction.
- Tests cover RGB/RGBA, alpha preservation, JPEG alpha compositing, palette transparency, corrupt/missing inputs and no-overwrite behavior.
- `ImageProcessor.compress()` is implemented for PNG/JPEG/WEBP. It tests candidate encodings and saves the smallest valid result when `max_bytes` cannot be reached; application status is `limit_not_met` and reports the actual byte count.
- No default output directory was selected. Writing operations currently require an explicit output path.

## Task 3 — implementation and live image integration complete

- Implemented standard-library Lemonade HTTP client, error handling, generation adapter, upscale adapter and PNG response validation.
- Contract tests cover `/v1/models`, `/v1/chat/completions`, `/v1/images/generations`, `/v1/images/upscale`, auth header behavior, HTTP errors, invalid JSON/base64 and adapter capability checks.
- Live integration test `IMAGE_AGENT_LIVE_TESTS=1 python3 -m pytest -q tests/integration/test_lemonade_images.py` — **1 passed in 39.86s**. This exercised actual Lemonade model discovery, image generation, PNG validation/save, and AI upscale; no server restart or process termination was performed.

## Task 4 — unit implementation complete; live Qwen integration unverified

- Implemented Polish intent prompt, strict JSON parser, one repair attempt, schema validation and explicit-reference checks for input/output paths and model IDs.
- Unit tests cover all seven operation types, Markdown fences, surrounding prose, malformed/truncated JSON, invalid schema, hallucinated paths/model IDs and retry limit.
- Live Qwen remains unverified. The latest controlled run (25-second read timeout) received HTTP success but the interpreter test failed because Qwen returned an empty assistant `content` on both attempts. A separate minimal `/v1/chat/completions` probe returned a response, and a probe with the full system prompt returned malformed intent data (`output_path` as the literal string `null`). This is a model-output/reliability blocker, not a Lemonade connectivity failure. No model process was stopped or restarted.

## Task 5 — implemented; project agent discovered

- Added `ImageApplication`, `ImageTaskResult`, CLI (`--request`, `--json`, `--dry-run`), `python -m image_agent`, project agent `.opencode/agents/image-agent.md`, and README.
- Added project entry point and packaged prompt resource in `pyproject.toml`.
- OpenCode 2.3.2 / Dyrygent discovery returned `image-agent` with `mode=subagent`, metadata loaded, sourced from the project `.opencode/agents/image-agent.md`.
- TDD red phase was not separately recorded for Task 5; tests were authored before implementation and verified after implementation.

## Verification snapshot — 2026-11-22

- Final local suite `python3 -m pytest -q` — **145 passed, 2 skipped** (the two opt-in live integration tests).
- `python3 -m compileall -q src tests` — exit 0.
- `PYTHONPATH=src python3 -m image_agent --help` — exit 0.
- `pyproject.toml` parsed with `tomllib`; script and prompt package-data entries present.
- Whitespace scan across source, tests, docs and project agent — clean.
- `git diff --check` unavailable: `/home/frs/Projekty/image-agent` is not a Git repository. No repository was initialized and no commits were made.
- No packages or models installed/downloaded; no global OpenCode/Lemonade configuration changed.

## Open decisions / blockers

1. Default output directory and collision naming: not approved; explicit output path is currently required.
2. Live Qwen interpretation is not reliable yet: the latest integration run returned empty assistant content; a separate probe produced malformed intent JSON. The interpreter needs a robust prompt/response-contract adjustment and another live verification. Do not restart or kill Lemonade/model processes.

## Review notes

- A Dyrygent/OpenCode read-only reviewer inspected the earlier Task 1–4 snapshot and reported missing Task 5, missing compression, path containment, package-version alignment and minor readability issues.
- Task 5 and CLI/OpenCode files were subsequently implemented; `pyproject.toml` now matches the observed Python 3.14/Pillow 13.0.0/pytest 9.2.0 environment; the reported readability issues were simplified; explicit path references now require token-boundary matches in the user's request.
- No project-root path confinement was added: the agent must be able to process user-selected images outside this project. It does not invent paths; the OpenCode subagent asks for `external_directory` permission and shell execution. No default output directory is configured.


## Final verification — 2026-11-22

- `IMAGE_AGENT_LIVE_TESTS=1 python3 -m pytest -q tests/integration/test_lemonade_images.py` — **1 passed in 39.86s**; live generation and upscale validated through PNG output files in pytest temporary storage.
- `IMAGE_AGENT_LIVE_TESTS=1 IMAGE_AGENT_READ_TIMEOUT=25 timeout 40s python3 -m pytest -q tests/integration/test_qwen_interpreter.py` — **1 failed in 13.55s**. Qwen returned empty assistant content for the interpreter's request/retry. A separate short chat probe succeeded; the full interpreter prompt probe returned invalid intent fields. See Task 4.
- Direct `GET /v1/models` — HTTP 200; 14 model entries returned, including downloaded `Qwen3-0.6B-GGUF`, `SDXL-Turbo`, `SD-Turbo`, and both RealESRGAN variants.
- Final local suite after code and documentation updates: **145 passed, 2 skipped in 1.13s**; compileall and CLI help exited 0; package metadata checks passed; stale compression-policy text scan found no matches.

## Compression policy decision — 2026-11-22

- User selected: keep the best achieved compressed result even when `max_bytes` cannot be reached.
- The output is always saved to the explicitly requested new path; existing files are never overwritten.
- `limit_not_met` is a non-success constraint status, not a failed write: output path and actual byte count are returned.

## Interpreter responsibility split — 2026-11-22

- Added `normalization.py` as a deterministic post-processing layer after LLM intent validation.
- Python now recalculates explicit compression limits from the original user text using decimal units (KB/MB/GB) and binary units (KiB/MiB/GiB), supports Polish byte/kilobyte/megabyte/gigabyte words and decimal comma, and floors fractional byte results so the computed limit never exceeds the stated amount.
- When a request contains multiple size mentions, a uniquely marked limit (for example, "do 250 KiB") takes precedence over source-file metadata; multiple unmarked size values are rejected as ambiguous rather than guessed.
- Canonicalized supported format aliases (jpg/jpe → jpeg; png and webp remain canonical) and made an explicitly stated output format override an LLM misclassification; conflicting explicit formats are rejected.
- Updated the interpreter prompt so the LLM extracts the numeric size but does not perform unit arithmetic. Semantic classification and prompt interpretation remain with the LLM; deterministic validation and image operations remain in Python; generation/upscale remain delegated to capability-checked Lemonade adapters.
- Added regression tests for decimal/binary units, Polish units, decimal comma, format aliases, ambiguous size mentions, and preservation of model output when no explicit size unit is present.
- TDD: new normalization tests failed against the old behavior (10 failures), then focused interpreter/normalization suite passed: 31 passed.
- Full verification after implementation: 160 passed, 2 skipped; compileall, AST syntax checks and CLI --help succeeded.
- Qwen2.5-VL-7B-Instruct-Q4_K_M is present in Lemonade's downloaded model catalog (4.36 GB), but was not loaded or tested. System preflight showed about 4.5 GiB available RAM and 10 GiB swap already in use; starting a second 7B server alongside the active Qwen2.5 1.5B server could cause memory pressure or disrupt active inference. No model/server process was stopped, restarted, or reconfigured.


## Interpreter normalization hardening — 2026-11-22

- Live preflight: the already-running llama-server at `127.0.0.1:8001` was healthy and idle; it served `Qwen2.5-1.5B-Instruct-GGUF-Q6_K`. No model reload, restart, parameter change or process termination.
- A 10-case live diagnostic showed the model handled operation classification and size units, but omitted explicitly supplied destination paths in several requests and changed the generation subject from singular to plural. Prompt injection attempting `operation=delete` was rejected by the existing validation path.
- TDD added regression tests for explicit output-path recovery, conflicting destinations, quoted paths with spaces, read-only inspect behavior, and preservation of the original generation subject wording. The new tests were observed failing before the implementation changes.
- `normalization.py` now extracts destination paths only from explicit save/export cues, rejects multiple distinct destinations, and does not assign output paths to `inspect`. For recognized generation command prefixes, it preserves the descriptive phrase from the original user request rather than accepting model changes to grammatical number or subject count.
- The live interpreter integration suite now contains 10 semantic cases plus one injection rejection case. Using only the already-running Qwen2.5 1.5B Q6_K endpoint via per-process environment overrides: **11 passed in 27.43s**.
- Full local verification: **168 passed, 12 skipped**; `python3 -m compileall -q src tests` — exit 0; CLI `--help` — exit 0.
- The project default interpreter was subsequently changed in the project-local `config.py` to `Qwen2.5-1.5B-Instruct-GGUF-Q6_K`; no global configuration, model catalog, Lemonade service or OpenCode configuration was changed. No model was downloaded or installed.


## CLI natural-language interface and interpreter regression — 2026-11-22

- Public CLI input is now ordinary natural-language text: `python3 -m image_agent "..."` or stdin. The previous `--request "..."` form remains supported for compatibility. `--json` is optional output formatting only; it is not an input format and is not required by calling agents.
- OpenCode project agent and README examples now use positional natural-language input. README and design/implementation docs now identify `Qwen2.5-1.5B-Instruct-GGUF-Q6_K` as the project-local default.
- Regression cause: Qwen occasionally classified the explicit request to create a JPEG copy at a named destination as `inspect` rather than `convert`. Added a deterministic correction only when the request contains all three signals: explicit copy command, exactly one explicit output format, and an explicit destination path. A plain inspect request containing text such as `operation=convert` is not reclassified.
- TDD evidence: the new positional-CLI tests initially failed because the CLI accepted only `--request`; the new normalization regression initially failed because the explicit conversion signal was not handled. After the implementation, focused tests: **32 passed**.
- Full local suite: `python3 -m pytest -q` — **172 passed, 12 skipped**. `python3 -m compileall -q src tests` — exit 0. CLI help displays `[text]` as a positional argument.
- Live interpreter suite using the already-running Qwen2.5: `IMAGE_AGENT_LIVE_TESTS=1 python3 -m pytest -q tests/integration/test_qwen_interpreter.py` — **11 passed in 22.73s**, including the conversion regression and injection rejection.
- End-to-end CLI dry-run with the original problematic Polish request — **PASS**: `DRY RUN: convert`, adapter `local.convert`, output `/tmp/source-copy-2.jpg`, required parameters complete.
- Lemonade `/health` and model catalog returned HTTP 200; active llama-server PID 633273 was confirmed running Qwen2.5-1.5B Q6_K. No model/server was restarted, stopped, or reconfigured. No packages or models were installed/downloaded. Project directory is not a Git repository; no Git initialization or commits were performed.


## JPEG conversion runtime defect — 2026-11-22

- A real CLI conversion test exposed a second defect after operation classification was corrected: Pillow's `Image.SAVE` registry was empty in a fresh process, so `_normalize_format("jpeg")` incorrectly rejected a supported format before Pillow had initialized its save plugins.
- TDD regression: added a subprocess test that starts with an empty Pillow save registry and converts the PNG fixture to JPEG. The test failed first with `Unsupported output image format: 'jpeg'` at `_normalize_format`.
- Minimal fix: call `Image.init()` before checking `Image.SAVE`; the isolated regression and the complete `tests/unit/test_image_ops.py` suite now pass (**28 passed**).
- Real CLI E2E: sent the original Polish request to create a JPEG copy of `sample-rgb.png` at a fresh temporary destination. CLI exited 0, returned `Completed: convert`, and wrote a real JPEG (16×12, RGB, 664 bytes). Pillow reopened it and confirmed `format=JPEG`; SHA-256 of the source remained unchanged. Temporary output was removed automatically with its temporary directory.
- Latest complete local verification after this fix: `python3 -m pytest -q` — **173 passed, 12 skipped**; `python3 -m compileall -q src tests` — exit 0; CLI help — exit 0. The 12 skips are opt-in live integration tests, not failures.


## Default output directory — 2026-11-23

- User designated `/home/frs/Obrazy/lemonade` as the default output directory. Read-only preflight confirmed it exists, is owned by `frs:frs`, mode `755`, and is writable by the current user.
- TDD red: four new focused tests failed as expected because `AppConfig.output_dir` and automatic output-path selection did not exist (`AttributeError` / unexpected keyword argument).
- Implementation: added project-local `AppConfig.output_dir` default and `IMAGE_AGENT_OUTPUT_DIR` override. Preserved the prior positional order of existing `AppConfig` fields for compatibility.
- `ImageApplication` now supplies an output path only for write operations when the user did not provide one. Names are descriptive: `generated.png`, `<source>-upscaled.png`, `<source>-resized-<WxH>.<source-ext>`, `<source>-converted.<format-ext>`, `<source>-<N>-colors.png`, and `<source>-compressed.<source-ext>`. Existing paths are never overwritten; occupied names get `-2`, `-3`, etc. `inspect` remains read-only. Explicit user paths retain priority.
- The generated path is included in `--dry-run` and is not created until an operation actually writes a file.
- Focused red-green verification: the four new tests failed before implementation; after implementation `tests/unit/test_config.py tests/unit/test_application.py` — **29 passed**.
- Full local verification: `python3 -m pytest -q` — **177 passed, 12 skipped**; `python3 -m compileall -q src tests` — exit 0; CLI help — exit 0.
- Live Qwen2.5 CLI dry-run without an output path — **PASS**: classified `resize`, selected `local.resize`, and resolved `/home/frs/Obrazy/lemonade/sample-rgb-resized-512x512.png`; required parameters complete. No output file was created in the user's directory during this dry-run.
- Updated README, project OpenCode agent instructions, design specification, implementation plan, and research notes. No package/model downloads, installations, service restarts, model changes, or global configuration changes.

- Additional CLI E2E with a temporary `IMAGE_AGENT_OUTPUT_DIR`: live Qwen interpreted a natural-language resize request with no destination, wrote `sample-rgb-resized-19x17.png` automatically, and Pillow verified the saved PNG was exactly 19×17. The temporary directory was removed after verification; no test output was left in `/home/frs/Obrazy/lemonade`.
- Final post-E2E local test suite remains **177 passed, 12 skipped**. Qwen `/health` remains HTTP 200. The user output directory is writable, and `AppConfig.from_env()` resolves to the requested path.


## Real-ESRGAN research i dokumentacja skali — 2026-11-23

- Przejrzano upstream `https://github.com/xinntao/Real-ESRGAN` oraz `docs/model_zoo.md`.
- Ustalono rozróżnienie skali natywnej AI od końcowej skali obrazu: Python `--outscale` wykonuje resize po rekonstrukcji modelu; NCNN ma osobny zakres `-s` 2/3/4 i nie oferuje wszystkich funkcji Pythona.
- Zidentyfikowane warianty upstream: `RealESRGAN_x4plus`, `RealESRGAN_x2plus`, `RealESRNet_x4plus`, `realesr-general-x4v3` (także x1/x2/x3), `RealESRGAN_x4plus_anime_6B`, `realesr-animevideov3` (także x1/x2/x3). Dodatkowo upstream wspomina GFPGAN jako face enhancement, nie ogólny upscaler, i waifu2x jako punkt porównania dla anime.
- Odczyt lokalnego `GET /v1/models` (HTTP 200, 17 modeli): tylko `RealESRGAN-x4plus` i `RealESRGAN-x4plus-anime` mają capability `upscaling`; oba mają puste `recipe_options`. Pozostałe warianty z model zoo nie są obecnie widoczne w katalogu Lemonade.
- Dokumentację zaktualizowano w README, specyfikacji projektu i notatniku badawczym. Nie zmieniano kodu, promptu, konfiguracji ani modeli; niczego nie pobierano ani nie instalowano.
- Ograniczenie adaptera Lemonade pozostaje: nie wysyłać `upscale_factor`, jeśli model nie deklaruje go w kontrakcie. Poprzedni błąd E2E jest zgodny z tą walidacją; wymaga osobnego rozwiązania interpretacji domyślnej skali i potwierdzenia, czy można skomponować AI upscale z lokalnym resize.


## Tymczasowa polityka upscale 2× i przyszłe TODO — 2026-11-23

- Ustalono obejście dla pipeline'u generowania: gdy docelowy wynik ma być 2× względem bazowego planowanego rozmiaru, wygenerować obraz o połowie docelowej szerokości i wysokości, a następnie użyć obecnego AI upscalera 4×. Wynik jest 2× względem bazowego planu; nie jest to natywna rekonstrukcja AI 2×.
- Nie wymuszać `upscale_factor=2` w obecnym adapterze Lemonade, który nie deklaruje tej opcji.
- TODO: zbadać możliwość udostępnienia `RealESRGAN_x2plus` lub `realesr-general-x4v3` w Lemonade; alternatywnie dodać osobny adapter Pythonowego Real-ESRGAN z `--outscale`.
- Zapisano tę politykę i TODO w README oraz design spec. Nie zmieniano kodu, konfiguracji, modeli ani serwera; niczego nie pobierano ani nie instalowano.

## Korekta promptu Qwen dla stałego AI upscale 4x — 2026-11-23

- Zmieniono `src/image_agent/prompts/intent_system.md`: aktualne modele RealESRGAN w Lemonade wykonują natywnie 4x; dla operacji `upscale` interpreter ma zwracać `operation` i `input_path` (oraz `output_path`, jeśli użytkownik go poda), bez `upscale_factor`. Reguła obowiązuje również wtedy, gdy użytkownik jawnie napisze `4x`; Lemonade wybiera natywną skalę modelu.
- Zaktualizowano przykład promptu dla AI upscale, aby nie zawierał `upscale_factor`.
- Dodano test jednostkowy sprawdzający obecność instrukcji stałego 4x i zakaz pola `upscale_factor` w promptcie.
- Zaktualizowano live test Qwen: przypadek upscale bez jawnej skali oczekuje `upscale_factor=None`.
- Test promptu: 1 passed. Live Qwen upscale semantic test: 1 passed.
- Pełny zestaw: 178 passed, 12 skipped. Pełny zestaw live Qwen: 11 passed.
- CLI E2E na istniejącym obrazie 512x512: Qwen zwrócił poprawny intent bez `upscale_factor`; `RealESRGAN-x4plus` zakończył operację, zapisano PNG 2048x2048 (10 022 975 B). Wynik: PASS.
- Zmiany ograniczono do promptu i testów oraz tego wpisu postępu. Nie zmieniano logiki adaptera, konfiguracji ani modeli; nie restartowano usług.

## Interpreter hardening — 2026-11-23

- Added explicit `temperature=0.0` to interpreter chat completions and Lemonade client request payload; validates the supported range `0.0..2.0`. This makes structured intent parsing deterministic by default; it does not replace input/output validation.
- Added fail-closed handling for unsupported `operation` values. An unsupported operation such as `delete` now raises immediately instead of being sent through the repair retry, where the model could transform the injected request into an unrelated but allowed operation.
- Fixed explicit path matching when a path is followed by sentence punctuation (e.g. `/tmp/safe.png.`), without allowing path-prefix matches such as `/tmp/a.png.backup`.
- Removed the hardcoded Qwen name from the generic interpreter error; it now reports the selected interpreter model ID.
- TDD: new tests were observed failing first for unsupported-operation retry, sentence-period path matching, and temperature request support; implementation then made them pass.
- Verification: unit suite **179 passed**; live Bonsai interpreter suite **11 passed**; prompt-injection case repeated separately **5/5 passed**; `compileall` passed.
- Test model: `Bonsai-4B-gguf`, `ctx_size=4096`; temperature was explicitly transmitted as 0.0 by the agent. No packages/models were downloaded and no Lemonade server restart occurred.


## 2026-11-23 — wdrożenie CLI: wybór modelu i parametry generowania

- Rozbudowano istniejące CLI (bez tworzenia drugiego interfejsu): `--model`, `--width`, `--height`, `--steps`, `--cfg-scale`, `--seed`, `--output`, `--dry-run`, `--json`.
- `ImageApplication.run()` przyjmuje opcjonalne nadpisania z CLI; logika operacji pozostaje w warstwie aplikacyjnej.
- Routing generowania nie wybiera arbitralnie pierwszego modelu, gdy dostępne są co najmniej dwa generatory. Zwraca `needs_selection` i listę `available_models`; interaktywny CLI pyta o wybór, tryb JSON/nieinteraktywny nie blokuje procesu (kod wyjścia 3).
- Adapter generowania waliduje jawnie podane parametry względem `model.recipe_options`; nieobsługiwane parametry są odrzucane także w dry-run.
- Odczyt lokalnego `GET /v1/models` (2026-11-23) potwierdził dla SD-Turbo i SDXL-Turbo opcje `width`, `height`, `steps`, `cfg_scale`; `seed` nie jest deklarowany przez żaden z tych dwóch modeli.
- TDD: testy najpierw dodane i uruchomione na czerwono; następnie implementacja. Aktualnie przechodzą testy obszaru CLI/router/application oraz adaptera generowania. Pełna regresja i test CLI na działającym Lemonade są kolejnym krokiem.


### Weryfikacja CLI — wynik końcowy tej iteracji

- Pełna regresja: **191 passed, 12 skipped**.
- `python3 -m compileall -q src tests`: passed.
- `PYTHONPATH=src python3 -m image_agent --help`: passed.
- Live CLI dry-run z `--model SDXL-Turbo --width 512 --height 512 --steps 4`: passed; aplikacja rozpoznała operację `generate`, wybrała wskazany model i wyliczyła ścieżkę wyjściową bez zapisu obrazu.
- Live CLI bez `--model` w trybie JSON: poprawnie zwrócił `status=needs_selection`, `available_models=[SD-Turbo, SDXL-Turbo]` i kod wyjścia `3`.
- Live `GET /v1/health` potwierdził SD-Turbo `ready` oraz interpreter `Qwen3VL-4B-Instruct-Q4_K_M` `busy/in_use`. Nie wykonano realnego generowania obrazu ani przełączania/zatrzymywania modeli, aby nie zakłócić aktywnego inference. Pełny live E2E generowania pozostaje otwarty.
- `python3 -m pip check` zwrócił wiele konfliktów/zależności brakujących w globalnym środowisku Pythona (m.in. pakiety niezwiązane z image-agent); nie instalowano ani nie aktualizowano żadnych pakietów. Testy projektu i kompilacja przechodzą.


## Interaktywny kreator CLI — 2026-11-24

- Uruchomienie bez argumentów w terminalu uruchamia kreator generowania; prompt jest pytany na końcu, po wyborze modelu i jego parametrów.
- Lista modeli pochodzi z bieżącego `GET /v1/models` przez warstwę aplikacji. Wyświetlane są wyłącznie pobrane modele z capability `image`, z wyłączeniem modeli oznaczonych `upscaling`.
- Przy wielu modelach wybór ma numerowane pozycje i dodatkowe `auto` jako domyślną opcję Enter. `auto` wybiera pierwszy zgodny model w kolejności katalogu Lemonade; przy jednym modelu wybór jest automatyczny.
- Wymiary, steps, CFG Scale i seed są pytane wyłącznie wtedy, gdy wybrany model deklaruje daną opcję. Wartości domyślne pochodzą bezpośrednio z `recipe_options`; w bieżącym katalogu SD-Turbo i SDXL-Turbo deklarują width=512, height=512, steps=4, cfg_scale=1.0, bez seed.
- Po promptcie kreator pokazuje podsumowanie. Generowanie rozpoczyna się dopiero po wpisaniu `t`; Enter i pozostałe odpowiedzi anulują operację. Anulowanie nie wywołuje aplikacji wykonawczej.
- Zachowano nieinteraktywną ścieżkę argumentów/JSON. Tryb JSON bez promptu nie uruchamia kreatora.
- TDD: trzy nowe testy najpierw nie przechodziły z powodu braku kreatora i metody katalogu; po implementacji testy CLI/aplikacji: **34 passed**.
- Rzeczywistego generowania obrazu nie uruchamiano w tej iteracji. Zweryfikowano tylko katalog modeli; brak testu E2E generacji oznacza, że nie deklarujemy potwierdzonego zapisu obrazu przez nowy kreator.


- Dodatkowa kontrola trybu `--json`: uruchomienie bez requestu w terminalu kończy się błędem argumentów zamiast blokować się na odczycie stdin.
- Końcowa weryfikacja po tej poprawce: `python3 -m pytest -q` — **195 passed, 12 skipped**; `python3 -m compileall -q src tests` — exit 0; kontrola końcowych białych znaków nie wykazała nowych problemów w kodzie (jedyny wynik to istniejący podział wiersza Markdown w README).
- Katalog Lemonade został odczytany; wykryto SD-Turbo i SDXL-Turbo jako pobrane generatory. Nie uruchamiano rzeczywistej generacji i nie ingerowano w działające modele/usługi.


## Aliasy krótkie CLI — 2026-11-24

- Dodano krótkie aliasy: `-m/--model`, `-w/--width`, `-H/--height`, `-n/--steps`, `-c/--cfg-scale`, `-s/--seed`, `-o/--output`, `-j/--json`, `-d/--dry-run`.
- `-h/--help` zapewnia standardowo argparse; dodano test potwierdzający `-h`.
- TDD: nowy test aliasów najpierw nie przechodził (argparse zgłaszał nieznane argumenty); po dodaniu aliasów oba testy skrótów przechodzą.
- Tłumaczenia PL→EN zlecono przez Dyrygenta jako zadanie tylko do odczytu. Dyrygent utworzył sesję potomną, ale zakończyła się statusem `failed`, bez wiadomości ani diffów. Nie ma zweryfikowanego wyniku tłumaczenia; nie zastępuję go własnym tłumaczeniem, ponieważ użytkownik wyraźnie zlecił użycie agentów.
- Wybór języka interfejsu (polski/angielski) i lokalizacja pomocy pozostają niezaimplementowane do czasu uzyskania wyniku agenta lub zgody na inne źródło tłumaczenia.
