# SolarMesh 6.6-rc6 · raport z weryfikacji

Wersja 6.6-rc6 utrzymuje obsługę solar.local podczas OTA. Test usługi na komputerze potwierdził wywołanie obsługi mDNS po uzbrojeniu OTA. Połączenie z routerem i odpowiedzi na rzeczywiste zapytania mDNS wymagają próby na sprzęcie.

**Werdykt** — gotowy do próby na stole. Brak podłączonego ESP32-C3, E22P i INA3221. Wyniki obejmują kompilację i testy na komputerze. Symulacja wykonuje kod C++ z projektu z kontrolowanymi odpowiedziami urządzeń i zegara. Nie odwzorowuje fizycznych opóźnień SPI, przerwań kontrolera, zakłóceń radiowych, poboru mocy ani zapisu do prawdziwego flash. Nie ma oryginalnego archiwum R02. Przyczyna historycznego błędu −707 pozostaje niepotwierdzona.

## Zmiany w 6.6

Zmieniono wyświetlanie danych, obsługę pozycji w ogłoszeniach i raporty MQTT. Format historii we flash i częstość próbkowania pozostają bez zmian. Przy 50 sąsiadach współrzędne zajmują 400 B statycznie. Bufor /diag rezerwuje 4600 B i dodaje 80 lub 100 B na zajęty wpis w zależności od obecności pozycji. Błąd przy składaniu odpowiedzi zwraca HTTP 503. Bufor nadawczy MQTT ma 640 B. Pozostały zapas aplikacji to około 0,12% partycji. Po zmianach panelu sprawdzaj rzeczywisty rozmiar BIN. Pełny przebieg statyczny całego drzewa pochodzi z audytu 6.4. Dla 6.6 ponowiono analizę 32 jednostek wariantu SQ6RT.

## Funkcje i zabezpieczenia pracy stacji

- Radio sprawdza siedem etapów zastosowania zapisanego profilu. Błąd PROFILE zatrzymuje start i pozostawia diagnostykę. W logu USB jest kod błędu. Parametry GPIO, SPI, zasilania oraz nastawy mocy pozostają bez zmian. Ponowienia startu odbiornika dzieli co najmniej 40 ms, bez czekania w pętli. Błędne oszacowanie czasu pakietu ma limit zastępczy 4 s. Kolejka obsługuje także priorytet 255.
- Wi-Fi sprawdza stan połączenia do czterech razy na sekundę poza zmianą trybu. Serwer nadal obsługuje klientów w każdym obiegu. Zmiana IP powoduje ponowne otwarcie serwera. Po nieudanym otwarciu ponawia próbę po 2 s. Brak łączności z routerem przez ok. 45 s poza OTA uruchamia AP. Po błędzie gniazda mDNS kolejna próba następuje po 5 s.
- BLE używa jednego połączenia i istniejącej kolejki. Przy uruchomieniu BLE interwał rozgłaszania wynosi 100–150 ms, przy uruchomieniu razem z Wi-Fi 200–300 ms. W trybie łączonym stacja Wi-Fi używa oszczędzania energii modemu. Odrzucony start usługi lub rozgłaszania BLE zwalnia zasoby i zachowuje działającą stację Wi-Fi. Obsługa poleceń korzysta ze stałego bufora. Serwis pokazuje problemy Wi-Fi, liczbę ponowień serwera, błędy startu BLE i przepełnienia kolejki BLE.
- Dane na żywo z INA3221 korzystają z krótszej odpowiedzi HTTP. Numer próbki wykrywa utracone odczyty. Bilans pomija przerwy. Widok wygasza ruch po utracie danych. Wykresy i eksport uwzględniają okresy przywrócone z pamięci. Wartości po zmianie kalibracji są zerowane. Czas pracy w panelu i MQTT korzysta z 64-bitowego zegara ESP.
- Aktualizacja OTA zapisuje tryb sieci przed przełączeniem partycji. Po restarcie odtwarza usługę WWW na 60 minut. Przeglądarka sprawdza nowy start, inną partycję, identyfikator ELF i stan RX. Przepływ danych MQTT i zapisy historii są ograniczone na czas aktualizacji. Utrata ostatniej odpowiedzi powoduje próbę potwierdzenia startu. Po utracie zasilania w trakcie przesyłania konieczna jest nowa sesja.

## Wyniki na komputerze

