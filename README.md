# Image Agent

Lokalny, model-agnostic agent graficzny z podstawowym interfejsem CLI. Interpreter używa skonfigurowanego lokalnego LLM (domyślnie Qwen w bieżącym środowisku testowym; Qwen nie jest wymagany ani dystrybuowany), a modele wykonawcze są wykrywane dynamicznie z Lemonade Server przez `GET /v1/models`. Zakres akceptacji: `docs/acceptance-scope-linux.md`; kwalifikacja modeli: `docs/model-qualification-linux.md`.

## Wydanie 0.3.7 — natywne anulowanie generowania

Wersja 0.3.7 naprawia anulowanie aktywnego generowania obrazów i dopracowuje obsługę GUI.

- Dla backendu sd-cpp generowanie korzysta z natywnego API zadań Lemonade: aplikacja śledzi identyfikator zadania i wysyła żądanie anulowania do backendu.
- Anulowanie przerywa oczekiwanie na odpowiedź HTTP, wysyła żądanie cancel i czeka na potwierdzenie backendu. Brak potwierdzenia jest zgłaszany jako błąd, a nie przedstawiany jako udane anulowanie.
- Modele pozostają załadowane po anulowaniu; aplikacja nie próbuje ich automatycznie wyładowywać.
- Przycisk Anuluj znajduje się obok Generuj obraz. Testy repozytorium kierują domyślne pliki wynikowe do katalogów tymczasowych, aby nie zaśmiecać katalogu użytkownika.
- Plugin delegujący zachowuje niezależną wersję 1.0.2.

Instalacja GUI z lokalnie zbudowanego wheel:

    pipx install './dist/local_image_agent-0.3.7-py3-none-any.whl[gui]'

Szczegóły zmian: [CHANGELOG.md](CHANGELOG.md).

## Wydanie 0.3.6 — poprawki przepływu pracy i anulowanie generowania

Wersja `0.3.6` porządkuje pliki pośrednie w zadaniach delegowanych i rozszerza obsługę generowania w GUI.

- Zadania delegowane mogą używać `--temporary-output`; bez jawnego `--output` pliki robocze trafiają do `/tmp/image-agent-<request-id>/`, a nie do katalogu wynikowego użytkownika.
- W tym trybie ścieżka wyjściowa zwrócona przez interpreter jest zastępowana ścieżką zadania tymczasowego, a automatyczna kopia do katalogu wynikowego jest wyłączona.
- GUI udostępnia anulowanie generowania i żądanie zwolnienia modeli użytych w bieżącym potoku. Lemonade może jednak dokończyć aktywne żądanie inferencji przed wykonaniem unload — nie jest to gwarantowane natychmiastowe przerwanie obliczeń.
- Wheel CLI/GUI jest dystrybuowany z opcjonalnym extra `gui`; plugin delegujący ma niezależną wersję `1.0.2`.

Instalacja GUI z lokalnie zbudowanego wheel:

```bash
pipx install './dist/local_image_agent-0.3.6-py3-none-any.whl[gui]'
```

Szczegóły zmian: [CHANGELOG.md](CHANGELOG.md).

## Wydanie 0.3.0 — CLI, GUI i dystrybucja

Wersja `0.3.0` rozszerza dotychczasowe CLI o osobną aplikację desktopową Qt Quick/QML i przygotowuje dystrybucję jako wheel dla `pipx`. CLI pozostaje niezależne od Qt — PySide6 jest opcjonalnym extra `gui`.

### Interfejs desktopowy

Uruchomienie GUI:

```bash
image-agent-gui
```

GUI udostępnia trzy tryby pracy:

- **Generowanie** — prompt, dynamiczny wybór modelu obrazowego i osobny wybór LLM interpretera, parametry modelu oraz format wyniku.
- **Skalowanie** — wybór obrazu źródłowego, modelu upscale (w tym lokalnego Real-ESRGAN v3) i obsługiwanej skali.
- **Konwersja** — wybór pliku źródłowego i formatu docelowego.

Operacje wykonują się poza głównym wątkiem GUI. Po wykonaniu wynik trafia do tymczasowego obszaru podglądu; użytkownik może sprawdzić obraz i metadane, a następnie wskazać lokalizację zapisu. Zapis nie nadpisuje istniejących plików bez jawnego potwierdzenia. GUI pokazuje status, ostrzeżenia i szczegóły błędów. Interfejs obsługuje polski i angielski oraz tryb jasny/ciemny.

### Instalacja GUI przez pipx

Wheel z GUI instaluje się z opcjonalnym extra `gui` (przykład dla lokalnie zbudowanego artefaktu):

