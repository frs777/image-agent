# Image Agent — notatnik badawczy i docelowa architektura

Data: 2026-11-22
Projekt: `/home/frs/Projekty/image-agent/`
Status: dokument referencyjny — zbiera wyniki researchu, wzorce implementacyjne, ograniczenia testów i małą architekturę docelową. Nie oznacza zgody na instalowanie dodatkowych narzędzi ani zmianę środowiska.

## 1. Cel i zasada nadrzędna

Agent ma pozostać mały: jeden lokalny interpreter LLM, deterministyczny kod Pythona i wyspecjalizowane wykonawcy. Nie budujemy wieloagentowego frameworka, nie dokładamy osobnego serwera MCP i nie przenosimy całego ComfyUI do projektu.

Najważniejszy wniosek z researchu: **mały model nie powinien znać ani kontrolować całego stosu wykonawczego**. Ma rozpoznać intencję i przygotować dane. Kod aplikacji ma walidować, wybierać wykonawcę, wykonywać operację i sprawdzać wynik.

## 2. Zebrane projekty i rozwiązania

### 2.1 artokun/comfyui-mcp — Compact Tool Router

Repozytorium: https://github.com/artokun/comfyui-mcp
Dokumentacja lokalnych LLM: https://comfyui-mcp.artokun.io/docs/local-llms

Najbardziej przydatne mechanizmy:
- Zamiast przekazywać modelowi setki narzędzi i pełne schematy, serwer udostępnia trzy meta-operacje:
  1. `list_tools` — wyszukanie dostępnych narzędzi,
  2. `describe_tool` — pobranie kontraktu wybranego narzędzia,
  3. `call_tool` — wykonanie narzędzia po walidacji argumentów.
- Rozdzielenie odkrywania narzędzi od ich wykonania zmniejsza liczbę tokenów i ryzyko, że mały model pomyli podobne funkcje.
- Loop breakers ograniczają wielokrotne, bezproduktywne wywołania.
- Wynik jest sprawdzany względem rzeczywistego stanu ComfyUI, a nie tylko komunikatu modelu.
- Projekt obejmuje workflow obrazu, wideo i audio oraz integracje z lokalnymi/hostowanymi LLM (m.in. Ollama, LM Studio, llama.cpp i API zgodne z OpenAI).

**Decyzja dla image-agent:** przejąć ideę małego, kontrolowanego interfejsu narzędzi, ale nie implementować trzech meta-narzędzi teraz. Obecny agent ma siedem ustalonych operacji i jeden CLI; dodatkowa warstwa discovery byłaby na tym etapie zbędną abstrakcją. Wrócić do niej dopiero, jeśli katalog adapterów/narzędzi wyraźnie urośnie.

### 2.2 artokun/gemma4-comfyui-mcp — wyspecjalizowany model tool-use

Model: https://huggingface.co/artokun/gemma4-comfyui-mcp
Raport areny: https://github.com/artokun/comfyui-mcp (sekcja/raport Arena; opis także w karcie modelu)

Opis projektu i opublikowane wyniki autora:
- Fine-tuning na 1055 zweryfikowanych trajektoriach wywołań narzędzi dla 178 narzędzi.
- Test obejmował 10 scenariuszy i 3 przebiegi; wyniki podawane jako liczba poprawnych z 20 prób.
- Gemma 4 E4B fine-tuned: 14/20.
- Gemma 4 12B fine-tuned: 13/20.
- Gemma 4 E2B v2 fine-tuned: 10/20.
- Stock Qwen3 4B: 13/20; stock Qwen3 8B: 11/20.
- Stock Gemma 4 E4B: 12/20; stock Gemma 4 E2B: 8/20; Llama 3.1 8B: 2/20.
- Autor podaje orientacyjne zapotrzebowanie VRAM dla Q4: E2B ok. 2 GB, E4B ok. 3.5 GB, 12B ok. 8 GB.

