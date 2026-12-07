# Image Agent — plan implementacji

> **Dla agentów wykonawczych:** Realizuj zadania kolejno, małymi porcjami, zgodnie z cyklem test-first. Każde zadanie ma własny zestaw testów i bramkę weryfikacyjną. Nie wykonuj commitów.

**Cel:** Zbudować lokalnego, natywnego subagenta OpenCode do pracy z obrazami, który interpretuje polskie polecenia przez Qwen2.5-1.5B-Instruct-GGUF-Q6_K, dynamicznie wykrywa możliwości modeli Lemonade i bezpiecznie wykonuje generowanie, upscale AI oraz lokalne operacje na plikach graficznych.

**Architektura:** Kod Pythona zostanie podzielony na warstwę domenową i walidację zamiaru, dynamiczny katalog modeli, router zdolności, klienta HTTP Lemonade, osobne adaptery generowania i upscale oraz niezależny moduł przetwarzania obrazów. OpenCode otrzyma projektowy plik agenta, który uruchamia CLI projektu; nie powstanie dodatkowy MCP ani osobny runtime agenta.

**Technologie:** Python 3.14.10, pytest 9.2.0, Pillow 13.0.0, standardowa biblioteka HTTP/JSON, lokalny Lemonade Server API 2026.47.1, OpenCode v2.3.2, Markdown.

## Ograniczenia globalne

- Projekt: `/home/frs/Projekty/image-agent/`.
- Agent ma być natywnym subagentem OpenCode, a nie osobną aplikacją-agentową ani serwerem MCP.
- Interpreter poleceń: lokalny model Lemonade o ID `Qwen2.5-1.5B-Instruct-GGUF-Q6_K`. Nie zmieniać modelu głównego OpenCode.
- Domyślny adres Lemonade: `http://127.0.0.1:13305`; adres i timeouty muszą być konfigurowalne lokalnie, bez zapisywania sekretów w repozytorium.
- Modele graficzne wykrywać dynamicznie przez `GET /v1/models`. Nie kodować stałej listy modeli jako katalogu wykonawców.
- Model można skierować do operacji wyłącznie, gdy jego etykiety i przetestowany adapter potwierdzają daną zdolność. Dla generowania wymagaj etykiety `image`; dla upscale wymagaj etykiety `upscaling`. Sama obecność modelu nie wystarcza.
- Wykonawca może użyć wyłącznie modeli oznaczonych jako pobrane (`downloaded: true`). Nie wolno inicjować pobierania modelu ani zależności. Nie używać `show_all=true` jako źródła wykonawców.
- Przykłady katalogu z pierwszego pomiaru: `SD-Turbo`, `SDXL-Turbo`, `RealESRGAN-x4plus`, `RealESRGAN-x4plus-anime`; pierwotnie badany interpreter: `Qwen3-0.6B-GGUF`. To dane historyczne, nie zamknięta lista ani wartości do zakodowania na stałe.
- Kontrakty API potwierdzone w lokalnej dokumentacji Lemonade 2026.47.1:
  - `GET /v1/models`: odpowiedź zawiera `data[]`, w tym `id`, `labels`, `recipe`, `downloaded`, `checkpoints`, `recipe_options`.
  - `POST /v1/chat/completions`: pola wymagane `model`, `messages`; pole `stream` jest opcjonalne. Używać `stream: false`.
  - `POST /v1/images/generations`: wymagane `model`, `prompt`; opcjonalne `size`, `n`, `response_format`, `steps`, `cfg_scale`, `seed`. Dokumentacja wskazuje `b64_json` jako obsługiwany format odpowiedzi.
  - `POST /v1/images/upscale`: wymagane `image` (base64 PNG), `model`; opcjonalne `upscale_factor` dla obsługiwanych modeli. Odpowiedź zawiera `data[].b64_json`.