```bash
pipx install './dist/local_image_agent-0.3.7-py3-none-any.whl[gui]'
```

Po instalacji lub aktualizacji można utworzyć wpis menu, ikonę i skrót pulpitu dla bieżącego użytkownika:

```bash
image-agent-desktop-install
```

Integracja pulpitu zapisuje pliki w katalogach użytkownika XDG (menu, ikona Hicolor i katalog Desktop). Nie wymaga `sudo`; skrót wskazuje bezpośrednio na GUI w środowisku pipx. Jeżeli `~/.local/bin` nie jest w `PATH`, uruchom polecenie instalatora integracji pełną ścieżką `~/.local/bin/image-agent-desktop-install`.

### Dodatkowe punkty wejścia

| Polecenie | Funkcja |
|---|---|
| `image-agent` | CLI i interaktywny kreator |
| `image-agent-gui` | aplikacja desktopowa Qt Quick/QML |
| `image-agent-desktop-install` | user-local wpis menu, ikona i skrót pulpitu |

Wymagania i szczegóły instalacji: [docs/installation-linux.md](docs/installation-linux.md). Projekt GUI: [specyfikacja QML](docs/specs/2026-12-08-qml-interface-design.md).

## Instalacja — Linux

Projekt obsługuje obecnie Linux i wymaga Python 3.14.x. Podstawowy CLI potrzebuje tylko Pillow; Lemonade Server i pobrane modele są osobnym runtime i nie są instalowane ani uruchamiane przez Image Agent.

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

Dodatkowe grupy zależności:

```bash
# testy
python -m pip install -e '.[test]'

# lokalny Real-ESRGAN v3 (`-r` / local.realesrgan_v3)
# CPU-only PyTorch (np. system bez CUDA):
python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch>=2.15,<3'
python -m pip install -e '.[realesrgan]'

# Dla GPU najpierw zainstaluj wariant PyTorch zgodny z CUDA/ROCm,
# a następnie doinstaluj extra projektu:
python -m pip install -e '.[realesrgan]'

# narzędzia deweloperskie (testy, lint, budowanie wheel)
python -m pip install -e '.[test,lint,build]'

# testy oraz lokalny Real-ESRGAN (CPU-only):
python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch>=2.15,<3'
python -m pip install -e '.[test,realesrgan]'

# Dla GPU: najpierw zainstaluj właściwy wariant PyTorch, potem:
# python -m pip install -e '.[test,realesrgan]'
```

`realesrgan` jest opcjonalny: zawiera PyTorch, NumPy i OpenCV headless. Nie jest potrzebny do generowania przez Lemonade ani do lokalnych operacji Pillow (resize, convert, palette, compress, inspect). Extra określa zakres wersji PyTorch, ale nie wybiera wariantu CPU/GPU, nie instaluje sterowników ani nie konfiguruje akceleratora. Na Linux domyślny wheel PyTorch z PyPI może dołączyć duży stos CUDA; na komputerze CPU-only zainstaluj najpierw wariant CPU z oficjalnego indeksu PyTorch (komenda powyżej), a następnie extra. W środowisku GPU dobierz i zainstaluj wariant PyTorch zgodny z akceleratorem przed doinstalowaniem extra. W Arch Linux systemowy pakiet `python-opencv` może dostarczać moduł `cv2`; w odizolowanym venv użyj extra pip.

Instalacja Image Agent nie pobiera wag Real-ESRGAN ani modeli Lemonade. Wagi `models/realesrgan/` muszą być już obecne. Brak opcjonalnych pakietów nie blokuje importu ani uruchomienia podstawowego CLI; próba lokalnego upscale bez nich kończy się czytelnym błędem zależności.

## Obsługiwane operacje

- `generate` — generowanie obrazu przez Lemonade Images API.
- `upscale` — operacja modelowa przez Lemonade API; przetwarzanie CLI `-r` używa lokalnego Real-ESRGAN v3 w Pythonie.
- `resize` — dokładna zmiana wymiarów przez Pillow, bez AI.
- `convert` — lokalna konwersja formatu.
- `palette` — lokalne ograniczenie palety/liczby kolorów.
- `inspect` — odczyt faktycznych wymiarów, formatu, trybu i rozmiaru pliku.
- `compress` — lokalna kompresja PNG/JPEG/WEBP; jeśli limit bajtów jest nieosiągalny, agent zapisuje najmniejszy uzyskany wariant i zwraca status `limit_not_met`.

## Podział odpowiedzialności

