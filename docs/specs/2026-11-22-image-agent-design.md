# Image Agent — projekt model-agnostic Lemonade Image Orchestrator

## Cel

Utworzyć niezależny projekt lokalnego agenta graficznego dla OpenCode, który interpretuje polecenia użytkownika po polsku i wykonuje operacje na obrazach przez modele oraz API lokalnego Lemonade. Architektura nie może być związana z rodziną Stable Diffusion ani z nazwami konkretnych modeli.

## Zatwierdzone założenia

- Katalog projektu: `/home/frs/Projekty/image-agent/`.
- Agent docelowo jest natywnym subagentem OpenCode; projekt nie tworzy osobnego serwera MCP ani drugiej aplikacji-agentowej.
- Interpreter poleceń: lokalny `Qwen2.5-1.5B-Instruct-GGUF-Q6_K` (ID widoczne w `GET /v1/models`); nie pobierać ani nie instalować modeli.
- Silnik wykonawczy: istniejący Lemonade Server, domyślnie lokalny adres `http://127.0.0.1:13305`.
- Modele graficzne i upscalery są wykrywane dynamicznie z `GET /v1/models`; nie kodować SDXL-Turbo ani SD-Turbo jako jedynych obsługiwanych generatorów.
- Pierwsze wykryte modele obrazu: `SD-Turbo`, `SDXL-Turbo`; upscalery: `RealESRGAN-x4plus`, `RealESRGAN-x4plus-anime`. Są to bieżące przykłady, nie zamknięta lista.
- Nie zakładać, że sama obecność modelu na liście dowodzi obsługi danej operacji. Możliwości wynikają z metadanych i jawnych, przetestowanych adapterów.
- Operacje docelowe: generowanie, upscaling, dokładne skalowanie wymiarów, konwersja, ograniczanie palety/rozmiaru oraz inspekcja parametrów obrazu.
- Kompresja: dla PNG optymalizacja i redukcja palety z zachowaniem alfa; dla JPEG/WEBP próby malejących poziomów jakości. Jeżeli `max_bytes` nie jest osiągalny, zapisać najmniejszy poprawny wariant i zwrócić status `limit_not_met` wraz z rzeczywistym rozmiarem.
- Skalowanie wymiarów (resize) i upscaling AI są odrębnymi operacjami.
- Skala natywna modelu AI i końcowa skala obrazu to dwa różne parametry. Real-ESRGAN Python `--outscale` może po rekonstrukcji AI wykonać dodatkowy resize; nie wolno zakładać, że każdy backend/API udostępnia tę funkcję.
- Warianty Real-ESRGAN mają różne natywne skale i zastosowania (m.in. x4plus ogólny, x2plus ogólny, general-x4v3, anime x4, anime-video). Dostępność upstream nie oznacza dostępności w lokalnym Lemonade.
- Adapter może przekazywać parametr skali wyłącznie wtedy, gdy jest on potwierdzony w kontrakcie API/modelu. Puste `recipe_options` nie potwierdza obsługi `upscale_factor`; nie wolno usuwać walidacji ani po cichu ignorować wartości.
- Domyślny katalog wynikowy: `/home/frs/Obrazy/lemonade`, konfigurowalny przez `IMAGE_AGENT_OUTPUT_DIR`. Gdy użytkownik nie poda ścieżki pliku, aplikacja dobiera opisową nazwę zależną od operacji; kolizja nazwy powoduje wybór kolejnego wolnego sufiksu. Jawna ścieżka użytkownika ma pierwszeństwo. Jeśli jawna ścieżka jest poza skonfigurowanym katalogiem wynikowym, aplikacja zachowuje oryginalny plik i po udanym zapisie tworzy dodatkową, nie-nadpisującą kopię w katalogu wynikowym; jej ścieżkę zwraca w `details.additional_output_path`. W katalogu docelowym używa sufiksu liczbowego przy kolizji i nie tworzy kopii, jeśli wynik już tam znajduje się.
- Wyniki nie mogą nadpisywać istniejących plików bez jawnej zgody użytkownika.
- Nie zmieniać globalnej konfiguracji OpenCode, modelu głównego, istniejącego `image-studio`, instalacji Lemonade ani zainstalowanych modeli.
- Bez commitów i bez operacji destrukcyjnych.