- Nie zakładać, że wszystkie modele obrazu obsługują identyczne opcje. Przekazywać tylko parametry dopuszczone przez kontrakt danego adaptera; nieznane opcje zgłaszać, nie ignorować.
- Generowanie obrazu i upscale AI są oddzielnymi operacjami. Zwykły resize nie może wywoływać modelu AI.
- Operacje lokalne: dokładny resize, konwersja formatu, inspekcja, ograniczenie palety/kolorów i redukcja rozmiaru pliku.
- Wynik zawsze trafia do nowej ścieżki. Istniejący plik nie może zostać nadpisany bez osobnej zgody użytkownika.
- Nie usuwać plików źródłowych ani wyników. Nie wykonywać destrukcyjnych operacji porządkowych.
- Nie instalować pakietów, modeli ani narzędzi. Pillow 13.0.0 i pytest 9.2.0 są obecnie dostępne; przed implementacją zależności należy ponownie sprawdzić.
- Nie zmieniać globalnej konfiguracji OpenCode, modelu głównego, istniejącego `image-studio`, konfiguracji Lemonade ani zainstalowanych modeli.
- Agent OpenCode pozostaje artefaktem projektowym. Nie kopiować go do konfiguracji globalnej i nie aktywować globalnie bez odrębnej zgody.
- Nie inicjalizować repozytorium Git i nie wykonywać commitów. Stan na etapie planowania: katalog projektu nie jest repozytorium Git.
- Nie twierdzić, że test integracyjny przeszedł, jeśli go nie uruchomiono. Testy sieciowe i generatywne oznaczyć osobno od testów jednostkowych.

---

## Zadania implementacyjne

### Zadanie 1: Szkielet pakietu, kontrakt zamiaru, katalog modeli i router zdolności

**Pliki:**
- Utworzyć: `pyproject.toml`
- Utworzyć: `src/image_agent/__init__.py`
- Utworzyć: `src/image_agent/config.py`
- Utworzyć: `src/image_agent/intent.py`
- Utworzyć: `src/image_agent/models.py`
- Utworzyć: `src/image_agent/catalog.py`
- Utworzyć: `src/image_agent/router.py`
- Utworzyć: `tests/unit/test_intent.py`
- Utworzyć: `tests/unit/test_catalog.py`
- Utworzyć: `tests/unit/test_router.py`

**Interfejsy:**
- `ImageOperation`: enum wartości `generate`, `upscale`, `resize`, `convert`, `palette`, `compress`, `inspect`.
- `ImageIntent`: typowany obiekt z polami: `operation`, `prompt`, `input_path`, `output_path`, `width`, `height`, `format`, `max_bytes`, `colors`, `model_id`, `steps`, `cfg_scale`, `seed`, `upscale_factor`. Pola niepotrzebne dla danego zadania pozostają opcjonalne.
- `ModelInfo`: `id`, `labels`, `recipe`, `downloaded`, `recipe_options` oraz zachowane pola źródłowe, których nie trzeba interpretować.
- `ModelCatalog.from_api_payload(payload)` parsuje odpowiedź Lemonade `/v1/models`; `ModelCatalog.models_for(capability)` zwraca wyłącznie pobrane modele z potwierdzoną etykietą.
- `CapabilityRouter.select(operation, catalog, requested_model=None)` zwraca model i identyfikator adaptera albo jednoznaczny błąd braku obsługi.
- Konfiguracja: bazowy URL Lemonade, ID modelu interpretera, domyślny katalog wynikowy (`/home/frs/Obrazy/lemonade`) i timeouty. Domyślne wartości zgodne ze specyfikacją; nadpisywanie przez zmienne środowiskowe (`IMAGE_AGENT_OUTPUT_DIR` dla katalogu wynikowego).

- [x] **Krok 1: Dodaj testy kontraktu przed implementacją**

Testy muszą sprawdzać:
- poprawne parsowanie wszystkich siedmiu typów operacji;
- odrzucenie nieznanego typu operacji i niepoprawnych typów danych;
- zachowanie opcjonalnych pól bez wymyślania wartości domyślnych;
- parsowanie odpowiedzi z wieloma modelami, pustym `data`, brakującymi polami opcjonalnymi i niepoprawnym typem `labels`;
- odfiltrowanie modeli z `downloaded: false`;
- rozróżnienie `image` i `upscaling`;
- brak automatycznego wyboru modelu bez odpowiedniej etykiety;
- błąd, gdy wskazany przez użytkownika model nie obsługuje żądanej operacji;
- niezmienność listy modeli po ponownym pobraniu katalogu (brak globalnego cache wymuszającego starą listę).

- [x] **Krok 2: Uruchom testy i potwierdź oczekiwaną porażkę**

Uruchom: `python3 -m pytest -q tests/unit/test_intent.py tests/unit/test_catalog.py tests/unit/test_router.py`