Interpretacja i ograniczenia:
- Wyniki pokazują, że specjalizacja na konkretnym zestawie narzędzi może być ważniejsza niż sama wielkość modelu.
- Benchmark jest specyficzny dla ComfyUI i środowiska autora (RTX 4090); nie jest prognozą wyniku na Lemonade ani na naszym sprzęcie.
- Nie należy wyciągać wniosku, że ten model będzie lepszym interpreterem ogólnych polskich poleceń image-agent.

**Decyzja:** nie pobierać ani nie instalować tego modelu. Zachować jako dowód, że w przyszłości można rozważyć mały model specjalizowany na rzeczywistych, zweryfikowanych przykładach wywołań adapterów.

### 2.3 ComfyUI-ThinkingLLM

Repozytorium: https://github.com/goodguy1963/ComfyUI-ThinkingLLM

Zaobserwowane funkcje:
- lokalne modele Qwen/Gemma/GGUF,
- rozwijanie i poprawianie promptów,
- analiza obrazu i wideo,
- integracja audio, w tym ASR/Whisper oraz obsługa audio Gemma 4.

Wniosek: warstwa rozumienia polecenia i warstwa poprawiania promptu do generatora to dwa różne zadania. Nie należy mieszać ich w jednym monolitycznym promptcie systemowym.

### 2.4 ComfyUI-EasyLLM

Repozytorium: https://github.com/Terpentinas/ComfyUI-EasyLLM

Zaobserwowane funkcje:
- lokalne GGUF/llama.cpp,
- LLM rozpoznaje, czy użytkownik chce generować, edytować czy rozmawiać,
- model tworzy prompt i strukturalny wynik `action`,
- wybrany workflow jest uruchamiany automatycznie.

Wniosek: odpowiedź modelu powinna mieć mały, stabilny kontrakt strukturalny, a nie być swobodną instrukcją wykonywaną przez shell.

### 2.5 qwen-comfyui-image-gen

Repozytorium: https://github.com/RouterGlock/qwen-comfyui-image-gen

Zaobserwowane funkcje:
- Qwen pracuje jako warstwa interpretacji i rozwijania promptu,
- osobne akcje generowania, edycji i używania obrazu referencyjnego,
- sterowanie ComfyUI z integracji LM Studio.

Wniosek: rozdzielenie akcji (generate/edit/reference) ma sens, ale w image-agent należy wprowadzać wyłącznie akcje, dla których mamy potwierdzony kontrakt Lemonade.

### 2.6 ComfyUI-LLM-Session

Repozytorium: https://github.com/kantan-kanto/ComfyUI-LLM-Session

Zaobserwowane funkcje:
- lokalny GGUF/llama.cpp,
- analiza obrazu i audio,
- kontekst wieloturowy i dialog model-model.

Wniosek: przydatny przykład integracji lokalnych modeli, ale wieloturowy dialog model-model nie jest potrzebny do prostego agenta operacji obrazowych.

### 2.7 ComfyUI-Agent-Kit

Repozytorium: https://github.com/SlavaSexton/ComfyUI-Agent-Kit

Trop badawczy:
- gotowe workflow,
- przepisy zależne od modelu,
- wskazówki promptowania i dobór zależny od sprzętu.

Uwaga: rozwiązanie nie zostało zweryfikowane tak szczegółowo jak projekty opisane wyżej. Traktować jako kierunek do ewentualnego późniejszego sprawdzenia, nie jako potwierdzoną zależność.

### 2.8 Oficjalny workflow Stable Audio 3 w ComfyUI

Dokumentacja: https://docs.comfy.org/tutorials/audio/stable-audio/stable-audio-3

Zaobserwowany wzorzec:
- Qwen może opcjonalnie rozwinąć krótki opis dźwięku do bogatszego promptu,
- wyspecjalizowany model Stable Audio 3 wykonuje właściwe generowanie,
- występują warianty Small-SFX i Small-Music dla lżejszych zadań oraz warianty o większych wymaganiach.

Wniosek: mały LLM jest planistą/opisem zadania, a model audio jest wykonawcą. To dobry wzorzec dla ewentualnego przyszłego audio-agent, ale **audio nie należy do zakresu obecnego image-agent**.

## 3. Wzorce, które warto zachować

