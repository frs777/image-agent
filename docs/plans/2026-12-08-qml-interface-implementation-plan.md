# Image Agent 0.3.0 — plan wdrożenia interfejsu Qt Quick / QML

**Status:** propozycja architektoniczna do zatwierdzenia

**Zakres:** desktopowy interfejs QML dla istniejącego projektu Python
**Dokument bazowy UI:** [2026-12-08-qml-interface-design.md](../specs/2026-12-08-qml-interface-design.md)

## 1. Cel i wynik

Dodać do Image Agent osobny interfejs desktopowy Qt Quick/QML, zachowując istniejące CLI, logikę aplikacyjną, adaptery i kontrakty operacji. Interfejs ma obsługiwać trzy zatwierdzone tryby: generowanie, skalowanie AI i zmianę formatu pliku. Wynik generowania lub przetwarzania ma być możliwy do obejrzenia przed ostatecznym zapisaniem w lokalizacji użytkownika.

Pierwszy etap implementacyjny to **statyczny prototyp QML** do oceny układu. Nie łączy się z Lemonade, nie uruchamia modeli i nie wykonuje operacji na plikach. Integracja backendu następuje dopiero po osobnej akceptacji prototypu.

## 2. Stan bazowy i ograniczenia

- Projekt jest obecnie aplikacją Python 3.14 w układzie src/image_agent; punkt wejścia CLI to image_agent.cli:main.
- ImageApplication koordynuje interpretację, wybór modelu, adaptery i przetwarzanie obrazu. Istnieją osobne adaptery generowania i upscale, klient Lemonade, inspektor obrazów i OutputWriter.
- Katalog modeli jest pobierany dynamicznie. generation_models() i interpreter_models() dostarczają odpowiednie listy do selektorów.
- Aktualne operacje aplikacyjne są synchroniczne z perspektywy wywołującego. Długich wywołań HTTP i przetwarzania obrazu nie wolno wykonywać w wątku GUI.
- OutputWriter zapisuje nowy plik bez nadpisywania. ImageApplication.run() przy jawnej ścieżce poza katalogiem wynikowym może dodatkowo skopiować wynik do skonfigurowanego katalogu. To zachowanie trzeba uwzględnić przy projektowaniu trybu podglądu.
- W pyproject.toml nie ma obecnie zależności Qt/PySide ani osobnego punktu wejścia GUI. Nie zakładać, że PySide6 lub narzędzia Qt są zainstalowane.
- Repozytorium ma niezacommitowane modyfikacje i nowe pliki niezwiązane z tym zadaniem. Implementacja musi chronić tę pracę i ograniczyć zmiany do jawnie zatwierdzonego zakresu.
- Nie instalować pakietów, modeli ani narzędzi, nie zmieniać konfiguracji, nie restartować usług, nie usuwać danych, nie wdrażać i nie publikować bez odrębnej zgody. Brak commitów i push bez zgody.

## 3. Rekomendacja architektoniczna

**Rekomendacja:** zachować modularny monolit Python i dodać QML jako warstwę prezentacji przez PySide6. Granicą GUI/backendu będzie cienki adapter Qt (QObject) udostępniający QML właściwości, sygnały i sloty. Reguły biznesowe pozostają w istniejącej warstwie aplikacyjnej i adapterach.

To wariant najmniej ingerujący w aktualny projekt. Nie wprowadza osobnego serwera, procesu backendowego ani nowego protokołu IPC.

### Podział odpowiedzialności

| Warstwa | Odpowiedzialność |
|---|---|
| QML / Qt Quick | Widoki, kontrolki, układ, walidacja prezentacyjna, wybór plików, podgląd |
| Qt Presentation Adapter | Stan widoku, sygnały, sloty, mapowanie błędów i wyników na dane UI |
| Job Runner | Uruchamianie operacji poza GUI thread, serializacja zadań, przekazywanie zdarzeń |
| Application Services | Walidacja parametrów, wybór modeli, interpretacja promptu, orkiestracja operacji |
| Existing Adapters | Lemonade, Real-ESRGAN i lokalne operacje Pillow |
| Output/Staging | Tymczasowy wynik do podglądu oraz bezpieczny zapis zatwierdzonego wyniku |

### Schemat przepływu