| Próba | Wynik |
|---|---|
| Obraz ESP32-C3 | 1 309 120 B z 1 310 720 B. Pozostało 1 600 B. esptool potwierdził 6 segmentów, sumę kontrolną oraz wewnętrzny hash obrazu. |
| RAM | PlatformIO podaje 77 668 B statycznie. Wartość nie obejmuje wszystkich alokacji podczas pracy Wi-Fi, BLE i HTTP. |
| Archiwum | 368 symulowanych dni obejmuje zmianę czasu w Polsce, niepełne pomiary, przerwę w odbiorze, restart programu i licznika, odrzucenie duplikatów, zapis JSON i CSV. Paho 2.1.0 odebrał raporty z testowego serwera na lokalnym interfejsie zwrotnym. Pominięto zapamiętany raport przy subskrypcji. Brak próby na Macu i ze sprzętowym wydawcą MQTT. |
| Mapa i prognoza | Sprawdzono kodowanie i odczyt pozycji, ogłoszenia bez pozycji, zmianę wpisów w tabeli 50 węzłów, odległość, filtrowanie i eksport bez pozycji. Test w Chromium obejmuje alarmy wizualne, automatyczny i ręczny pobór, brak Wh i niepełne godziny, wykres roczny i błędny import. Nie sprawdzono odsłuchu alarmu. |
| Start i stan radia | Próby TCXO, błędy −706 i −707, brak układu, DIO2, błędy zapisanego profilu, BUSY, zły stan RX oraz pomijanie kontroli podczas TX i oczekującego IRQ przeszły test. |
| MeshCore | 20 000 cykli RX → decyzja o przekazaniu → TX w Dispatcher z symulowanym układem radiowym. Po każdym cyklu wróciło osiem dostępnych pakietów. Sprawdzono CRC, brak przerwania TX, błąd startu TX, zajęty kanał i powrót po wyczerpaniu puli. Test podstawia decyzję o przekazaniu. |
| Sieć | 10 000 cykli Wi-Fi z BLE → AP → wyłączenie. Także zmiana adresu, brak konfiguracji, utrata Wi-Fi, usterka serwera i startu BLE, wygaśnięcie usług, restart i przepełnienie zegara. Sterowniki sieci i stos BLE są atrapami. |
| Energia | 60 dób symulowanego zegara, 5 184 000 kolejnych odczytów, 2 880 zapisów do pamięci wirtualnej. Sprawdzono przepełnienie 32-bitowego czasu, ubytki próbek, histerezę alarmu, brak miejsca, zmianę boczników i powrót do poprzedniego zapisu po błędzie CRC. |
| Aktualizacja | Test C++ weryfikuje deskryptor, fragmenty, SHA-256 i odmowę przełączenia przy błędzie zapisu zamiaru restartu. Test obejmował także przejście z panelu 6.5 na 6.6 z atrapą serwera ESP. Chromium przesłał pełny BIN przy utracie żądania i potwierdzeń w okolicy 10%, 34%, 90%. Potwierdzono ponowne łączenie, oczekiwanie na kontrolę RX, odświeżenie i ostrzeżenie o innym obrazie. |
| Panel i instalator | Sprawdzono pobieranie raportu TXT, powrót do uśpionej karty i szerokości 320, 390, 720, 780, 800, 1024 i 1440 px, kierunki przepływu i wygaśnięcie odczytów. Nowe testy obejmują średnie ważone RX, porównanie okresów i niekompletne pomiary, obsługę wykresu z klawiatury, sortowanie, filtrowanie, pliki CSV, wybór doby, obliczenia dla Wp oraz pamięć preferencji. Cztery testy instalatora USB używają atrap portu i esptool. |

Uruchomienie całego zestawu opisuje BUILD_PL.txt. Wyniki zawiera audyt/testy.txt.

## Analiza statyczna i zależności

Cppcheck 2.22.0 analizował drzewo źródeł C i C++ z katalogów src, examples, variants/sq6rt oraz lib. Oddzielny przebieg obejmował 32 jednostki projektu wybrane przez kompilację SQ6RT z nagłówkami i przybliżonym zestawem makr. Wyniki tego przebiegu są w audyt/sq6rt.txt. Pozostało 57 ostrzeżeń i zero zgłoszeń kategorii error. Są to 40 wskazań rzutowań, 16 nazw powtórzonych w hierarchii dziedziczenia i jedno wskazanie dotyczące client w MyMesh.cpp. W tej ostatniej ścieżce kod sprawdza wynik putClient i wraca przy braku klienta.

Pełny przebieg w audyt/cale-drzewo.txt zawiera również 55 zgłoszeń kategorii error. Wśród nich 48 dotyczy składni z makrami platformowymi. Pozostałe wskazania dotyczą opcjonalnych ekranów, parsera GCM, przesunięć bitowych w Crypto i ed25519 oraz bufora tymczasowego tinycrypt. Analizator bez pełnej konfiguracji poszczególnych bibliotek nie rozstrzyga tych przypadków. Nie wszystkie warianty sprzętu zostały przeanalizowane poprawnie. Nie zmieniano implementacji kryptografii dostawców.

Sprawdzono tagi projektów [NimBLE-Arduino](https://github.com/h2zero/NimBLE-Arduino/tags), [Arduino-ESP32](https://github.com/espressif/arduino-esp32/tags), [RadioLib](https://github.com/jgromes/RadioLib/tags) i [PlatformIO Espressif32](https://github.com/platformio/platform-espressif32/tags). Zachowano NimBLE 1.4.3, Arduino-ESP32 2.0.17, RadioLib 7.8.1 z lokalnymi poprawkami i platformę 6.11.0. Dostępne są nowsze główne wersje. Zmiana API BLE, obsługi watchdogów i lokalnych modyfikacji radia wymaga osobnego porównania na module. Nie zmierzono oszczędności energii ani zasięgu.

## Odbiór na sprzęcie

Wykonaj próby z START.txt. Sprawdź sygnał RX, TX i przekazanie na drugim węźle, 10 zimnych startów, zgodność kierunków i wskazań INA z miernikiem, działanie po utracie Wi-Fi oraz co najmniej dobę pracy. Obserwuj najniższy stan wolnej pamięci i największy wolny blok przy wielokrotnym użyciu BLE, Wi-Fi i WWW. Przetestuj OTA na stole. Automatyczny powrót wymaga zgodnego panelu i ponownej dostępności tego samego adresu. Cofnięcie zależy od bootloadera. Kontrola RX potwierdza tryb radia. Dopiero pakiety od drugiego węzła potwierdzą realny odbiór.