Oczekiwane: testy nie przejdą, ponieważ pakiet i kontrakty jeszcze nie istnieją.

- [x] **Krok 3: Zaimplementuj minimalny kontrakt i routing**

Zdefiniuj typy domenowe, jawne parsowanie i walidację. Nie mapuj nieznanych etykiet na znane zdolności. Nie zakładaj, że `recipe` lub nazwa modelu sama w sobie potwierdza możliwość wykonania operacji. Dla generowania użyj etykiety `image`; dla upscale `upscaling`. Wybór po ID użytkownika ma pierwszeństwo tylko wtedy, gdy model przechodzi tę samą kontrolę zdolności i pobrania.

- [x] **Krok 4: Potwierdź testy jednostkowe**

Uruchom: `python3 -m pytest -q tests/unit/test_intent.py tests/unit/test_catalog.py tests/unit/test_router.py`

Oczekiwane: wszystkie testy tego zestawu przechodzą.

- [x] **Krok 5: Sprawdź jakość pakietu**

Uruchom: `python3 -m compileall -q src tests`

Oczekiwane: brak błędów składni i kompilacji.

### Zadanie 2: Bezpieczny zapis i lokalne operacje graficzne
> **Stan 2026-11-22:** kompletne. Kompresja PNG/JPEG/WEBP działa; gdy limit bajtów jest nieosiągalny, agent zapisuje najmniejszy poprawny wariant i raportuje `limit_not_met`. Potwierdzone testami: zachowanie alfa PNG, brak nadpisywania, błędne limity i formaty stratne.


**Pliki:**
- Utworzyć: `src/image_agent/storage.py`
- Utworzyć: `src/image_agent/image_ops.py`
- Utworzyć: `tests/unit/test_storage.py`
- Utworzyć: `tests/unit/test_image_ops.py`
- Utworzyć: `tests/fixtures/images/` z małymi, własnymi fixture PNG/JPEG

**Interfejsy:**
- `ImageInspector.inspect(path)` zwraca faktyczne `width`, `height`, `format`, `mode`, `file_size_bytes`.
- `ImageProcessor.resize(input_path, output_path, width, height)` zapisuje dokładne wymiary.
- `ImageProcessor.convert(input_path, output_path, output_format)` konwertuje format.
- `ImageProcessor.quantize(input_path, output_path, colors)` ogranicza paletę/liczbę kolorów.
- `ImageProcessor.compress(input_path, output_path, max_bytes)` redukuje rozmiar pliku bez zmiany źródła i raportuje, czy limit osiągnięto.
- `OutputWriter.write_new(path, bytes)` tworzy plik bez nadpisania istniejącego celu.

- [x] **Krok 1: Dodaj testy, które początkowo nie przejdą**

Testy obejmują:
- resize do dokładnych wymiarów, także proporcji zmienionych względem źródła;
- konwersję RGB/RGBA do formatów z różnymi wymaganiami trybu kolorów;
- ograniczenie liczby kolorów do żądanej wartości;
- inspekcję wymiarów, formatu, trybu i rozmiaru rzeczywistego pliku;
- kompresję, gdy da się osiągnąć limit, oraz zapis najmniejszego uzyskanego wariantu i jawny status `limit_not_met`, gdy limit jest niemożliwy;
- brak nadpisania istniejącego pliku;
- obsługę nieistniejącego pliku wejściowego, uszkodzonego obrazu, nieobsługiwanego formatu i błędnych wymiarów;
- zachowanie pliku źródłowego po każdej operacji.

- [x] **Krok 2: Zweryfikuj porażkę testów**

Uruchom: `python3 -m pytest -q tests/unit/test_storage.py tests/unit/test_image_ops.py`

Oczekiwane: testy nie przejdą z powodu braku implementacji.

- [x] **Krok 3: Zaimplementuj operacje lokalne**

Użyj Pillow, które jest obecnie zainstalowane. Nie dodawaj automatycznej instalacji. Dobierz bezpieczne konwersje trybów kolorów, zachowaj przezroczystość tam, gdzie format docelowy ją obsługuje. Kompresja ma zakończyć się raportem rzeczywistego rozmiaru; jeśli limit nie został osiągnięty, zapisz najmniejszy poprawny wariant i zwróć status `limit_not_met`. Zapis ma być atomowy, ale bez zastępowania istniejącego celu.