~~~mermaid
flowchart TD
    U["Użytkownik"] --> Q["Widoki QML"]
    Q <--> P["Qt Presentation Adapter"]
    P --> J["Job Runner / worker thread"]
    J --> A["ImageApplication / use cases"]
    A --> M["Katalog modeli i interpreter"]
    A --> B["Adaptery: Lemonade / Real-ESRGAN / Pillow"]
    B --> S["Staging — plik tymczasowy"]
    S --> P
    P --> Q
    Q -->|"Zapisz wynik"| P
    P --> O["OutputWriter — nowa ścieżka, bez nadpisania"]
~~~

## 4. Proponowana struktura modułów

Nazwy są propozycją do potwierdzenia podczas implementacji; nie oznaczają, że pliki już istnieją.

~~~text
src/image_agent/
  gui/
    __init__.py
    main.py                 # inicjalizacja QApplication i QQmlApplicationEngine
    bridge.py               # QObject: właściwości, sygnały i sloty dla QML
    jobs.py                 # worker, kolejka i przekazywanie wyników
    state.py                # jawny model stanu operacji i błędów
    staging.py              # cykl życia tymczasowych wyników
    qml/
      Main.qml
      components/
        OperationSelector.qml
        GenerationPanel.qml
        UpscalePanel.qml
        ConvertPanel.qml
        ImagePreview.qml
        OperationStatus.qml
~~~

Zasady:
- QML nie importuje modułów aplikacyjnych Pythona i nie implementuje reguł biznesowych.
- bridge.py nie wykonuje generowania ani przetwarzania obrazu; jedynie waliduje granicę wejściową, deleguje zadanie i publikuje stan.
- Nie tworzyć ogólnego frameworka pluginów ani mikroserwisów.
- CLI pozostaje niezależnym interfejsem i zachowuje dotychczasowe zachowanie.

## 5. Kontrakt GUI i model stanu

Adapter Qt powinien udostępniać co najmniej:
- właściwości: język UI, wybrana operacja, status aplikacji, postęp, lista modeli, ścieżka podglądu, metadane wyniku, ostrzeżenia i błędy;
- sloty: odświeżenie katalogu modeli, rozpoczęcie wybranej operacji, zapis zaakceptowanego wyniku, porzucenie wyniku tymczasowego;
- sygnały: zmiana stanu, postęp rzeczywisty, gotowy podgląd, zapis zakończony, ostrzeżenie i błąd.

Stan zadania powinien mieć jawne, rozłączne fazy:

~~~text
idle → validating → running → preview_ready → saving → completed
Dodatkowe przejścia: failed oraz discarding.
~~~

Zmiana trybu lub rozpoczęcie kolejnej operacji nie może po cichu zgubić aktywnego zadania ani wyniku oczekującego na zapis.

**Postęp:** nie wolno pokazywać fikcyjnego procentu. Dopóki backend nie udostępnia wiarygodnych zdarzeń postępu, UI pokazuje stan indeterminate oraz nazwę aktualnego etapu. Procent pojawi się dopiero po dodaniu rzeczywistego źródła postępu.

**Modele:** listy generatorów i LLM są pobierane dynamicznie z istniejącego katalogu. UI nie koduje nazw modeli na stałe i nie oferuje pobierania modeli. Błąd niedostępnego Lemonade jest prezentowany użytkownikowi; GUI nie uruchamia ani nie restartuje serwera.

## 6. Kluczowy kontrakt: podgląd przed zapisem

Obecne ImageApplication.run() zapisuje wynik pod wskazaną ścieżką i może wykonać dodatkową kopię, jeśli ścieżka jest poza katalogiem wynikowym. Nie należy używać tego zachowania bezpośrednio jako mechanizmu „preview, potem save”.

Przed integracją GUI trzeba dodać lub wydzielić jawny przepływ wyniku tymczasowego:
1. Operacja otrzymuje ścieżkę w kontrolowanym katalogu staging, a nie docelową ścieżkę użytkownika.
2. Istniejąca logika walidacji, routingu i adapterów nadal wykonuje operację; ścieżka staging nie może uruchamiać automatycznej kopii do katalogu wynikowego.
3. Po zakończeniu aplikacja inspektuje rzeczywisty plik i zwraca jego ścieżkę oraz metadane.
4. QML prezentuje podgląd i umożliwia zatwierdzenie lokalizacji docelowej.
5. Zapis korzysta z mechanizmu tworzenia nowego pliku bez nadpisania. Kolizja oznacza wybór innej nazwy albo jawny komunikat — nigdy ciche zastąpienie.
6. Wynik staging jest usuwany wyłącznie jako własny plik tymczasowy aplikacji po zapisaniu lub jawnym porzuceniu. Przy błędzie zachować diagnostykę; nie usuwać plików użytkownika.

