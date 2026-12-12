# Instalacja Image Agent na Linux

## Instalacja jedną komendą

Po opublikowaniu instalatora w repozytorium:

```bash
curl -fsSL https://raw.githubusercontent.com/frs777/image-agent/main/Image-agent-install.sh | bash
```

Jeżeli plik jest już pobrany lokalnie:

```bash
bash Image-agent-install.sh
```

Instalator pobiera wydanie `0.2.0`, sprawdza SHA-256 wheel i instaluje aplikację w odizolowanym środowisku Pythona bieżącego użytkownika.

## Co jest wymagane

| Element | Wymaganie | Kto zapewnia |
|---|---|---|
| System | Linux | użytkownik |
| Shell | Bash | system |
| Python | 3.14.x, z modułami `venv` i `pip` | użytkownik; instalator nie instaluje Pythona |
| Pobieranie | `curl` | system |
| Weryfikacja | `sha256sum` | system |
| Sieć | GitHub Releases i PyPI | użytkownik |

Instalator nie używa `sudo`, menedżera pakietów systemowych ani globalnego `pip`. Zależności Pythona wymagane przez wheel są instalowane wyłącznie w prywatnym venv Image Agent.

## Gdzie trafia aplikacja

- Środowisko i aplikacja: `~/.local/share/image-agent/releases/0.2.0/`
- Polecenie: `~/.local/bin/image-agent`
- Zweryfikowany wheel: obok venv, w katalogu wydania.

Jeśli `~/.local/bin` nie znajduje się w `PATH`, dodaj je do konfiguracji powłoki:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

Sprawdzenie:

```bash
image-agent --help
```

Instalator nie nadpisuje istniejącego, niezarządzanego polecenia `image-agent` ani istniejącego katalogu wydania. Ponowne uruchomienie dla tej samej wersji rozpoznaje już zainstalowaną aplikację.

## Zależności aplikacji

### Wymagane

- Python `>=3.14,<3.15`
- Pillow `13.0.0`

Są one deklarowane w metadanych wheel. Pillow zostaje zainstalowany automatycznie przez `pip` do prywatnego venv.

### Opcjonalny lokalny backend Real-ESRGAN v3

Lokalny adapter PyTorch wymaga dodatkowo:

- `torch >=2.15,<3`
- `numpy >=2.5,<3`
- `opencv-python-headless >=5.1,<6`

To duże zależności, dlatego instalator podstawowy ich nie pobiera. Projekt ma udokumentowaną ścieżkę CPU-only dla PyTorch; przed instalacją sprawdź aktualną instrukcję w `docs/acceptance-scope-linux.md` oraz `pyproject.toml`. Nie instaluj domyślnego wariantu PyTorch z bibliotekami CUDA, jeśli chcesz korzystać z CPU-only — może on pobrać wiele gigabajtów.

Wheel zawiera checkpointy Real-ESRGAN:

- `realesr-general-x4v3.pth`
- `realesr-general-wdn-x4v3.pth`

Same pliki wag nie instalują PyTorch ani OpenCV. Lokalny adapter wymaga opcjonalnych zależności powyżej.

## Lemonade Server — osobny runtime

Image Agent nie zawiera serwera Lemonade. Do generowania obrazów i interpretacji poleceń potrzebny jest osobno zainstalowany i uruchomiony **Lemonade Server** z dostępnym API.

- Instalator Image Agent nie instaluje, nie aktualizuje, nie uruchamia ani nie konfiguruje Lemonade.
- Nie pobiera ani nie usuwa żadnych modeli Lemonade.
- Nie zmienia ustawień serwera ani wybranego modelu.
- Modele obrazu, modele interpretujące polecenia i modele upscale są odrębnymi rolami; wybór interpretera `--llm` nie wybiera modelu generowania `--model`.

Sposób instalacji Lemonade zależy od środowiska użytkownika. Należy użyć oficjalnej instrukcji Lemonade dla Linux i sprawdzić, czy lokalny serwer jest uruchomiony przed użyciem operacji wymagających API.

## Rekomendowane modele Lemonade

### Interpreter poleceń: Qwen2.5 1.5B

Rekomendowany model:

`Qwen2.5-1.5B-Instruct-GGUF-Q6_K`

To model zakwalifikowany testami projektu jako interpreter dla obecnego zestawu testów Linux Image Agent. W kwalifikacji pełny zestaw live przeszedł: 12 testów (11 przypadków live oraz jeden deterministyczny test kontraktu semantycznego); przypadek tramwaju powtórzono trzy razy i uzyskano 3/3 poprawne wyniki.

Model odpowiada za interpretację intencji użytkownika i przygotowanie parametrów. Nie generuje obrazu — to osobna rola modelu wykonawczego. Wybierz/pobierz go w katalogu modeli swojej instalacji Lemonade. Image Agent nie pobiera go automatycznie.

Pozostałe modele oznaczone przez Lemonade jako `chat` nie są automatycznie równoważne. Samo oznaczenie `chat` nie potwierdza poprawnego rozumienia języka polskiego, zachowania ścieżek, wartości liczbowych ani odporności na prompt injection.

### Generowanie obrazów

Modele sprawdzone w projekcie:

- `SD-Turbo` — podstawowy model testowy; live generation sprawdzone.
- `SDXL-Turbo` — dodatkowy model regresyjny; live generation sprawdzone.
- `SDXL-Base-1.0` — rozpoznawany przez routing, ale niezakwalifikowany testem live w ostatnim audycie z powodu ograniczonego zapasu pamięci.

### Upscaling

- `RealESRGAN-x4plus` i `RealESRGAN-x4plus-anime` — modele dostępne przez API Lemonade, dynamicznie wykrywane w katalogu.
- Lokalny Real-ESRGAN v3 — osobny adapter Python/PyTorch, wykorzystujący checkpointy dołączone do wheel.

Macierz kwalifikacji opiera się na odczycie katalogu Lemonade `2026.50.7` z 2026-12-07; to wersja zaobserwowana podczas testów, nie deklarowane minimum kompatybilności. Pełna macierz i ograniczenia są opisane w `docs/model-qualification-linux.md`.

## Weryfikacja instalacji i diagnostyka

```bash
image-agent --help
"$HOME/.local/share/image-agent/releases/0.2.0/venv/bin/python" -m pip check
```

Jeżeli instalacja nie powiedzie się:
- sprawdź wersję `python3.14 --version`;
- sprawdź dostępność `python3.14 -m venv --help`;
- sprawdź dostęp do GitHub Releases i PyPI;
- sprawdź, czy katalog docelowy nie istnieje już z innej instalacji.

Instalator weryfikuje sumę SHA-256 przed instalacją wheel i wykonuje `image-agent --help` w nowym środowisku przed aktywacją polecenia użytkownika.

## Zakres instalatora

Instalator obejmuje wyłącznie aplikację Image Agent i jej wymagane zależności Pythona. Nie obejmuje:
- instalacji Pythona, Bash, curl ani narzędzi systemowych;
- instalacji lub konfiguracji Lemonade;
- pobierania modeli LLM, modeli generowania obrazów ani modeli upscale;
- instalacji opcjonalnego PyTorch/OpenCV;
- zmian globalnej konfiguracji systemu.

Źródła wymagań i kwalifikacji modeli: `pyproject.toml`, `docs/acceptance-scope-linux.md`, `docs/model-qualification-linux.md`.


## Skrót pulpitu dla instalacji pipx

Instalacja wheel przez pipx nie uruchamia skryptów post-install. Po instalacji lub aktualizacji GUI utwórz/odśwież wpis menu i skrót pulpitu poleceniem:

```bash
image-agent-desktop-install
```

Polecenie instaluje pliki wyłącznie w katalogach użytkownika:
- wpis menu: `~/.local/share/applications/image-agent.desktop`;
- ikona: `~/.local/share/icons/hicolor/scalable/apps/image-agent.svg`;
- skrót pulpitu: katalog wskazany przez `xdg-user-dir DESKTOP` (zwykle `~/Desktop`).

Skrót wskazuje bezpośrednio na GUI w środowisku pipx, więc nie wymaga dodawania `~/.local/bin` do `PATH`. Nie używa `sudo` ani nie zmienia konfiguracji systemowej.