## Stan środowiska potwierdzony przed projektem

- `lemonade list` wykazało lokalnie Qwen3-0.6B-GGUF, SD-Turbo, SDXL-Turbo, RealESRGAN-x4plus i RealESRGAN-x4plus-anime.
- `GET http://127.0.0.1:13305/v1/models` zwraca HTTP 200 i metadane modeli, w tym `id`, `labels`, `recipe`, `downloaded`, `checkpoints` i `recipe_options`.
- Dla Qwen3-0.6B-GGUF zwrócone etykiety obejmują `chat`, `reasoning`, `tool-calling`.
- Dla SD-Turbo i SDXL-Turbo zwrócone etykiety obejmują `image`; dla RealESRGAN zwrócone etykiety obejmują `upscaling`, `on-demand`, `image`.
- `/docs` i `/openapi.json` na porcie 13305 zwróciły HTTP 404; nie wolno traktować tych ścieżek jako dostępnej specyfikacji API.

## Architektura

### 1. Interpreter poleceń

Lokalny LLM otrzymuje polecenie w języku naturalnym i rozpoznaje jego znaczenie: typ zadania, opis obrazu, kontekst, wymagania oraz dane, których nie da się bezpiecznie wywnioskować prostymi regułami. Nie wykonuje operacji systemowych ani nie wybiera arbitralnie modeli wykonawczych. Jego wynik jest walidowany przez kod. Interpreter nie powinien wykonywać obliczeń jednostek ani normalizacji, które można przeprowadzić deterministycznie w Pythonie.

### 2. Katalog modeli i możliwości

Klient pobiera katalog z `GET /v1/models`. Wewnętrzny rejestr możliwości wiąże modele z operacjami na podstawie metadanych oraz adapterów jawnie wspartych testami. Nieznany model pozostaje wykryty, ale nie jest automatycznie uruchamiany jako generator/upscaler, dopóki nie ma rozpoznanego kontraktu.

### 3. Adaptery Lemonade

Każdy typ operacji ma osobny adapter HTTP, z własnym schematem żądania, obsługą błędów i testami kontraktowymi. Pierwsza implementacja obejmuje tylko endpointy potwierdzone w dokumentacji/API danej wersji Lemonade. Nie zgadywać endpointów ani nazw pól. W szczególności należy osobno potwierdzić kontrakt generowania obrazu i endpoint upscalingu `/v1/images/upscale` przed implementacją.

### 4. Przetwarzanie lokalne

Operacje niezależne od modelu (dokładny resize, konwersja, inspekcja, paleta, kompresja) są realizowane przez wydzielone funkcje Python. Ta warstwa odpowiada też za walidację schematu, przeliczanie jawnych jednostek rozmiaru na bajty na podstawie oryginalnego polecenia oraz kanonizację aliasów formatów. Gdy polecenie zawiera kilka niejednoznacznych limitów, aplikacja odrzuca je zamiast zgadywać. Biblioteki zewnętrzne nie są instalowane automatycznie; zależności muszą być sprawdzone w środowisku i opisane przed ich dodaniem.

### 5. Agent OpenCode

Plik agenta jest lokalnym artefaktem projektu, a nie automatycznie instalowaną konfiguracją globalną. Po przetestowaniu zostanie przygotowany w formacie zgodnym z aktualną wersją OpenCode. Wpięcie do konfiguracji użytkownika nastąpi dopiero po osobnej zgodzie.

## Przepływ zadania