- **Lokalny LLM interpretera** (wybierany z listy pobranych modeli `chat` w kreatorze, domyślnie z konfiguracji `~/.config/image-agent/configure`, albo jawnie przez `--llm`) rozpoznaje znaczenie polecenia, wybiera typ operacji, wyodrębnia opis generowanego obrazu i rozstrzyga językowe sformułowania. Dla `generate` zwraca prompt po angielsku, tłumacząc z dowolnego języka, który sam obsługuje; nie wykonuje operacji na plikach.
- **Python** waliduje strukturę i parametry, przelicza jawnie podane jednostki limitu na bajty na podstawie oryginalnego tekstu, normalizuje aliasy formatów (`jpg` → `jpeg`) oraz wykonuje resize, konwersję, paletę, kompresję i inspekcję.
- **Lemonade** wykonuje generowanie obrazów; lokalny backend Python/PyTorch wykonuje Real-ESRGAN v3 dla flagi `-r`, bez zapytań do katalogu modeli Lemonade.
- Gdy polecenie jest niejednoznaczne, brakuje wymaganych danych albo nie ma adaptera/capability, agent nie powinien zgadywać ani wykonywać operacji na niezwalidowanych danych.

## Uruchomienie bez instalowania pakietu

Z katalogu projektu:

```bash
PYTHONPATH=src python3 -m image_agent --dry-run "Sprawdź parametry obrazu /pełna/ścieżka/obraz.png"
PYTHONPATH=src python3 -m image_agent "Zmień rozmiar /pełna/ścieżka/wejście.png na 512x512"
# Wynik automatycznie trafi do /home/frs/Obrazy/lemonade.
# Jawna ścieżka nadal jest obsługiwana:
PYTHONPATH=src python3 -m image_agent "Zmień rozmiar /pełna/ścieżka/wejście.png na 512x512 i zapisz jako /pełna/ścieżka/wynik.png"

# Można też przekazać polecenie przez stdin:
echo "Sprawdź parametry obrazu /pełna/ścieżka/obraz.png" | PYTHONPATH=src python3 -m image_agent
```

Wejściem CLI jest zwykły tekst w języku naturalnym — jako pojedynczy argument pozycyjny albo przez stdin. Dawne `--request "…"` pozostaje obsługiwane dla zgodności. `--json` zwraca maszynowy wynik operacji; JSON intencji pozostaje wewnętrznym kontraktem interpretera i Pythona.

## Kontrakt delegowania

Dla pluginu `image-agent-delegator` dostępny jest wrapper z walidacją request/response:

```bash
REQUEST_ID="$(python3 -c 'import uuid; print(uuid.uuid4())')"
PYTHONPATH=src python3 -m image_agent.delegator --request-id "$REQUEST_ID" "Sprawdź parametry obrazu /pełna/ścieżka/obraz.png"
# Po przejrzeniu dry-run i jawnej zgodzie użytkownika:
PYTHONPATH=src python3 -m image_agent.delegator --request-id "$REQUEST_ID" --execute "Sprawdź parametry obrazu /pełna/ścieżka/obraz.png"
```

Bez `--execute` wrapper wykonuje wyłącznie `--dry-run`. Wywołuje CLI przez argument array, bez shella, weryfikuje odpowiedź JSON i kod wyjścia oraz zwraca jeden envelope: `protocol_version`, `request_id`, `status`, `exit_code`, `result`, `error`. Wersja protokołu: `1`. Statusy: `dry_run`, `completed`, `needs_selection`, `error`, `protocol_error`. Kody wyjścia: `0` (dry-run/completed), `3` (wybór modelu), `2` (błąd CLI), `70` (błąd wrappera/protokołu). Błędy nie są automatycznie ponawiane.

Wrapper obsługuje pojedyncze polecenie naturalnojęzykowe i opcjonalne parametry CLI. Nie zastępuje interaktywnego kreatora TTY dla połączonego `-r` + `-f` na istniejącym pliku.

Interaktywny kreator uruchamia się poleceniem:

```bash
PYTHONPATH=src python3 -m image_agent
```

Bezpośrednie generowanie z programu:

```bash
PYTHONPATH=src python3 -m image_agent "Wygeneruj statek kosmiczny nad planetą"
PYTHONPATH=src python3 -m image_agent "Wygeneruj statek kosmiczny" --model SDXL-Turbo --width 512 --height 512 --steps 4
PYTHONPATH=src python3 -m image_agent "Wygeneruj ikonę niebieskiego ptaka" --model SD-Turbo --width 512 --height 512 --dry-run
# Generowanie, lokalny upscale x3, odszumianie 0.7 i zapis WEBP:
PYTHONPATH=src python3 -m image_agent "Różowy pies" -m SDXL-Turbo -W 1024 -H 1024 -n 30 -c 7.5 -f webp -r 3x -dn 0.7
# Samodzielny upscale istniejącego pliku:
PYTHONPATH=src python3 -m image_agent -r 2x
# Własna skala AI upscale:
PYTHONPATH=src python3 -m image_agent -r 5.5x
# 0x jawnie wyłącza AI upscale:
PYTHONPATH=src python3 -m image_agent -r 0x
PYTHONPATH=src python3 -m image_agent "Wygeneruj plakat retro" --json
# Tymczasowy wybór obecnie zakwalifikowanego LLM interpretera:
PYTHONPATH=src python3 -m image_agent "Wygeneruj różowego psa" --llm Qwen2.5-1.5B-Instruct-GGUF-Q6_K --dry-run
# Lista pobranych modeli chat dostępnych jako interpreter:
PYTHONPATH=src python3 -m image_agent --list-llm
```

Uruchomienie CLI bez argumentów w terminalu otwiera interaktywny kreator generowania. Najpierw kreator pobiera z Lemonade aktualną listę pobranych modeli oznaczonych `chat` i wyświetla je do wyboru jako **LLM interpretera**. Domyślnie zaznacza model z konfiguracji, jeśli jest dostępny; w przeciwnym razie domyślny jest pierwszy model z listy. Można wybrać numer albo pełne ID. Etykieta `chat` potwierdza obsługę API, ale nie gwarantuje jakości interpretacji — inne modele niż zakwalifikowany Qwen mogą wymagać osobnej weryfikacji. Następnie kreator niezależnie pokazuje modele generowania obrazów i opcję `auto`; Enter wybiera wartość domyślną. Przy opcji `auto` wybierany jest pierwszy zgodny model w kolejności zwróconej przez katalog Lemonade; jeśli dostępny jest tylko jeden model generujący, jest wybierany automatycznie bez pytania o numer. Następnie kreator pyta o parametry zadeklarowane w `recipe_options` wybranego modelu, używając wartości katalogowych jako domyślnych, a prompt wpisuje się na końcu. Po wyświetleniu podsumowania wymagane jest jawne potwierdzenie (`t`); Enter oznacza rezygnację. Kreator nie wywołuje generatora przed potwierdzeniem. Parametr `--llm NAZWA` pomija wybór z listy i używa wskazanego interpretera; wybór LLM nie zmienia modelu generowania obrazu.

W trybie nieinteraktywnym CLI nie uruchamia kreatora ani nie czeka na wejście; zwraca `status=needs_selection`, listę `available_models` i kod wyjścia `3`, jeśli trzeba wybrać model. Wybór można przekazać jawnie przez `--model ID`.

Opcje generowania: `--width` (`-w`/`-W`) i `--height` (`-H`) muszą występować razem; dostępne są też `--model` (`-m`), `--steps` (`-n`), `--cfg-scale` (`-c`), `--seed` (`-s`), `--output` (`-o`), `--json` (`-j`) oraz `--dry-run` (`-d`). Dla lokalnego Real-ESRGAN v3 `-dn`/`--denoise-strength` ustawia siłę odszumiania od 0 do 1 (domyślnie 0.5) i wymaga flagi `-r`. Interpreter ma oddzielną opcję `--llm NAZWA`, która wybiera model chat z Lemonade wyłącznie dla interpretacji polecenia; nie zmienia modelu generowania obrazu wskazywanego przez `--model`. `--llm` przyjmuje pełne ID lub jednoznaczny początek ID (np. `Bonsai` → `Bonsai-4B-gguf`). W razie niejednoznaczności lub braku modelu chat agent zgłasza błąd i podaje pasujące/dostępne ID. `--list-llm` wypisuje pobrane modele oznaczone przez Lemonade jako `chat`. Pomoc jest dostępna przez `--help` lub `-h`. Aplikacja sprawdza je względem `recipe_options` wybranego modelu. Nieobsługiwana opcja kończy się czytelnym błędem — nie jest po cichu pomijana. W aktualnym lokalnym katalogu SD-Turbo i SDXL-Turbo deklarują `width`, `height`, `steps` i `cfg_scale`, ale nie deklarują `seed`; dlatego `--seed` dla tych dwóch modeli jest obecnie odrzucany. Live testy generacji: SD-Turbo (model podstawowy) i SDXL-Turbo (regresja) przy żądaniu 300×480. Backend Lemonade zwracał wewnętrznie 320×512; zapisany PNG jest teraz deterministycznie dopasowywany do jawnie żądanych 300×480. SDXL-Base-1.0 jest widoczny w katalogu i przechodzi dry-run routingu, ale nie był generowany live w bieżącym teście ze względu na dostępny budżet pamięci. `--output` wskazuje docelowy plik; bez niego używany jest domyślny katalog wynikowy.