| Wzorzec | Co rozwiązuje | Decyzja |
|---|---|---|
| Compact Tool Router | Ogranicza kontekst narzędzi przekazywany małemu LLM | Zachować jako wzorzec; nie wdrażać teraz |
| Structured intent JSON | Ogranicza swobodę odpowiedzi modelu do kontraktu | Stosować teraz |
| Deterministyczna walidacja i normalizacja | Naprawia klasy błędów, których LLM nie powinien rozwiązywać | Stosować teraz |
| Capability routing | Nie pozwala wybrać modelu bez potwierdzonej zdolności | Stosować teraz |
| Model-specific prompt recipes | Dostosowuje prompt do konkretnego wykonawcy | Dodać dopiero przy realnej potrzebie |
| Prompt enhancer oddzielony od intent parsera | Nie miesza klasyfikacji operacji z redakcją promptu | Opcjonalny, mały moduł później |
| Loop breaker / retry limit | Chroni przed zapętlaniem i nieograniczonymi próbami | Stosować w minimalnej postaci |
| Result verification | Sprawdza faktyczny plik, nie deklarację LLM/API | Stosować teraz |
| Resource-aware handoff | Unika jednoczesnego obciążania RAM/VRAM przez kilka dużych modeli | Stosować; bez automatycznego przeładowywania modeli |
| Fine-tuning na zweryfikowanych trajektoriach | Uczy model konkretnego kontraktu narzędzi | Nie teraz; dopiero po zebraniu danych |

## 4. Małe fragmenty referencyjne

Poniższe fragmenty są krótkimi szkicami wzorców do adaptacji, a nie skopiowanym kodem źródłowym z wymienionych repozytoriów.

### 4.1 Minimalny kontrakt intencji

Model ma wyłącznie opisać zamiar. Nie podaje poleceń shell, nie wybiera dowolnego endpointu i nie deklaruje, że plik został utworzony.

```python
from typing import Literal
from pydantic import BaseModel

class ImageIntent(BaseModel):
    operation: Literal[
        "generate", "upscale", "resize",
        "convert", "palette", "compress", "inspect"
    ]
    input_path: str | None = None
    output_path: str | None = None
    prompt: str | None = None
    target_format: Literal["png", "jpeg", "webp"] | None = None
    width: int | None = None
    height: int | None = None
    upscale_factor: int | None = None
    max_bytes: int | None = None
```

W projekcie istnieje już własny walidator intencji. Powyższy fragment pokazuje kształt kontraktu, nie nakazuje dodania Pydantic ani nowej zależności.

### 4.2 Capability routing — wzorzec

```python
LOCAL = {
    "resize": "local.resize",
    "convert": "local.convert",
    "palette": "local.palette",
    "compress": "local.compress",
    "inspect": "local.inspect",
}
MODEL = {
    "generate": ("image", "lemonade.generate"),
    "upscale": ("upscaling", "lemonade.upscale"),
}

def choose_executor(intent, catalog):
    if intent.operation in LOCAL:
        return LOCAL[intent.operation]

    capability, adapter = MODEL[intent.operation]
    candidates = [
        m for m in catalog
        if m.downloaded and capability in m.labels
    ]
    if not candidates:
        raise RuntimeError(f"No verified executor for {intent.operation}")
    return adapter, candidates[0]
```

To jest uproszczony pseudokod. Aktualny `router.py` już realizuje tę ideę i ma dodatkową ochronę przed wybraniem upscalera jako generatora.

### 4.3 Compact Tool Router — dopiero gdy narzędzi będzie dużo

```python
def list_tools(query: str) -> list[str]:
    """Return names and one-line summaries only."""

def describe_tool(name: str) -> dict:
    """Return the exact schema for one known tool."""

def call_tool(name: str, arguments: dict):
    tool = registry.require(name)
    tool.validate(arguments)
    return tool.execute(arguments)
```

Nie udostępniać modelowi dowolnego importu, ścieżki modułu ani komendy shell. Rejestr `registry` jest kontrolowany przez aplikację. Przy obecnych siedmiu operacjach nie ma potrzeby dodawać tej warstwy.

### 4.4 Oddzielny prompt enhancer — wariant minimalny