- [x] **Krok 4: Zweryfikuj testy jednostkowe**

Uruchom: `python3 -m pytest -q tests/unit/test_storage.py tests/unit/test_image_ops.py`

Oczekiwane: wszystkie testy tego zestawu przechodzą.

- [x] **Krok 5: Sprawdź regresję i składnię**

Uruchom: `python3 -m pytest -q tests/unit` oraz `python3 -m compileall -q src tests`

Oczekiwane: wszystkie dotychczasowe testy jednostkowe przechodzą.

### Zadanie 3: Klient Lemonade i adaptery generowania oraz upscale
> **Stan 2026-11-22:** testy jednostkowe klienta i adapterów przechodzą. Kontrolowany test live generowania, walidacji PNG i AI upscale zakończony powodzeniem: 1 passed in 39.86s. Nie restartowano Lemonade.


**Pliki:**
- Utworzyć: `src/image_agent/lemonade.py`
- Utworzyć: `src/image_agent/adapters/__init__.py`
- Utworzyć: `src/image_agent/adapters/generation.py`
- Utworzyć: `src/image_agent/adapters/upscale.py`
- Utworzyć: `tests/unit/test_lemonade_client.py`
- Utworzyć: `tests/unit/test_generation_adapter.py`
- Utworzyć: `tests/unit/test_upscale_adapter.py`
- Utworzyć: `tests/integration/test_lemonade_images.py`

**Interfejsy:**
- `LemonadeClient.get_models()` wywołuje `GET /v1/models` i zwraca surowy payload do katalogu.
- `LemonadeClient.chat_completion(model, messages)` wywołuje `POST /v1/chat/completions` z `stream: false`.
- `LemonadeClient.generate_image(model, prompt, options)` wywołuje `POST /v1/images/generations`.
- `LemonadeClient.upscale_image(model, png_bytes, options)` wywołuje `POST /v1/images/upscale`.
- `GenerationAdapter.execute(intent, model)` dekoduje `data[].b64_json` i przekazuje PNG do bezpiecznego zapisu.
- `UpscaleAdapter.execute(intent, model)` przyjmuje plik źródłowy, koduje obraz jako base64 PNG, wywołuje upscale i zapisuje odpowiedź.
- Adaptery nie znają nazw konkretnych modeli. ID modelu pochodzi z katalogu i routera.

- [x] **Krok 1: Dodaj testy kontraktowe klienta i adapterów**

Testy z mockowanym transportem HTTP sprawdzają:
- dokładne metody, ścieżki i pola JSON dla czterech endpointów;
- nagłówek Bearer wyłącznie wtedy, gdy skonfigurowano klucz;
- poprawną obsługę odpowiedzi `data[].b64_json`, błędnego base64, pustej listy wyników i niepoprawnego JSON;
- przekazywanie wyłącznie parametrów wspieranych przez kontrakt;
- generation: `model`, `prompt`, opcjonalne `size`, `n`, `response_format`, `steps`, `cfg_scale`, `seed`;
- upscale: `image`, `model`, opcjonalne `upscale_factor`;
- mapowanie błędów HTTP 400/404/409/500 na diagnostykę zawierającą endpoint i status, ale bez sekretów;
- timeout, odmowę połączenia i niepoprawny typ odpowiedzi;
- zakaz wywołania adaptera, jeżeli model nie jest pobrany lub nie ma odpowiedniej etykiety;
- zachowanie źródła i brak nadpisania celu.

- [x] **Krok 2: Potwierdź porażkę testów**

Uruchom: `python3 -m pytest -q tests/unit/test_lemonade_client.py tests/unit/test_generation_adapter.py tests/unit/test_upscale_adapter.py`

Oczekiwane: testy nie przejdą z powodu braku klienta i adapterów.

- [x] **Krok 3: Zaimplementuj klienta i adaptery**

Użyj udokumentowanych endpointów API Lemonade 2026.47.1. Klient nie może automatycznie restartować serwera, pobierać modeli ani zmieniać ich opcji. Nie wykonuj `GET /v1/models?show_all=true` w celu wyszukania wykonawców. W przypadku `downloaded: false` zwróć odmowę przed POST. Generation API jest oznaczone w dokumentacji jako częściowo dostępne; adapter musi zwracać rzeczywisty błąd backendu, a nie maskować go fallbackiem. Upscale API jest oznaczone jako w pełni dostępne, ale błędy backendu nadal muszą być raportowane.