Ta granica wymaga testów regresyjnych dla CLI: dotychczasowe kopiowanie jawnych wyników poza katalogiem wynikowym nie może zmienić się przypadkowo.

## 7. Etapy wdrożenia

### Etap 0 — przygotowanie i kontrola zakresu
- Ponownie sprawdzić status Git i wskazać pliki już zmienione przez inne zadania.
- Potwierdzić dostępność oraz zgodność wersji Python/Qt/PySide6 z Pythonem 3.14 i docelowym Linuxem; bez instalowania czegokolwiek.
- Ustalić osobny opcjonalny extra gui oraz osobny entry point image-agent-gui; CLI nie może wymagać Qt.
- Potwierdzić, które operacje GUI będą dostępne w pierwszym wydaniu (zgodnie z zatwierdzonym UI: generate, upscale, convert).

**Bramka:** zatwierdzenie technologii, zależności i zakresu plików przed zmianą kodu.

### Etap 1 — statyczny prototyp QML
- Zbudować jeden główny widok: górny pasek, wybór jednej operacji, panel parametrów, duży podgląd oraz dolny panel statusu/wyników/błędów.
- Przygotować trzy panele operacji z polami zgodnymi ze specyfikacją UI.
- Dodać stany demonstracyjne: brak obrazu, przetwarzanie, zakończono, ostrzeżenie i błąd.
- Dodać PL/EN dla wszystkich tekstów widocznych w prototypie.
- Używać danych przykładowych; nie łączyć backendu, nie pobierać katalogu modeli i nie otwierać/zapisywać plików.

**Bramka:** ręczny przegląd układu przez użytkownika. Nie przechodzić do integracji bez akceptacji.

### Etap 2 — adapter prezentacji i kontrakty
- Zdefiniować typowane obiekty parametrów i wyniku dla trzech operacji.
- Zaimplementować QObject z właściwościami, sygnałami i slotami; utrzymać cienką warstwę mapowania.
- Zdefiniować maszynę stanów, mapowanie błędów na etapy oraz zasady blokowania kontrolek podczas pracy.
- Dodać izolowany Job Runner. Wszystkie operacje potencjalnie blokujące, także odświeżanie modeli, wykonują się poza głównym wątkiem GUI.
- Udostępnić listy modeli z istniejącego katalogu, z obsługą pustej listy i błędów połączenia.

**Bramka:** testy jednostkowe adaptera i stanu bez uruchamiania Lemonade.

### Etap 3 — integracja operacji i staging
- Połączyć formularz generowania z walidowanym use case aplikacyjnym; zachować oddzielny wybór modelu graficznego i LLM.
- Połączyć skalowanie i konwersję z istniejącymi usługami/adapterami, bez dublowania logiki Pillow ani routingu.
- Wprowadzić jawny tryb wyniku tymczasowego, omijający automatyczną kopię CLI do katalogu wynikowego.
- Dodać inspekcję wyniku, podgląd, wybór docelowej ścieżki i bezpieczny zapis bez nadpisywania.
- Dodać obsługę błędów z etapem, typem, czytelnym komunikatem i bezpiecznymi szczegółami diagnostycznymi.

**Bramka:** testy kontraktowe i regresyjne potwierdzające brak zapisu docelowego przed akceptacją oraz niezmienność dotychczasowego CLI.

### Etap 4 — jakość interakcji i odporność
- Zapewnić obsługę klawiaturą, widoczne focus states, etykiety dostępności i czytelny kontrast.
- Sprawdzić zmianę rozmiaru okna, długie ścieżki, brak modeli, brak połączenia z Lemonade, błędne obrazy, brak uprawnień zapisu i kolizje nazw.
- Zapewnić, że błędy nie znikają pod ogólnym komunikatem i że ostrzeżenia są odróżnione od błędów krytycznych.
- Sprawdzić zamykanie aplikacji podczas pracy i cykl życia plików staging. Nie dodawać anulowania operacji, dopóki backend nie wspiera bezpiecznego anulowania.

### Etap 5 — pakowanie i wydanie
- Dodać opcjonalną zależność GUI i osobny launcher dopiero po zatwierdzeniu oraz sprawdzeniu zgodności.
- Zachować możliwość instalacji/uruchamiania CLI bez środowiska Qt.
- Opisać wymagania runtime, sposób uruchomienia GUI i diagnostykę.
- Wykonać testy smoke GUI na docelowym Linuxie oraz testy regresji CLI.
- Nie wykonywać instalacji, publikacji, release ani wdrożenia bez osobnej zgody.