## Flagi przetwarzania obrazu

Flagi można łączyć w jednym wywołaniu CLI z parametrami generowania:

```bash
image-agent "Różowy pies" -m MODEL -n 30 -s 123 -W 1024 -H 1024 -c 7.5 -f webp -r 4x
```

- `-W` jest aliasem szerokości generowania; `-w` i `--width` pozostają obsługiwane. `-H` oznacza wysokość.
- `-f FORMAT` ustawia format końcowego pliku. Dostępność formatów jest wykrywana z encoderów bieżącej instalacji Pillow; aliasy `jpg` i `jpe` są normalizowane do JPEG.
- `-r PRESET` wykonuje lokalny AI upscale po generowaniu albo na wskazanym pliku. Obsługiwane są presety `2x`, `3x`, `4x`, `8x`, `16x` oraz własny mnożnik większy od `1x` (np. `5x`, `5.5x`, `12x`). `-r 0x` jawnie wyłącza powiększanie.
- Backend korzysta z `realesr-general-x4v3`: wykonuje jedną rekonstrukcję x4, a następnie w ramach tego samego wywołania dopasowuje wynik do żądanego mnożnika filtrem Lanczos4. Także skale `5.5x`, `8x` i `16x` oznaczają dokładnie jedno wywołanie modelu — nie łańcuch kolejnych inferencji. Nie ma globalnego limitu mnożnika; rzeczywiste ograniczenia wynikają z dostępnych zasobów i kontroli pamięci.
- `-r` bez wartości otwiera wybór: domyślnie `0x` (bez AI upscale), dokładne wymiary, `2x`, `3x`, `4x`, `8x`, `16x` albo własny mnożnik. Pusta odpowiedź wybiera `0x`. W interaktywnym kreatorze pliku najpierw wybierane jest skalowanie; przy `0x` pomijane są pytania o format i plik źródłowy, ale nadal wyświetlane jest podsumowanie i pytanie o końcowe potwierdzenie — bez przetwarzania i zmian plików. Dla skali większej od `1x` (lub dokładnych wymiarów) kreator pyta najpierw o format, a potem o plik źródłowy, po czym wyświetla podgląd/podsumowanie i prosi o potwierdzenie. `-f` bez wartości pokazuje formaty obsługiwane przez Pillow dopiero po wybraniu dodatniego skalowania. `-dn`/`--denoise-strength` przyjmuje wartości 0–1; domyślna wartość to 0.5.
- Bez promptu `-r`, `-f` lub obie flagi uruchamiają kreator pliku źródłowego. Przy połączeniu `-r -f` ścieżka źródłowa jest pytana tylko raz.
- Z promptem wynik generowania jest źródłem dla dalszego przetwarzania; program nie pyta wtedy o ścieżkę wejściową.
- Przed operacją łączoną CLI wykonuje podgląd dry-run i wymaga jawnego potwierdzenia. `--dry-run` wyświetla plan bez generowania, upscalingu ani zapisu.
- Wyniki trafiają do domyślnego katalogu wynikowego, a istniejące pliki nie są nadpisywane.

Przykłady pracy na istniejącym obrazie:

```bash
image-agent -r
image-agent -r 4x
image-agent -f
image-agent -f webp
image-agent -r 8x -f webp
```

## Język interfejsu

CLI obsługuje dwa języki: polski (domyślny) i angielski. Jawnego wyboru można dokonać flagą `--lang PL` lub `--lang EN` (skrót `-l PL` / `-l EN`) — działa ona również samodzielnie, na przykład `image-agent --help --lang EN` wypisuje pomoc po angielsku bez uruchamiania kreatora.

W trybie interaktywnym (uruchomienie bez argumentów w terminalu) kreator pyta na początku o język (`Język / Language [1]:`). Pusta odpowiedź lub `1` wybiera Polski; `2` wybiera English. Gdy podano `--lang`, pytanie o język jest pomijane i respektowany jest jawny wybór. Wybrany język obowiązuje wszystkie kolejne komunikaty: menu modeli, pytania o parametry, podsumowanie, potwierdzenie generowania, błędy walidacji oraz pomoc argparse. Teksty machine-readable (JSON wyjścia, nazwy flag, klucze wyników) pozostają nieprzetłumaczone. W głównym kreatorze generowania po parametrach obrazu pojawia się wybór skalowania (`0x`, `2x`, `3x`, `4x`, `8x`, `16x` lub własny mnożnik). `0x` jest domyślne i pozostawia obraz w natywnej rozdzielczości bez uruchamiania post-processingu. Dodatnia skala automatycznie przetwarza plik właśnie wygenerowany przez Image Agent — nie pyta o format ani ścieżkę źródłową. Oddzielny kreator `-r` nadal służy do skalowania wskazanego pliku zewnętrznego.