- [x] **Krok 4: Potwierdź testy jednostkowe**

Uruchom: `python3 -m pytest -q tests/unit/test_lemonade_client.py tests/unit/test_generation_adapter.py tests/unit/test_upscale_adapter.py`

Oczekiwane: wszystkie testy jednostkowe klienta i adapterów przechodzą.

- [x] **Krok 5: Uruchom kontrolowane testy integracyjne**

Weryfikacja: `IMAGE_AGENT_LIVE_TESTS=1 python3 -m pytest -q tests/integration/test_lemonade_images.py` — 1 passed in 39.86s.

Uruchom: `IMAGE_AGENT_LIVE_TESTS=1 python3 -m pytest -q -m integration tests/integration/test_lemonade_images.py`

Oczekiwane: testy sprawdzają pobranie katalogu, jedną generację testowego obrazu i jeden upscale do katalogu tymczasowego, po czym weryfikują faktyczny format i wymiary. Testy są pomijane bez zmiennej `IMAGE_AGENT_LIVE_TESTS=1`; nie mogą pobierać modeli. W razie braku dostępności danego modelu test ma zakończyć się jawnym `skip` z powodem, a nie fałszywym sukcesem.
### Zadanie 4: Interpreter polskich poleceń przez Qwen2.5-1.5B-Instruct-GGUF-Q6_K
> **Stan 2026-11-22:** testy jednostkowe interpretera przechodzą. Aktualny interpreter Qwen2.5-1.5B Q6_K przeszedł pełną serię live 11/11 (semantyka siedmiu operacji, ścieżki i parametry oraz odrzucenie prompt injection). Wcześniejsze timeouty dotyczyły Qwen3-0.6B, który nie jest już domyślnym modelem.


**Pliki:**
- Utworzyć: `src/image_agent/interpreter.py`
- Utworzyć: `src/image_agent/prompts/intent_system.md`
- Utworzyć: `tests/unit/test_interpreter.py`
- Utworzyć: `tests/integration/test_qwen_interpreter.py`

**Interfejsy:**
- `IntentInterpreter.interpret(user_text, catalog)` zwraca zwalidowany `ImageIntent`.
- Interpreter wywołuje `LemonadeClient.chat_completion` z modelem skonfigurowanym jako `Qwen2.5-1.5B-Instruct-GGUF-Q6_K`.
- Prompt systemowy wymaga wyłącznie jednego obiektu JSON zgodnego z polami `ImageIntent`; nie przyjmuje od modelu poleceń powłoki, kodu ani arbitralnych ścieżek systemowych.
- Walidacja i routing są wykonywane w Pythonie, nie przez model.

- [x] **Krok 1: Dodaj testy dla odpowiedzi interpretera**

Przypadki:
- polskie polecenia dla generate, upscale, resize, convert, palette, compress i inspect;
- odpowiedź JSON z poprawnym zamiarem;
- JSON otoczony blokiem Markdown, dodatkowym tekstem, ucięty JSON, niepoprawny JSON i nieznana operacja;
- brak wymaganego promptu/ścieżki wejściowej dla danego typu operacji;
- nieobsługiwane pole i niepoprawny typ wartości;
- model zwraca nieznane ID modelu albo parametry, których adapter nie wspiera;
- ponowienie parsowania maksymalnie jeden raz, a po drugiej niepoprawnej odpowiedzi kontrolowany błąd;
- odpowiedź modelu nie może spowodować wykonania komendy systemowej ani samodzielnej zmiany ścieżki wyjściowej po walidacji.

- [x] **Krok 2: Potwierdź porażkę testów**

Uruchom: `python3 -m pytest -q tests/unit/test_interpreter.py`

Oczekiwane: testy nie przejdą, ponieważ interpreter jeszcze nie istnieje.

- [x] **Krok 3: Zaimplementuj prompt, parser i walidator**

Nie zakładaj obsługi `response_format: json_object`, ponieważ nie została potwierdzona w kontrakcie używanym w tym projekcie. Użyj zwykłego `chat/completions` z `stream: false`, a następnie ścisłego parsowania i walidacji. Dozwolona jest jedna próba naprawczego ponowienia przez Qwen; nie wykonuj operacji na podstawie niezwalidowanej odpowiedzi.