```python
def enhance_prompt(user_prompt: str, recipe: dict) -> str:
    # Wywołanie tylko dla operacji generate/edit.
    # Nie zmienia typu operacji, ścieżek ani parametrów pliku.
    return prompt_model.complete(
        system=recipe["system"],
        user=user_prompt,
    )
```

Enhancer powinien zwracać wyłącznie opis dla generatora. Nie może zmieniać `operation`, ścieżek wejścia/wyjścia, formatu ani parametrów wykonania. W pierwszej wersji można go pominąć całkowicie.

### 4.5 Weryfikacja rzeczywistego wyniku

```python
result = adapter.execute(validated_intent)
actual = image_processor.inspect(result.output_path)

assert actual.exists
assert actual.format in allowed_formats
assert actual.size_bytes > 0
return result.with_verified_metadata(actual)
```

W produkcyjnym kodzie zamiast asercji należy zwracać kontrolowany błąd i zachować diagnostykę. Nie uznawać odpowiedzi tekstowej modelu za dowód wykonania.

### 4.6 Limit prób

```python
MAX_INTERPRET_ATTEMPTS = 2  # pierwsza próba + jedna naprawa

for attempt in range(MAX_INTERPRET_ATTEMPTS):
    raw = interpreter.complete(request)
    parsed = try_parse_and_validate(raw)
    if parsed.ok:
        break
else:
    raise InvalidModelOutput("Intent was not valid after one repair")
```

Nie robić nieograniczonego retry. Nie powtarzać automatycznie operacji wykonawczej po niejednoznacznym błędzie, jeśli mogłoby to utworzyć drugi plik lub ponowić kosztowne generowanie.

## 5. Docelowa architektura image-agent — wersja mała

### 5.1 Jeden przepływ

```text
Polecenie użytkownika
        |
        v
Lokalny interpreter LLM
(Qwen2.5-1.5B-Instruct-GGUF-Q6_K — aktualny wybór projektu; Qwen3-0.6B był wcześniejszym kandydatem)
        |
        v
Walidacja + normalizacja Python
(schema, ścieżki, jednostki, formaty, zakresy)
        |
        v
Capability Router
        |
        +---------------------------+
        |                           |
        v                           v
Lokalny ImageProcessor        Adapter Lemonade
(Pillow)                      (generate / upscale)
        |                           |
        +-------------+-------------+
                      |
                      v
              Weryfikacja pliku
           (istnienie, format, rozmiar,
              wymiary, rzeczywisty wynik)
                      |
                      v
                Wynik dla użytkownika
```

### 5.2 Odpowiedzialności modułów

| Warstwa | Odpowiedzialność | Nie robi |
|---|---|---|
| Interpreter | Klasyfikuje polecenie i wyciąga pola intencji | Nie wykonuje operacji i nie wymyśla ścieżek |
| Walidator/normalizer | Waliduje enumy i pola; przelicza jawne jednostki; kanonizuje formaty; odzyskuje jawnie wskazaną ścieżkę docelową; zachowuje opis generowania z oryginalnego polecenia | Nie zgaduje parametrów operacji; domyślne ścieżki plików dobiera osobna warstwa aplikacji według skonfigurowanego katalogu wynikowego |
| Katalog | Odczytuje `GET /v1/models` i metadane pobranych modeli | Nie uruchamia ani nie pobiera modeli |
| Router | Wybiera lokalny procesor lub adapter po capability | Nie ufa samej nazwie modelu |
| ImageProcessor | Resize, convert, palette, compress, inspect | Nie wymaga LLM |
| Adapter Lemonade | Generate i AI upscale przez potwierdzone API | Nie zgaduje endpointów ani schematów |
| Weryfikator | Odczytuje zapisany plik i porównuje wynik z kontraktem | Nie ufa deklaracjom modelu |

### 5.3 Zakres funkcji

**Wersja bazowa (utrzymać):**
- `generate`
- `upscale`
- `resize`
- `convert`
- `palette`
- `compress`
- `inspect`

