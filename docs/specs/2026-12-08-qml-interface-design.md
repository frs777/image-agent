# Image Agent 0.3.0 — projekt interfejsu QML

## Cel i granice

Dokument określa zaakceptowaną podstawę jednostronicowego interfejsu desktopowego w Qt Quick/QML dla wersji 0.3.0.

Na tym etapie jest to specyfikacja układu i zawartości. Pierwszy prototyp ma być statyczny: bez podłączenia backendu, uruchamiania modeli, zapisywania wyników ani wykonywania operacji na obrazach. Nie zmieniać konfiguracji ani istniejącej instalacji.

## Struktura głównego widoku

1. **Górny pasek**
   - wybór języka interfejsu: polski / angielski;
   - bieżący status aplikacji.
2. **Wybór operacji**
   - dokładnie jedna aktywna operacja naraz;
   - wybór pojedynczy (radio): Generowanie, Skalowanie, Zmiana formatu pliku.
3. **Panel parametrów**
   - zawartość zależna od wybranej operacji;
   - wszystkie pola danej operacji widoczne razem.
4. **Podgląd obrazu**
   - wyraźna, istotna część głównego widoku;
   - prezentuje bieżący wynik generowania lub skalowania;
   - pusty stan, gdy nie ma jeszcze obrazu;
   - docelowo możliwość obejrzenia wyniku przed zapisaniem.
5. **Dolny panel informacji operacyjnych**
   - postęp, wynik, ostrzeżenia i błędy.

## Pola operacji

### Generowanie

Wszystkie poniższe pola są widoczne jednocześnie:

- prompt — przyjmuje tekst w dowolnym języku;
- automatyczne rozpoznanie języka promptu i tłumaczenie na angielski przed generowaniem;
- wybór modelu graficznego;
- osobny wybór modelu LLM;
- wybór rozmiaru obrazu: standardowe rozmiary z listy albo opcja własna z dwoma polami szerokość × wysokość (np. 1024 × 768);
- liczba kroków (Steps);
- CFG Scale;
- format pliku wynikowego.

### Skalowanie

- wybór pliku źródłowego;
- wybór modelu skalującego;
- wybór skali: wartości standardowe z listy albo opcja własna z jednym polem mnożnika (np. × 7).

### Zmiana formatu pliku

- wybór pliku źródłowego;
- wybór docelowego formatu pliku.

## Podgląd

Podgląd ma być widoczny w głównym widoku i nie może zostać pominięty w prototypie. Powinien zapewniać czytelną prezentację aktualnego obrazu wynikowego oraz pusty stan przed uzyskaniem wyniku. Docelowy przepływ ma umożliwiać sprawdzenie obrazu przed jego zapisaniem.

## Status, postęp, wyniki i błędy

Dolny panel ma rozróżniać:

- statusy, np. gotowy, przetwarzanie, zakończono;
- pasek postępu i informację o aktualnie wykonywanej operacji;
- dostępne metadane wyniku: ścieżka zapisu, format, wymiary, czas wykonania;
- ostrzeżenia;
- błędy krytyczne.

Błędy muszą być przedstawiane jawnie i użytecznie. Nie zastępować szczegółowej diagnostyki jednym ogólnym komunikatem o niepowodzeniu. W miarę dostępnych danych wskazywać etap, na którym wystąpił problem.

## Wstępny układ

- góra: wybór języka i status aplikacji;
- obszar główny: wybór operacji, parametry oraz podgląd;
- dół: postęp, informacje o wyniku, ostrzeżenia i błędy.

Rozważany jest układ z kontrolkami po lewej i dużym podglądem po prawej, ale dokładne położenie i proporcje paneli nie są jeszcze zatwierdzone.

## Decyzje pozostawione na później

Nie zatwierdzono jeszcze:

- konkretnych list i wartości domyślnych rozmiarów, skali, liczby kroków ani CFG Scale;
- dokładnych proporcji, wymiarów i położenia paneli;
- stylu wizualnego, kolorystyki i szczegółów responsywności.

Nie należy przedstawiać tych elementów jako uzgodnionych ani samodzielnie ustalać ich w specyfikacji implementacyjnej bez przeglądu prototypu.

## Kryterium pierwszego prototypu

Pierwszy prototyp QML ma pokazać opisany jednostronicowy układ, trzy tryby operacji, komplet pól właściwych dla każdego trybu, podgląd z pustym stanem oraz dolny panel statusu/postępu/wyników/ostrzeżeń/błędów. Kontrolki mogą być na tym etapie wyłącznie prezentacyjne. Integracja z backendem i rzeczywiste wykonywanie operacji wymagają osobnego etapu.