- [x] **Krok 4: Zweryfikuj testy jednostkowe**

Uruchom: `python3 -m pytest -q tests/unit/test_interpreter.py`

Oczekiwane: wszystkie testy parsera, walidacji i limitu ponowień przechodzą.

- [x] **Krok 5: Zweryfikuj interpreter z lokalnym Qwen2.5**

Weryfikacja 2026-11-22: `IMAGE_AGENT_LIVE_TESTS=1 python3 -m pytest -q tests/integration/test_qwen_interpreter.py` — 11 passed in 22.73s, w tym wszystkie przypadki semantyczne i odrzucenie próby prompt injection.

Uruchom: `IMAGE_AGENT_LIVE_TESTS=1 python3 -m pytest -q -m integration tests/integration/test_qwen_interpreter.py`

Oczekiwane: co najmniej pięć polskich poleceń daje poprawne, walidowalne zamiary; test pomija się jawnie, jeśli model nie jest dostępny jako pobrany. Nie zmieniać żadnego innego modelu w Lemonade ani OpenCode.
### Zadanie 5: CLI, orkiestracja i natywny subagent OpenCode
> **Stan 2026-11-22:** CLI, orkiestracja i projektowy agent OpenCode są zaimplementowane. Dyrygent wykrył `.opencode/agents/image-agent.md`. Krok TDD „potwierdź porażkę” nie został osobno uruchomiony dla tego zadania; testy zapisano przed implementacją, a następnie zweryfikowano po implementacji.


**Pliki:**
- Utworzyć: `src/image_agent/application.py`
- Utworzyć: `src/image_agent/cli.py`
- Utworzyć: `src/image_agent/__main__.py`
- Utworzyć: `.opencode/agents/image-agent.md` (ścieżka projektowa proponowana; przed utworzeniem sprawdzić aktualny format agentów dla OpenCode v2.3.2)
- Utworzyć: `tests/unit/test_application.py`
- Utworzyć: `tests/unit/test_cli.py`
- Utworzyć: `tests/integration/test_end_to_end.py`
- Utworzyć: `README.md`

**Interfejsy:**
- `ImageApplication.run(user_text)` łączy interpreter, katalog, router, adapter lub lokalny procesor i inspekcję wyniku.
- CLI przyjmuje zwykłe polecenie w języku naturalnym jako argument pozycyjny lub przez stdin; `--request` pozostaje aliasem zgodności. Opcjonalne `--json` dotyczy wyłącznie formatu odpowiedzi, a `--dry-run` pokazuje zamiar, katalog i wybrany adapter bez wykonania operacji.
- CLI zwraca kod 0 dla sukcesu i niezerowy dla błędu; diagnostyka trafia na stderr, wynik zadania na stdout.
- Agent OpenCode deleguje interpretację do lokalnego CLI i nie wykonuje samodzielnie operacji poza interfejsem projektu.
- Plik agenta ma pozostać w repozytorium projektu; nie dopisywać wpisów do globalnego `opencode.json`.

- [x] **Krok 1: Dodaj testy orkiestracji i CLI**

Testy obejmują:
- poprawny przepływ dla każdej operacji;
- wybór adaptera na podstawie katalogu aktualnego w chwili żądania;
- brak wykonania w trybie `--dry-run`;
- brak wykonania przy błędnym zamiarze, braku modelu lub nieobsługiwanym parametrze;
- wyświetlenie ścieżki i faktycznych parametrów wyniku;
- stdout/stderr i kody zakończenia;
- brak nadpisania istniejącego pliku;
- błędy Lemonade, brak połączenia, błędy wejścia i błędy zapisu;
- integracyjny przepływ na fixture obrazu i mockowanym transporcie, bez zależności od sieci.

- [ ] **Krok 2: Potwierdź porażkę testów**

Uruchom: `python3 -m pytest -q tests/unit/test_application.py tests/unit/test_cli.py tests/integration/test_end_to_end.py`

Oczekiwane: testy nie przejdą, ponieważ orkiestracja i CLI nie istnieją.

- [x] **Krok 3: Zaimplementuj orkiestrację i CLI**