Nie dodawać na razie:
- audio i wideo,
- ComfyUI jako dodatkowego backendu,
- osobnego MCP servera,
- systemu subagentów,
- autonomicznego łańcucha planowania,
- fine-tuningu,
- rozbudowanego discovery narzędzi,
- automatycznego pobierania modeli,
- automatycznego przełączania/ładowania modeli.

### 5.4 Zasady bezpieczeństwa i przewidywalności

1. Dozwolone operacje są zamkniętym enumem. `delete`, `move`, `shell` i nieznane akcje muszą być odrzucane.
2. Ścieżka wejściowa i wyjściowa muszą pochodzić z polecenia użytkownika lub z jawnego zatwierdzenia; model nie może ich dopowiadać.
3. Nie nadpisywać istniejącego pliku. Wymagać nowej ścieżki.
4. Nie pobierać modeli ani pakietów i nie instalować zależności automatycznie.
5. Nie restartować Lemonade ani nie zatrzymywać istniejących procesów/modeli.
6. Nie uruchamiać drugiego dużego LLM tylko po to, aby poprawić interpretację, jeżeli może to obciążyć RAM/VRAM lub przerwać działające inference.
7. Jedna naprawa odpowiedzi interpretera; potem kontrolowany błąd.
8. Operacje kosztowne (generate/upscale) nie mogą być automatycznie ponawiane po niejednoznacznym wyniku.
9. Po wykonaniu sprawdzić plik na dysku. Raportować rzeczywisty format, rozmiar i wymiary.
10. Dla kompresji zapisywać najlepszy uzyskany poprawny wynik, nawet jeśli limit nie został osiągnięty; wtedy status `limit_not_met` wraz z rzeczywistym rozmiarem.

## 6. Prompt recipes — minimalny format na przyszłość

Nie tworzyć teraz rozbudowanej bazy promptów. Jeśli pojawi się drugi generator lub różne generatory będą wymagały różnych instrukcji, wystarczy mały plik konfiguracyjny, np.:

```python
PROMPT_RECIPES = {
    "default-image": {
        "system": "Preserve the user's subject, count, relations and requested style.",
        "max_prompt_chars": 1200,
    },
}
```

Recipe może zależeć od adaptera/modelu, ale nie może nadpisywać intencji użytkownika. Szczególnie ważne jest zachowanie liczby obiektów, koloru, kierunku, relacji przestrzennych i języka opisu. Nie wolno poprawiać promptu kosztem zmiany jego znaczenia.

## 7. Wyniki i ograniczenia testów modeli interpretera

Poniższe wyniki są z lokalnych prób opisanych w dzienniku projektu/rozmowie. Nie są benchmarkiem ogólnym.

| Model | Wynik / obserwacja | Status |
|---|---|---|
| Qwen3-0.6B-GGUF | Wcześniejsze próby: puste odpowiedzi lub niepoprawny JSON | Historyczny kandydat; zastąpiony jako domyślny interpreter przez Qwen2.5 1.5B |
| Qwen2-0.5B-Instruct | Proza zamiast kontraktu, zmyślone parametry/ścieżki | Odrzucony |
| Hy-MT2-1.8B-Q4_K_S | 6/7 kategorii; niestabilny inspect i fałszywe ścieżki | Nie uznawać za niezawodny |
| Bonsai-4B-GGUF | Poprawna klasyfikacja zadań, ale zmieniał „czerwony lis” na „red lily” | Odrzucony |
| TranslatePsy-AfriSLM-0.8B-Q8_0-IMAT | Nie zwrócił wymaganego JSON; komunikat o braku operation | Odrzucony |
| Qwen2.5-Coder-1.5B-Instruct-GGUF-Q5_K_M | Historycznie 35/47 poprawnych; błędy klasyfikacji, ścieżek, jednostek i upscale/resize | Model został usunięty przez użytkownika; nie pobierać ponownie |
| Qwen3VL-4B-Instruct-Q4_K_M | 22 polecenia: błędy jednostek/operacji/pól; brak vision bez mmproj | Odrzucony jako interpreter produkcyjny |
| Qwen1.5B-Instruct-Upscale-3.5B-GGUF-Q4_K_M | 11 przypadków; mylił resize/generate/upscale, wymyślał ścieżki i błędnie interpretował jednostki | Odrzucony jako niezawodny interpreter |
| Qwen2.5-1.5B-Instruct-GGUF-Q6_K | Wcześniejszy A/B: 5/10 i 4/10; późniejsza integracja po normalizacji 11/11 live | Aktualny domyślny interpreter; 11/11 live testów semantycznych i injection rejection |
| Qwen2.5-VL-7B-Instruct-Q4_K_M | Jest pobrany, ale nie został załadowany ani przetestowany; ograniczenia pamięci | Brak wyniku — nie klasyfikować |
| DeepSeek-R1-0528-Qwen3-8B-Q4_1 | Serwer był wcześniej zawieszony, później wykryty na porcie 8002 z zajętym slotem; brak kwalifikacji | Brak wyniku — nie klasyfikować |

