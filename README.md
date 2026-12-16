# SolarMesh 6.6-rc10

Wersja do testu. Zmiany, wyniki i ograniczenia opisuje [AUDYT-rc10.md](AUDYT-rc10.md). Kompilacja i testy
uruchamiają się w GitHub Actions, plik `firmware.bin` jest w artefakcie `solarmesh`. Dalsza część dotyczy rc6.

# SolarMesh 6.6-rc6

W trybie SQ6RT-Solar wybierz Serwis → Domowe Wi-Fi → Szukaj sieci.
Wybierz nazwę sieci 2,4 GHz WPA Personal, wpisz hasło i kliknij Zapisz i połącz.
Po zmianie sieci odczytaj nowy adres przez svc status. Jeśli sieć jest
ukryta, wybierz Wpisz ręcznie. Nazwy z pionową kreską nie są obsługiwane.
Wyszukiwanie i połączenie z routerem wymagają potwierdzenia na urządzeniu.

Firmware MeshCore dla istniejącego węzła SQ6RT Solar na ESP32-C3 SuperMini z E22P-868M30S i INA3221. Wersja do testu na stole. Wymaga potwierdzenia na sprzęcie. Zacznij od [listy kontrolnej](TEST-NA-STOLE.txt). Przeczytaj [instalację](START.txt) oraz [instrukcję budowania](BUILD_PL.txt).

## Wydanie 6.6

Zasilanie wylicza czas pracy bez słońca po podaniu dostępnych Wh. Radio pokazuje współrzędne z ogłoszeń na lokalnej siatce. Dziennik zawiera ostrzeżenia i włączany dźwięk. Archiwum-Mac.command zbiera raporty z lokalnego brokera MQTT, zapisuje SQLite i eksportuje JSON oraz CSV. W Zasilaniu można wczytać JSON i zobaczyć 30 lub 365 dni. Instrukcję zawiera punkt 8 w START.txt.

[PANEL.md](PANEL.md) opisuje nowe statystyki. Przegląd pokazuje radio i zasilanie na jednym ekranie. Interaktywny wykres, zestawienie dwóch okresów, udział Direct i Flood, lista sąsiadów i wykres siedmiu dób działają w przeglądarce bez zewnętrznych usług. Istniejąca stacja 6.5 z działającym panelem może użyć OTA.

[AUDYT.md](AUDYT.md) opisuje testy, zakres symulacji i pozostałe ograniczenia. W ZIP jest też DEMO.html z widokiem przepływu energii i przykładową aktualizacją. Liczniki problemów Wi-Fi i BLE są w zakładce Serwis. Panel 6.5 czeka po OTA na uruchomienie drugiej partycji i potwierdzenie trybu odbioru.

## Diagnoza

Punktem wyjścia jest [v6.2](https://github.com/TomekR1/solarmesh/tree/1a2928dedbfc13ab776fc3492eff9134a782cd65). Repozytorium zawierało dwa commity, pierwszy z dokumentacją i drugi z kodem. Brakuje oryginału R02 i rewizji pośrednich. Informacja o pracy R02 pochodzi z relacji właściciela. Nie ustalono pierwszej wadliwej wersji.

Wartość -707 oznacza, że RadioLib odczytał stan nieudanego polecenia SPI. W poprzednim kodzie końcowy błąd mógł pochodzić już z drugiego wywołania begin przy wyłączonym sterowaniu TCXO. Również modSetup w RadioLib miał własną ścieżkę przełączenia po XOSC_START_ERR. Komunikat sukcesu zawsze podawał 1,8 V. Dopiero pomiar na urządzeniu może ustalić, które polecenie i warunki wywołują pierwszy błąd. Wpisy Wire i NVS nie rozstrzygają przyczyny.

## Zmiany i ograniczenia

- Najpierw start SX1262 przy wyłączonym EN. Oryginalne GPIO, SPI 2 MHz, profil LoRa i nastawa TX pozostają. Sprawdzane są wyniki konfiguracji CRC, limitu prądu, DIO2 i wzmocnienia RX. Po niepowodzeniu następują ograniczone próby z czasem rozruchu TCXO 5, 15 i 30 ms. Tylko dla -706 lub -707 na etapie begin pozostaje ostatnia próba bez sterowania DIO3. Napis XTAL oznacza wybraną konfigurację, nie rozpoznanie sprzętu.
- W diagnostyce SPI widnieje poprzedni i bieżący kod operacji przy odczytaniu błędu, st oznacza bajt statusu, err zawiera dostępne błędy z konfiguracji RadioLib. Zera nie wykluczają usterki. Każda próba trafia na USB. svc rf pokazuje ostatnią. Oczekiwanie na BUSY przy kalibracji i rozruchu TX ma limit.
- Pomiar I²C we własnym zadaniu od ok. 5 s po starcie, z odstępem ponownych prób 2–60 s. Rejestry mają krok 8 mV oraz 40 µV. Przerwy ponad 2,5 s nie zwiększają energii. Wykresy korzystają z okresów czasu pracy. Dziennik oznacza czas przed synchronizacją NTP jako nieznany. Zapis historii używa SPIFFS i wymaga zapasu miejsca. Serwer HTTP i zapisy flash nadal mogą powodować krótkie przerwy w obsłudze radiowej. Wymagają testu pod obciążeniem.
- Okna Wi-Fi i tryb ratunkowy są ograniczone czasowo. Panel startuje po uzyskaniu adresu, weryfikuje nasłuch i ponawia próbę. Odczyt przeglądu używa zapamiętanych danych. Błąd zmiany trybu Wi-Fi nie wymusza restartu. Dostępne są dotychczasowe BLE, MQTT i odpowiedzi solar.local, bez testu sieci na module.
- OTA przenosi 1536 bajtów w porcji Base64, sprawdza deskryptor aplikacji C3, limit drugiej partycji, sesję, offset i zatwierdzony SHA-256. Hash nie jest podpisem wydawcy. Jeśli bootloader zgłosi oczekiwanie na weryfikację, akceptacja wymaga co najmniej 60 s pracy i trzech kontroli trybu RX. Limit 120 s. Kontrola RX nie potwierdza odebrania pakietu. USB nadpisuje wybrany slot po wykonaniu kopii.

## Wyniki

- Zbudowano wariant v6.2 oraz RC. Gotowa aplikacja RC ma 1 309 120 B. W slocie 1 310 720 B pozostaje 1 600 B. esptool 4.8.1 potwierdził sześć segmentów, checksum i hash. Test wcześniejszego wariantu RC bez LTO i -msave-restore dał plik 1 373 152 B mimo udanej kompilacji. Nie trafił do wydania. Dodano sprawdzenie pliku po linkowaniu.
- Testy hosta obejmują start ze sztucznymi odpowiedziami radia, odrzucenie błędu DIO2, bilans Wh i mAh, znak prądu, luki, przepełnienie licznika czasu, CRC, symulowane metadane OTA, kopię i odzyskanie przez atrapę esptool. Test logiki odbioru OTA używa atrap IDF i funkcji kryptograficznych OpenSSL. Test Chromium odtwarza wysyłanie całego BIN z utratą żądania i odpowiedzi przy 10%, 34%, 90%.
- Nie wykonano fizycznego zapisu, próby zasilania, testu RX/TX/FWD, pomiaru rzeczywistych boczników, testu sprzętowego OTA ani długotrwałego obciążenia. Brak danych do określenia stabilności na urządzeniu.

Zachowano licencje źródeł z repozytorium. Baza [MeshCore](https://github.com/meshcore-dev/MeshCore/tree/0ec908371c9e3e6c9244edff323990cfcf794a88).