Każde żądanie ma pobrać świeży katalog modeli przed routingiem. `--dry-run` nie może wykonywać POST do Lemonade ani zapisywać plików. Orkiestracja przekazuje do adapterów tylko zwalidowany zamiar. Po zapisie ponownie odczytuje plik i raportuje jego rzeczywiste parametry. Błędy są zwracane bez automatycznego fallbacku na inny model, jeśli użytkownik jawnie wskazał model.

- [x] **Krok 4: Zweryfikuj testy aplikacji i CLI**

Uruchom: `python3 -m pytest -q tests/unit/test_application.py tests/unit/test_cli.py tests/integration/test_end_to_end.py`

Oczekiwane: wszystkie testy z mockowanym transportem przechodzą.

- [x] **Krok 5: Zweryfikuj zgodność agenta z OpenCode v2.3.2**

Przed utworzeniem pliku przeczytaj aktualną dokumentację formatu agentów i potwierdź obsługę projektowego `.opencode/agents/*.md`, frontmatter, trybu subagent oraz ograniczeń narzędzi. Następnie dodaj wyłącznie projektowy plik agenta. Sprawdź, że OpenCode rozpoznaje go po uruchomieniu z katalogu projektu; nie wykonuj reloadu globalnej konfiguracji ani nie modyfikuj `~/.config/opencode/opencode.json`.

Oczekiwane: agent jest wykrywalny w obrębie projektu i wywołuje tylko CLI projektu. Jeśli format lub wykrywanie różni się w v2.3.2, dopasuj artefakt do potwierdzonej dokumentacji zamiast zgadywać.

- [x] **Krok 6: Uruchom pełną weryfikację**

Uruchom:
`python3 -m pytest -q tests/unit`
`python3 -m pytest -q tests/integration`
`python3 -m compileall -q src tests`
`git diff --check`

Oczekiwane: testy jednostkowe przechodzą; integracyjne są oznaczone jako pominięte albo przechodzą z uzasadnieniem; kompilacja nie zgłasza błędów. `git diff --check` wykonać tylko wtedy, gdy katalog zostanie później zainicjalizowany jako repozytorium Git — na obecnym etapie Git nie jest skonfigurowany.

### Kryteria ukończenia

- Katalog modeli jest odświeżany z Lemonade i nie zawiera zakodowanej na stałe listy wykonawców.
- Niepobrane modele nie są uruchamiane ani pobierane automatycznie.
- Router odróżnia generowanie (`image`) od upscale (`upscaling`) i wymaga wspieranego adaptera.
- Qwen2.5-1.5B-Instruct-GGUF-Q6_K interpretuje polskie polecenia; odpowiedź przechodzi walidację i testy semantyczne.
- Generowanie i upscale używają potwierdzonych kontraktów API i mają testy kontraktowe.
- Resize, konwersja, paleta, kompresja i inspekcja działają lokalnie bez modelu graficznego.
- Rzeczywiste wymiary, format, tryb kolorów i rozmiar pliku są odczytywane po zapisie.
- Źródła pozostają nietknięte; istniejące cele nie są nadpisywane.
- Agent jest projektowym subagentem OpenCode, bez globalnych zmian konfiguracji i bez nowego MCP.
- Wszystkie testy jednostkowe i kompilacja przechodzą; status testów integracyjnych jest jawny.

## Decyzje produktowe pozostawione do potwierdzenia

1. **Domyślny katalog wynikowy i nazewnictwo — rozstrzygnięte 2026-11-23:** `/home/frs/Obrazy/lemonade`, konfigurowalny przez `IMAGE_AGENT_OUTPUT_DIR`. CLI generuje opisową nazwę pliku dla operacji zapisujących; kolizje rozwiązuje sufiksami `-2`, `-3` itd. Jawna ścieżka w poleceniu ma pierwszeństwo.
2. **Domyślne wymiary dla generowania:** API Lemonade używa rozmiaru modelu, a w przeciwnym razie `512x512`; agent może pozostawić rozmiar modelowi, jeśli użytkownik go nie poda. Rekomendacja: nie wymuszać wymiarów, których użytkownik nie zażądał.
3. **Polityka kompresji przy nieosiągalnym limicie:** rekomendacja: zgłosić nieosiągnięty limit i zachować najlepszy wynik jako nowy plik tylko wtedy, gdy użytkownik dopuści częściowy sukces; alternatywnie usunąć tymczasowy plik i zwrócić błąd. Do ustalenia przed implementacją końcowej semantyki kompresji.