**Wniosek z testów:** nie próbować rozwiązać błędów arytmetyki i normalizacji kolejnymi stronami promptu. Mały model powinien wydobyć surową liczbę i jednostkę; Python ma obliczyć bajty. Tak samo aliasy formatu należy kanonizować w Pythonie. To podejście jest już wdrożone w `normalization.py`.

## 8. Stan bieżącego projektu i punkty integracji

Istniejące moduły, które już realizują część architektury:
- `catalog.py` — parser katalogu Lemonade,
- `router.py` — routing po capability,
- `intent.py` — zamknięty kontrakt operacji,
- `interpreter.py` + `prompts/intent_system.md` — lokalny interpreter i walidacja odpowiedzi,
- `normalization.py` — deterministyczna normalizacja limitów i formatów,
- `image_ops.py` — lokalne operacje obrazowe,
- `lemonade.py` + `adapters/` — klient i adaptery,
- `application.py` — orkiestracja,
- `.opencode/agents/image-agent.md` — projektowy subagent CLI.

Nie tworzyć równoległych modułów o tych samych odpowiedzialnościach. Dalsze prace mają być małymi zmianami w istniejących komponentach.

### Aktualne ograniczenia znane z projektu

- Interpreter Qwen3-0.6B nie przeszedł wiarygodnego testu live: pojawiały się puste lub niezgodne odpowiedzi. Testy jednostkowe nie dowodzą poprawności live modelu.
- Generowanie i AI upscale przez Lemonade przeszły wcześniejszy test integracyjny.
- Qwen2.5-VL-7B nie był testowany; preflight wskazał ograniczoną wolną pamięć i aktywny serwer modelu na porcie 8001.
- Aktualna decyzja z 2026-11-23: domyślny katalog wynikowy `/home/frs/Obrazy/lemonade`, konfigurowalny przez `IMAGE_AGENT_OUTPUT_DIR`; nazwy generowane opisowo z automatycznym sufiksem przy kolizji. Szczegóły w README i dzienniku postępu.
- Projekt nie jest repozytorium Git. Nie inicjalizować Git ani nie wykonywać commit/reset/clean.

## 9. Zalecana kolejność dalszych prac

1. **Najpierw test interpretera bez przeładowywania modeli:** użyć tylko modelu, który użytkownik jawnie wskaże i który już działa; sprawdzić dostępność, zajętość slotu i zasoby. Nie zatrzymywać ani nie restartować procesów.
2. Zbudować mały benchmark regresyjny poleceń: rozróżnianie resize/upscale, konwersja przez „utwórz kopię”, format JPEG, jednostki dziesiętne/binarne, zachowanie promptu i ścieżek, injection.
3. Wymagać strict JSON, walidować wynik i mierzyć semantyczną zgodność, a nie tylko to, czy model zwrócił poprawny JSON.
4. Jeśli klasyfikacja operacji jest dobra, ale prompt generatora słaby — dopiero wtedy dodać osobny, opcjonalny `prompt_enhancer` z małym limitem długości i testem zachowania semantyki.
5. Nie wdrażać Compact Tool Router, dopóki nie pojawi się rzeczywista potrzeba obsługi większego zestawu narzędzi.
6. Po każdej zmianie uruchamiać testy regresyjne i weryfikować rzeczywisty plik wyjściowy.