Domyślny katalog wynikowy to `/home/frs/Obrazy/lemonade`. Jeśli polecenie nie zawiera ścieżki docelowej, aplikacja dobiera opisową nazwę zależną od operacji i pliku źródłowego (np. `source-resized-512x512.png`, `source-converted.jpg`, `generated.png`). Gdy plik o takiej nazwie już istnieje, wybierana jest kolejna wolna nazwa z sufiksem `-2`, `-3` itd. Istniejące pliki nie są nadpisywane. Jawna ścieżka podana przez użytkownika ma pierwszeństwo. Jeśli jawna ścieżka wskazuje poza skonfigurowany katalog wynikowy, po udanym zapisie aplikacja zachowuje plik w tej lokalizacji i tworzy jego dodatkową kopię w katalogu wynikowym. Kopia nie nadpisuje istniejących plików; przy kolizji nazwy otrzymuje sufiks `-2`, `-3` itd. Jej ścieżka jest zwracana w `details.additional_output_path`. Jeśli jawny wynik już znajduje się w katalogu wynikowym, druga kopia nie powstaje. `--dry-run` nie tworzy ani pliku głównego, ani kopii.

Katalog można zmienić lokalnie zmienną `IMAGE_AGENT_OUTPUT_DIR`.

`--dry-run` nie generuje ani nie zapisuje obrazu. Dla generowania pobiera katalog modeli Lemonade i wymaga dostępnego modelu chat interpretera; dla lokalnego przetwarzania pliku sprawdza lokalne wagi Real-ESRGAN v3 i parametry bez wywoływania inferencji.

## Konfiguracja lokalna

Model interpretera jest ustawiany trwale w pliku `~/.config/image-agent/configure`. Plik używa składni TOML, mimo że nie ma rozszerzenia `.toml`:

```toml
[interpreter]
model = "Qwen2.5-1.5B-Instruct-GGUF-Q6_K"
```

Wartość `model` może być pełnym ID modelu Lemonade albo jednoznacznym początkiem ID. Program wyszukuje wyłącznie pobrane modele z etykietą `chat` i przekazuje do API ich kanoniczne ID. Aby sprawdzić dostępne modele, uruchom `image-agent --list-llm`. Tymczasowa opcja `--llm NAZWA` ma pierwszeństwo nad plikiem konfiguracyjnym dla pojedynczego uruchomienia; nie zapisuje zmian do pliku.

**Uwaga o kwalifikacji:** etykieta Lemonade `chat` potwierdza dostępność API czatu, ale nie jakość semantyczną dla Image Agent. W bieżących testach tylko `Qwen2.5-1.5B-Instruct-GGUF-Q6_K` przeszedł pełny zestaw live. Qwen3-0.6B i Bonsai potrafiły zmienić obiekt/kolor polecenia; TranslatePsy nie został zakwalifikowany. Modele te pozostają wybieralne, ale nie należy zakładać równoważnej jakości. Macierz wyników: `docs/model-qualification-linux.md`.

Jeśli plik nie istnieje, używany jest dotychczasowy domyślny model `Qwen2.5-1.5B-Instruct-GGUF-Q6_K`. Nie trzeba ustawiać zmiennej `IMAGE_AGENT_INTERPRETER_MODEL`.

Pozostałe ustawienia środowiskowe:

| Zmienna | Domyślna wartość | Znaczenie |
|---|---|---|
| `IMAGE_AGENT_LEMONADE_URL` | `http://127.0.0.1:13305` | Bazowy adres Lemonade Server |
| `IMAGE_AGENT_OUTPUT_DIR` | `/home/frs/Obrazy/lemonade` | Domyślny katalog wynikowy dla operacji zapisujących |
| `IMAGE_AGENT_CONNECT_TIMEOUT` | `5` | Timeout nawiązania połączenia (s) |
| `IMAGE_AGENT_READ_TIMEOUT` | `120` | Timeout odczytu odpowiedzi (s) |
| `LEMONADE_API_KEY` | brak | Opcjonalny klucz Bearer |