1. Odczytaj polecenie użytkownika.
2. Wywołujący przekazuje wyłącznie polecenie w języku naturalnym. Interpreter LLM zwraca wewnętrzny, walidowany obiekt intencji (JSON nie jest formatem wejściowym CLI ani kontraktem wywołującego).
3. Python waliduje schemat i parametry oraz deterministycznie normalizuje dane możliwe do odczytania z oryginalnego polecenia (np. jednostki limitu i aliasy formatów).
4. Katalog modeli i rejestr adapterów wybierają wykonawcę obsługującego żądaną zdolność.
5. Adapter wykonuje operację przez Lemonade API albo lokalny proces obrazu.
6. Wynik jest zapisywany do nowej ścieżki; istniejący plik powoduje bezpieczny błąd lub prośbę o zgodę.
7. Inspekcja odczytuje rzeczywiste wymiary, format, tryb kolorów i rozmiar pliku.
8. Agent zwraca ścieżkę, użyty model/adapter i faktyczne parametry wyniku.

## Obsługa błędów i granice bezpieczeństwa

- Niedostępny serwer: zwrócić czytelny błąd połączenia, bez automatycznego restartu Lemonade.
- Model bez rozpoznanej zdolności: pominąć go jako wykonawcę i podać powód.
- Niepoprawna odpowiedź Qwen/JSON: odrzucić i wykonać najwyżej jedną kontrolowaną próbę ponownego parsowania; nie uruchamiać operacji na podstawie niezwalidowanych danych.
- Nieobsługiwane wymiary/parametry: zgłosić ograniczenie adaptera; nie zmieniać po cichu wartości.
- Błąd API: zachować diagnostykę statusu i treści odpowiedzi bez ujawniania sekretów.
- Nadpisywanie, usuwanie, pobieranie modeli, instalowanie zależności i zmiany globalnej konfiguracji wymagają osobnej zgody.

## Kryteria akceptacji

- Katalog modeli jest odczytywany dynamicznie, a kod nie zakłada stałej listy modeli SD.
- Nowy model o znanej, wspieranej zdolności może zostać użyty bez zmian logiki routingu; nowy, nieznany typ wymaga adaptera.
- Interpreter obsługuje polskie polecenia i zwraca walidowalny obiekt zamiaru.
- Generowanie i upscale przechodzą testy kontraktowe z lokalnym Lemonade.
- Resize nie jest mylony z upscale AI.
- Kontrola pliku sprawdza wynik na dysku, nie tylko deklarowane parametry żądania.
- Istniejące pliki nie są nadpisywane bez zgody.
- Testy jednostkowe, integracyjne i `git diff --check` przechodzą.

## Zakres pierwszego etapu

Pierwszy etap obejmuje dokumentację kontraktów, katalog modeli/zdolności, interpreter i testy jednostkowe. Następne etapy dodadzą adaptery generowania i upscale dopiero po potwierdzeniu ich dokładnych kontraktów dla zainstalowanej wersji Lemonade. Projekt nie będzie na tym etapie instalowany globalnie ani podpinany do konfiguracji OpenCode.


## Tymczasowa polityka docelowego powiększenia 2× i TODO

Do czasu obsługi innego modelu/backendu nie przekazujemy `upscale_factor=2` do obecnego adaptera Lemonade. Dla pipeline'u generowania obrazu, gdy wymagany wynik ma być 2× większy od bazowego planowanego rozmiaru, przygotowujemy obraz wejściowy o połowie docelowej szerokości i wysokości, a następnie wykonujemy natywny AI upscale 4×. Przykład: planowany rozmiar bazowy 1024×1024 → generowanie 512×512 → AI upscale 4× → wynik 2048×2048, czyli 2× względem planowanego rozmiaru bazowego. To nie jest natywny AI upscale 2×. Dla istniejącego obrazu źródłowego nie stosować tej procedury automatycznie, jeśli zmieniałaby jego zamierzone wymiary lub znaczenie polecenia.

TODO:
- sprawdzić, czy Lemonade pozwala dodać/wykryć `RealESRGAN_x2plus` lub `realesr-general-x4v3` jako wspierane recipe/model;
- alternatywnie dodać osobny adapter do Pythonowego Real-ESRGAN z obsługą `--outscale`;
- przed implementacją potwierdzić sposób dystrybucji wag, interfejs wykonawczy, wymagania runtime i zgodność licencyjną;
- nie pobierać ani nie instalować modeli/dependencies bez osobnej zgody użytkownika.