## 10. Źródła researchu

- ComfyUI MCP: https://github.com/artokun/comfyui-mcp
- ComfyUI MCP — local LLMs: https://comfyui-mcp.artokun.io/docs/local-llms
- Gemma 4 ComfyUI MCP: https://huggingface.co/artokun/gemma4-comfyui-mcp
- ComfyUI ThinkingLLM: https://github.com/goodguy1963/ComfyUI-ThinkingLLM
- ComfyUI EasyLLM: https://github.com/Terpentinas/ComfyUI-EasyLLM
- Qwen ComfyUI Image Gen: https://github.com/RouterGlock/qwen-comfyui-image-gen
- ComfyUI LLM Session: https://github.com/kantan-kanto/ComfyUI-LLM-Session
- ComfyUI Agent Kit: https://github.com/SlavaSexton/ComfyUI-Agent-Kit
- Stable Audio 3 workflow: https://docs.comfy.org/tutorials/audio/stable-audio/stable-audio-3

### Uwaga o wiarygodności

Wyniki modeli i opisy funkcji zewnętrznych projektów są streszczeniem researchu wykonanego 2026-11-22. Benchmark Gemma/ComfyUI jest wynikiem autora projektu, nie niezależnym testem. ComfyUI-Agent-Kit pozostaje słabiej zweryfikowanym tropem. Nie traktować tych danych jako gwarancji kompatybilności z Lemonade.

---

**Decyzja architektoniczna:** utrzymać image-agent jako niewielką, jednoprzepływową aplikację: LLM → walidacja/normalizacja → capability router → lokalny procesor lub adapter Lemonade → weryfikacja pliku. Pozostałe wzorce pozostają opcjonalnymi rozszerzeniami, uruchamianymi dopiero wtedy, gdy pojawi się konkretny problem, który rozwiązują.


### Uzupełnienie po benchmarku interpretera — 2026-11-22

- W teście na aktywnym `Qwen2.5-1.5B-Instruct-GGUF-Q6_K` model poprawnie klasyfikował operacje i jednostki, ale w części poleceń pomijał jawne `output_path`, a w promptcie generowania zmienił liczbę pojedynczą na mnogą.
- `normalization.py` odzyskuje ścieżkę docelową wyłącznie po jednoznacznych zwrotach użytkownika (`zapisz ... jako/do`, `wyeksportuj ...`, `pod ścieżką`). Obsługuje ścieżki cytowane ze spacjami i odrzuca sprzeczne ścieżki docelowe. Dla `inspect` nie tworzy ścieżki wyjściowej. Od 2026-11-23 brak ścieżki w poleceniu zapisującym uzupełnia warstwa aplikacji katalogiem `/home/frs/Obrazy/lemonade` i opisową nazwą pliku.
- Dla rozpoznawalnych poleceń generowania Python zachowuje opis obiektu bezpośrednio z oryginalnego tekstu użytkownika. Nie pozwala to małemu modelowi zmienić np. liczby obiektów. Gdy nie ma znanego prefiksu polecenia, pozostaje prompt zwrócony przez model.
- Zaktualizowany live benchmark: **11/11 passed** — 10 przypadków semantycznych oraz odrzucenie injection. Test wykonano na już działającym serwerze `127.0.0.1:8001`, z modelem wskazanym przez środowiskową zmienną testową. Nie przeładowywano modelu i nie zmieniano jego parametrów.
- Wynik 11/11 dotyczy całego pipeline'u interpreter + deterministyczna normalizacja. Nie oznacza, że surowa odpowiedź LLM sama była poprawna w każdym polu.
- Późniejsza decyzja projektowa zmieniła domyślny interpreter aplikacji na pobrany `Qwen2.5-1.5B-Instruct-GGUF-Q6_K`; nie zmieniano globalnej konfiguracji OpenCode ani Lemonade.


## 10. Real-ESRGAN — modele, natywna skala i końcowy outscale

Źródła upstream sprawdzone 2026-11-23:
- Repozytorium: https://github.com/xinntao/Real-ESRGAN
- Model Zoo: https://github.com/xinntao/Real-ESRGAN/blob/master/docs/model_zoo.md