Agent nie pobiera modeli, nie uruchamia ani nie restartuje serwera i nie zmienia globalnej konfiguracji OpenCode. Ścieżki plików mogą wskazywać poza katalog projektu, ale muszą być jawnie podane przez użytkownika; projektowy subagent OpenCode wymaga zgody `external_directory` dla katalogów zewnętrznych.

## OpenCode

Projektowy subagent znajduje się w `.opencode/agents/image-agent.md`. OpenCode V2 wykrywa agentów Markdown w `.opencode/agents/`. Agent nie ustawia własnego modelu OpenCode — dziedziczy model sesji. Interpreter aplikacji używa lokalnego modelu chat skonfigurowanego w `~/.config/image-agent/configure` (lub nadpisanego przez `--llm`); nie jest związany z rodziną Qwen.

## Testy i kontrole jakości

```bash
python3 -m pytest -q -rs -p no:cacheprovider
ruff check src tests
ruff check --select S src/image_agent
python3 -m compileall -q src tests
(cd project-os && python3 -m pytest -q -p no:cacheprovider)
python3 -B project-os/scripts/project_os.py check --target "$PWD"
```

Testy inferencji lokalnego Real-ESRGAN wymagają extra `.[realesrgan]`; bez niego trzy testy checkpointów są pomijane, a testy kontraktu bazowego CLI nadal działają. Testy integracyjne z prawdziwym Lemonade są domyślnie pomijane. Uruchamiają się po jawnym ustawieniu `IMAGE_AGENT_LIVE_TESTS=1`; nie pobierają modeli. Przed ich uruchomieniem Lemonade musi odpowiadać na `127.0.0.1:13305`.

Workflow Linux CI znajduje się w `.github/workflows/ci-linux.yml`. Job podstawowy uruchamia testy, Ruff, build wheel i Project OS bez Lemonade. Osobny job sprawdza lokalny Real-ESRGAN z opcjonalnymi zależnościami. Live testy Lemonade nie są uruchamiane w CI.

## AI upscale — lokalny Real-ESRGAN v3

CLI `-r` używa lokalnego backendu Python, a nie endpointu upscale Lemonade. Integracja korzysta z oficjalnych wag `realesr-general-x4v3` i `realesr-general-wdn-x4v3` w katalogu `models/realesrgan/`.

Repozytorium upstream: https://github.com/xinntao/Real-ESRGAN
Skrypt referencyjny: https://github.com/xinntao/Real-ESRGAN/blob/master/inference_realesrgan.py

- Architektura wag to `SRVGGNetCompact` (32 warstwy konwolucyjne, PixelShuffle x4).
- Implementacja lokalna odtwarza tę architekturę w PyTorch i ładuje checkpointy przez `torch.load(..., weights_only=True)`.
- Nie wymaga pakietów `basicsr` ani `realesrgan`; wykorzystuje obecny PyTorch, NumPy i OpenCV.
- Gdy PyTorch wykrywa CUDA, używa GPU; w przeciwnym razie wykonuje inferencję na CPU.
- Inferencja jest kafelkowana (domyślnie 256 px z zakładką 10 px), aby ograniczać zużycie pamięci.
- Kanał alfa jest skalowany oddzielnie i zachowywany.
- `-dn 0` wybiera wariant WDN, `-dn 1` wariant general, wartości pośrednie liniowo mieszają wagi obu checkpointów. Domyślnie: `0.5`.

### Skale i ich znaczenie

Sieć wykonuje rekonstrukcję x4. Parametr wyjściowy `outscale` stosuje po niej filtr Lanczos4, tak jak oficjalny skrypt Python upstream. Dlatego x2 i x3 oznaczają rozmiar końcowy po rekonstrukcji x4 i resamplingu, a nie odrębne sieci trenowane natywnie w tych skalach.

| CLI preset | Przebiegi modelu | Skala końcowa względem źródła |
|---|---|---:|
| `2x` | outscale 2 | 2× |
| `3x` | outscale 3 | 3× |
| `4x` | outscale 4 | 4× |
| `8x` | jedna rekonstrukcja x4, następnie resampling do 8× | 8× |
| `16x` | jedna rekonstrukcja x4, następnie resampling do 16× | 16× |

### Wagi i zależności

Pliki modelu:
- `models/realesrgan/realesr-general-x4v3.pth`
- `models/realesrgan/realesr-general-wdn-x4v3.pth`

Wagi są pobierane oddzielnie od kodu i nie są dołączane do pakietu Pythona. Lokalny runtime wymaga dostępnych już modułów `torch`, `numpy`, `cv2` oraz Pillow. Integracja nie instaluje ani nie aktualizuje zależności automatycznie.