## 8. Strategia testów i kryteria akceptacji

| Obszar | Weryfikacja |
|---|---|
| QML | Ładowanie głównego widoku, przełączanie trzech operacji, poprawne stany pusty/praca/wynik/błąd |
| PL/EN | Wszystkie etykiety, komunikaty walidacji, statusy i błędy mają tłumaczenia |
| Responsywność | Długie zadanie nie blokuje animacji, przewijania ani obsługi kontrolek |
| Modele | Lista pochodzi z aktualnego katalogu; brak modeli i awaria Lemonade są jawne |
| Walidacja | Błędne wymiary, brak promptu, brak pliku i nieobsługiwany format są odrzucane przed uruchomieniem |
| Staging | Wynik można obejrzeć przed zapisem; porzucenie nie zmienia plików użytkownika |
| Zapis | Nowy plik powstaje atomowo; istniejący plik nigdy nie jest nadpisywany |
| Diagnostyka | Błąd zawiera etap i użyteczną przyczynę; sekrety i tokeny są redagowane |
| Regresja | Dotychczasowe testy CLI i kontrakty ImageApplication pozostają zgodne |
| Uruchomienie | GUI uruchamia się niezależnie; brak Qt nie uniemożliwia używania CLI |

Testy jednostkowe i z atrapami backendu są podstawą. Testy live z Lemonade są osobną, opt-in bramką; nie wolno przedstawiać ich jako wykonanych bez rzeczywistego uruchomienia.

## 9. Ryzyka i działania ograniczające

1. **Blokowanie GUI:** synchroniczne wywołania aplikacji mogą zamrozić QML. Wszystkie operacje sieciowe i obrazowe muszą działać w workerze.
2. **Przedwczesny zapis:** obecny przepływ run() może skopiować jawny wynik do katalogu domyślnego. Staging musi mieć osobny, przetestowany kontrakt.
3. **Zależność Qt:** PySide6/Qt może nie być zgodny z aktualnym środowiskiem Python 3.14. Zweryfikować dostępność przed zatwierdzeniem zależności.
4. **Dublowanie logiki:** nie przenosić routingu, walidacji, tłumaczenia promptu ani obsługi obrazów do QML.
5. **Nieprawdziwy postęp:** nie symulować procentów; dodać je dopiero po udostępnieniu rzeczywistych zdarzeń backendu.
6. **Praca równoległa:** przed każdym etapem implementacji ponownie sprawdzić Git i uzgodnić konflikt plików. Nie nadpisywać zmian innych agentów.

## 10. Decyzje do zatwierdzenia

- [ ] PySide6 jako binding Python–Qt Quick oraz osobny opcjonalny extra gui.
- [ ] Modularny monolit z cienkim adapterem Qt i pracą w worker thread.
- [ ] Etap 1 jako samodzielny statyczny prototyp, z przeglądem przed integracją.
- [ ] Wynik staging i jawne zatwierdzenie zapisu jako obowiązujący przepływ dla GUI.
- [ ] Zakres pierwszej wersji GUI ograniczony do trzech zatwierdzonych operacji.

## 11. Poza zakresem

- Przepisywanie lub usuwanie CLI.
- Zmiana istniejących adapterów Lemonade/Real-ESRGAN bez wykazanej potrzeby kontraktowej.
- Instalowanie Qt/PySide6, modeli lub zależności w trakcie przygotowania planu.
- Automatyczne uruchamianie, zatrzymywanie lub restartowanie Lemonade.
- Historia obrazów, biblioteka zasobów, osobne okna ustawień i inne niezatwierdzone funkcje.
- Commit, push, publikacja, release i wdrożenie.

## 12. Następny krok

Po zatwierdzeniu decyzji z sekcji 10 rozpocząć wyłącznie Etap 0 i Etap 1: kontrolę zależności/zakresu oraz statyczny prototyp QML. Integracja backendu pozostaje osobną bramką po ocenie prototypu.

---

**Granice weryfikacji:** plan powstał na podstawie statycznego odczytu dokumentacji projektu, konfiguracji pakietu i wybranych modułów. Nie uruchamiano kodu, testów, QML, Qt ani Lemonade. Zgodność PySide6 z lokalnym środowiskiem Python 3.14 nie została jeszcze sprawdzona.