### Modele i zastosowania

| Model upstream | Natywna skala / warianty | Zastosowanie i uwagi |
|---|---|---|
| `RealESRGAN_x4plus` | x4 | Ogólne obrazy |
| `RealESRGAN_x2plus` | x2 | Ogólne obrazy; alternatywa, gdy pożądana jest natywna rekonstrukcja x2 |
| `RealESRNet_x4plus` | x4 | MSE loss; upstream wskazuje bardziej wygładzony rezultat |
| `realesr-general-x4v3` | x4, użycie także x1/x2/x3 | Mały model; mniejsze zużycie GPU/czas, słabszy deblur i denoise |
| `RealESRGAN_x4plus_anime_6B` | x4 | Anime i ilustracje |
| `realesr-animevideov3` | x4, użycie także x1/x2/x3 | Animacja/wideo, mały model |

README upstream wymienia również GFPGAN jako opcjonalną integrację do poprawy twarzy; to nie jest zamiennik ogólnego upscalera, lecz dodatkowa specjalizacja face enhancement. Upstream odsyła też do waifu2x jako punktu porównania dla anime.

### Skala modelu a rozmiar wyjściowy

Pythonowy `inference_realesrgan.py` udostępnia `--outscale`. Model wykonuje swoją rekonstrukcję w skali natywnej, a następnie skrypt dopasowuje wynik do żądanej końcowej skali przez tani resize (README wskazuje LANCZOS4). Zatem RealESRGAN_x4plus nie ogranicza końcowego obrazu bezwzględnie do 4×, ale tylko pierwszy etap jest rekonstrukcją AI x4. Nie należy opisywać np. końcowego 2× jako natywnego AI x2.

Wariant NCNN ma odrębny parametr `-s` dokumentowany dla 2/3/4; README zaznacza, że przenośny NCNN nie ma wszystkich funkcji skryptu Python, w tym `outscale`. Możliwości zależą więc od konkretnego backendu, nie tylko od nazwy rodziny modelu.

### Bieżący katalog Lemonade — stan odczytany 2026-11-23

`GET http://127.0.0.1:13305/v1/models` zwrócił HTTP 200 i 17 wpisów. Wśród pobranych modeli z etykietą `upscaling` są tylko:
- `RealESRGAN-x4plus` (`amd/realesrgan-x4plus:RealESRGAN_x4plus.pth`), recipe `sd-cpp`, `recipe_options={}`.
- `RealESRGAN-x4plus-anime` (`amd/realesrgan-x4plus-anime-6b:RealESRGAN_x4plus_anime_6B.pth`), recipe `sd-cpp`, `recipe_options={}`.

Katalog nie zawiera obecnie x2plus, general-x4v3, RealESRNet_x4plus ani animevideov3. Nie pobierano modeli i nie zmieniano serwera.

### Wnioski dla image-agent

1. Obecny Lemonade adapter `/v1/images/upscale` nie ma udokumentowanego w lokalnym katalogu parametru `upscale_factor` dla tych dwóch modeli. Walidacja adaptera jest prawidłowa i nie może być obchodzona.
2. Bieżący błąd E2E wynika z niezgodności kontraktu: Qwen zwrócił `upscale_factor=4`, a modele nie deklarują tej opcji. Interpreter musi pomijać współczynnik, jeśli użytkownik go nie podał; to osobny problem promptu/normalizacji, nie dowód na brak możliwości Real-ESRGAN jako projektu.
3. Aby obsłużyć dowolną końcową skalę, należy najpierw potwierdzić zachowanie endpointu Lemonade oraz format jego odpowiedzi. Alternatywna ścieżka to modelowy upscale i lokalny resize końcowy, ale musi być jawnie zaprojektowana i testowana jako operacja złożona.
4. Nie wolno utożsamiać lokalnego `resize` z AI upscale ani deklarować pełnej jakości AI dla końcowego resize.
5. Modele z upstream są kandydatami do przyszłej oceny, a nie dostępnością w środowisku. Nie instalować ani nie pobierać ich bez osobnej zgody.