### Rozdzielenie od Lemonade

Dotychczasowy `UpscaleAdapter` Lemonade pozostaje dostępny dla operacji kierowanych przez interpreter i router. CLI `-r` używa natomiast `local.realesrgan_v3`, więc skalowanie z flagi nie wymaga obecności modelu upscaling w katalogu Lemonade ani uruchomionego serwera. Oba mechanizmy są odrębne.

## Ograniczenia na obecnym etapie

- Kompresja obsługuje wyjście PNG/JPEG/WEBP. Zachowuje wymiary; PNG może redukować paletę, JPEG/WEBP testują kolejne poziomy jakości.
- Domyślny katalog wynikowy: `/home/frs/Obrazy/lemonade`; jawna ścieżka w poleceniu nadpisuje tylko domyślną lokalizację dla danego zadania.
- **Kwalifikacja LLM:** Qwen2.5-1.5B jest obecnie jedynym modelem interpretera zakwalifikowanym pełnym live zestawem. Inne modele oznaczone `chat` są wykrywane i wybieralne, ale mogą błędnie interpretować obiekty/kolory lub pomijać szczegóły. Szczegóły w `docs/model-qualification-linux.md`.
- **Rozmiar i pamięć obrazów (F-005):** nie ma globalnego limitu szerokości, wysokości ani liczby pikseli. Generowanie respektuje wyłącznie jawne twarde ograniczenia wybranego modelu/backendu; `soft_pixel_cap` jest ostrzeżeniem, nie blokadą. Operacje lokalne sprawdzają dynamicznie dostępną pamięć hosta/kontenera, a Real-ESRGAN dodatkowo wolną pamięć CUDA. Inspekcja metadanych nie dekoduje całego obrazu; błędy alokacji są raportowane bez automatycznego zmniejszania wymiarów. Estymacja zasobów nie gwarantuje powodzenia późniejszej alokacji, a zewnętrzny OOM-kill może zakończyć proces bez raportu aplikacji. Szczegóły: `docs/image-size-resource-policy.md`.
- **SVG:** wejście SVG nie jest obsługiwane przez bieżący pipeline Pillow/Real-ESRGAN. Przed użyciem należy zrasteryzować SVG do PNG.
- **SDXL-Base-1.0:** model jest pobrany i rozpoznawany przez router, ale nie ma potwierdzonego live generowania w tym środowisku. SDXL-Turbo jest backendem regresyjnym, SD-Turbo modelem głównego testu.
- **Interaktywny Real-ESRGAN CLI:** lokalne checkpointy 2×/3×/4× przechodzą testy inferencji, ale kreator TTY dla połączonego `-r -f` nie został zweryfikowany w środowisku bez dostępnego terminala graficznego.
- **Instalacja i pakietowanie 0.3.0:** wheel `local-image-agent` jest budowany dla Python 3.14 (`>=3.14,<3.15`); podstawowe CLI wymaga Pillow, a GUI i lokalny Real-ESRGAN są opcjonalnymi extras (`gui`, `realesrgan`). Wheel i pakiet Arch Linux zostały zbudowane i poddane testom lokalnym. Budowa artefaktów nie oznacza ich opublikowania w GitHub Releases ani repozytorium pakietów.
- **Integracja pulpitu:** dostępny jest punkt wejścia `image-agent-desktop-install`, który tworzy wpis menu, ikonę SVG i skrót pulpitu w katalogach użytkownika; nie wymaga uprawnień administratora.

## CI Linux

Workflow `.github/workflows/ci-linux.yml` uruchamia testy bez Lemonade, lint, build wheel i Project OS na Ubuntu. Osobny job opcjonalny instaluje extra `realesrgan` na runnerze CI i testuje lokalne checkpointy. Live Lemonade testy nie są uruchamiane w CI i wymagają osobnego środowiska.

## Licencje

- **Image Agent:** MIT License — szczegóły w pliku [`LICENSE`](LICENSE).
- **Kod Real-ESRGAN:** BSD 3-Clause — zgodnie z [oficjalnym repozytorium](https://github.com/xinntao/Real-ESRGAN) i [plikiem licencji](https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE).
- **Wagi modeli Real-ESRGAN (`.pth`):** w materiałach upstream nie znaleziono odrębnej, jednoznacznej deklaracji licencji dla tych plików. Licencji kodu nie należy automatycznie traktować jako potwierdzenia licencji wag. Przed ich dalszą redystrybucją należy zweryfikować warunki dotyczące konkretnych wag.
