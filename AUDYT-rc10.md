# SolarMesh 6.6-rc10 · audyt i zmiany

Punkt wyjścia: źródła 6.6-rc6H6 z 15.12.2026. Numer rc9 i commit `e309440` pochodzą z sesji, której plików
nie udało się odzyskać. rc10 nie zawiera kodu tamtej wersji. Nieznany jest też format ustawień rc8.

**Nie sprawdzono na fizycznej stacji.** Wyniki pochodzą z kompilacji i symulacji na komputerze.

## Usterki, które mogły wymusić wejście na dach

| Usterka w rc6H6 | Skutek | rc10 |
|---|---|---|
| Po trwałej awarii radia Wi-Fi zamykało się z końcem sesji | Stacja niedostępna do odcięcia zasilania | Wi-Fi nie zamyka się przy awarii, pełny start co 30 min |
| `poweroff` i `shutdown` działały przez LoRa | Uśpienie bez wybudzenia | Zablokowane |
| `/prefs.json` i lista dostępu nadpisywane w miejscu | Zanik prądu w trakcie zapisu kasował hasło administratora i profil radia | Nowy plik zastępuje stary dopiero po pełnym zapisie |
| Uszkodzony SPIFFS lub brak tożsamości | Trwała awaria | Kopia w NVS, odtworzenie plików, w razie potrzeby format. Kopia powstaje kilka minut po pierwszym poprawnym starcie rc10 |
| Zmiana Wi-Fi tylko z sieci SQ6RT-Solar | Wymiana routera wymagała obecności przy stacji | Zmiana z panelu w domowej sieci. Po 45 s bez połączenia powrót do poprzedniej sieci, potem własny AP |
| Trzy błędy sterownika Wi-Fi wyłączały je na stałe, także w trybie bez limitu | Brak panelu | Ponowienie po 10 min |
| OTA zatwierdzane po samym sprawdzeniu radia | Wersja z zepsutym Wi-Fi zostawała na stałe | Obraz wgrany przez domowe Wi-Fi musi w 10 min wrócić do tej sieci, inaczej wraca poprzedni |
| Niedokończone `region load` przechwytywało kolejne polecenia | `svc` przez LoRa bez skutku | `svc` przerywa wczytywanie |
| Po zaniku zasilania zegar wracał do 2024 r. | Inne węzły odrzucały ogłoszenia do czasu NTP | Ostatnia godzina z pamięci trwałej |
| `set radio`, `tempradio`, `sensor set` z długim argumentem | Przepełnienie bufora 132 B | Odrzucane powyżej 120 znaków |

## Nowe funkcje

- Panel → Serwis → **Konsola stacji**: polecenia MeshCore i `svc`, restart, poprzednia wersja firmware.
- `svc rollback` przez LoRa, dla administratora. Uruchamia obraz z drugiej partycji po sprawdzeniu jego sumy.
- Po każdym starcie Wi-Fi działa 10 min, także bez autostartu. Wyjątek to restart z powodu spadku napięcia.
- Połączenie z routerem odnawiane co 6 h bezczynności panelu. Restart po 6 h bez odbioru, jeśli wcześniej coś odebrano, oraz po 10 min bardzo małej ilości wolnej pamięci.
- INA3221: domyślnie R100 na trzech kanałach. Zapisane 50 mΩ jest raz zamieniane na 100 mΩ z zachowaniem znaku. Inne wartości zostają. Zmiana skali zaczyna nową historię energii.

## Czego panel celowo nie robi

Odczyt klucza prywatnego, kasowanie pamięci, `region load`, `clkreboot`, `svc keys`, `svc setup` i `svc pair` są niedostępne z WWW.

## Pozostałe ograniczenia

- HTTP bez szyfrowania. Panel tylko w zaufanej sieci lub przez VPN. Nie przekierowuj portu 80 do internetu.
- Duże żądanie HTTP z sieci lokalnej zajmuje pamięć jeszcze przed logowaniem.
- Wolny odbiorca strony może na kilka sekund wstrzymać obsługę radia.
- Zawieszenia sprzętu, uszkodzonej anteny, E22P lub zasilania nie naprawi oprogramowanie.
- Kopia w NVS leży w tej samej kości flash i zawiera klucz prywatny. Nie udostępniaj zrzutów pamięci.
- `flash_usb.py`, START.txt i narzędzie `tools/mac-ota` opisują rc6 i H5.

## Dodatek rc11 · przerwana aktualizacja

Panel trzymał jedno wyzwanie logowania dla wszystkich klientów. Druga karta lub restart ESP unieważniały je i
trwające wgrywanie kończyło się prośbą o logowanie. rc11 utrzymuje wyzwanie do restartu, a klientowi ze starym
każe powtórzyć żądanie bez pytania o hasło (`stale=true`). Klient dla Maca loguje się ponownie sam, także na
starszych wersjach, i zaczyna zapis od nowa, jeśli stacja się zrestartowała. Cztery restarty przerywają próbę.

## Dodatek rc12 · pomiar INA3221

- Po utracie INA3221 rc11 ponawiał próby tylko co 5 minut i nie zwalniał magistrali. rc12 zamyka I²C, podaje 9 taktów
  i STOP, otwiera magistralę od nowa, resetuje układ i próbuje najpóźniej co 10 s.
- Układ, który odpowiada, ale nie kończy pomiarów (flaga CVRF), jest resetowany po 5 odczytach.
- Panel rozróżnia: brak odpowiedzi, obie linie w stanie niskim (prawdopodobnie brak 3,3 V), jedną linię zablokowaną.
- Brak napięcia akumulatora nie ukrywa już pomiarów panelu i wyjścia 5 V.
- Utrata i powrót pomiaru są w zdarzeniach (`INA lost`, `INA back s`).
- Programowy reset nie pomoże, gdy układ zatrzaśnie się elektrycznie. Wtedy potrzebne jest odcięcie jego zasilania.

## Dodatek rc13 · łącze Wi-Fi

- Moc nadawania Wi-Fi zaczyna się od 8,5 dBm. Wyższa (13, potem 18 dBm) jest próbowana tylko bez połączenia z routerem.
  Wcześniej pracowała pełna moc, przy której płytki C3 SuperMini bywają niestabilne. `svc status` podaje `wtx`.
- Oszczędzanie energii Wi-Fi jest wyłączone przez cały czas pracy z panelem i 90 s dłużej.
- Limit czasu Wi-Fi nie rozłącza osoby pracującej w panelu (najwyżej godzina dłużej).
- Bezczynne połączenie jest odnawiane co godzinę, wcześniej co 6 h.
- `SolarMesh-rc13-USB.command` wgrywa samą aplikację przez USB, po pełnej kopii pamięci.

## Dodatek rc14 · restarty i rwanie panelu

Pomiar na stacji 2026-12-16: RSSI −86 dBm, 4 restarty watchdoga w dzienniku, odpowiedzi 35/35, mediana 364 ms, co kilka prób około 6 s.

- Odpowiedzi HTTP idą w tle (`WebOut.h`). Wcześniej `WiFiClient::write` mógł zatrzymać całą pętlę razem z LoRa, aż do watchdoga po 60 s.
- Panel czeka 13–16 s zamiast 3,5–6,5 s i ogłasza utratę połączenia dopiero po 30 s bez danych.
- Po połączeniu stacja mierzy straty pingów do routera przy 8, 13 i 18 dBm i wybiera moc. `svc link` pokazuje wynik.
- Router, który przestał odpowiadać, wywołuje ponowne połączenie po około 3 minutach.
- Po restarcie watchdoga dziennik podaje miejsce zatrzymania (`stop ...`).
- Ochrona przed błędnym restartem `RX silent` w pierwszych 6 godzinach pracy.

## Dodatek rc15 · wybór nadajnika Wi-Fi

- Stacja skanuje wszystkie kanały i łączy się z najsilniejszym nadajnikiem o zapisanej nazwie. Wcześniej brała pierwszy znaleziony.
- `svc link` podaje kanał i adres (BSSID) nadajnika, z którym stacja jest połączona.

## Dodatek rc16 · LoRa milczy podczas aktualizacji

Pomiar 2026-12-16: INA3221 ginie w sekundzie nadawania, zegar procesora cofa się w trakcie nadawania (ujemny czas antenowy), zdarzają się resety INT_WDT. Wszystko przy 22 dBm sterowania, czyli pełnej mocy E22P.

- Podczas wgrywania OTA i próby nowego obrazu stacja tylko odbiera. Pakiety do wysłania są odrzucane. Po zatwierdzeniu wysyła ogłoszenie.
- Reset albo cofnięcie zegara w trakcie nadawania obniża górną granicę mocy o 3 dB, najniżej do 10 dBm. Wpis w dzienniku: `TX reset` lub `TX clock`. `svc txmax` pokazuje granicę, `svc txmax 22` ją znosi.
- Nowy obraz jest zatwierdzany bez próby nadawania. Ochronę przejmuje opisana wyżej granica mocy.

## Dodatek rc17 · czarna skrzynka

- `/spiffs/flight.a` i `flight.b`, razem 40–80 kB tekstu. Przetrwa restart i aktualizację. Panel: Dziennik → Pobierz log.
- `BOOT` podaje przyczynę resetu, poprzedni czas pracy, czy stacja właśnie nadawała, z jaką mocą i gdzie był program.
- `INA LOST` i `CLOCK STEP` podają czas od ostatniego nadawania. Zegar główny jest porównywany z osobnym licznikiem RTC.
- `STAT` co 10 minut: RSSI, pamięć, najniższe 5 V i szczyt prądu, akumulator, temperatura układu, liczniki.
- Najwyżej 60 zwykłych wpisów na godzinę, zapis tylko między pakietami.

## Dodatek rc18 · granica mocy działa od startu

Dziennik z rc16 potwierdził resety INT_WDT w trakcie nadawania. Ochrona z rc16 ich nie ograniczała: przy starcie i z suwaka panelu moc była ustawiana z pominięciem granicy, więc zapis pokazywał 0 dBm. Teraz każda droga do nadajnika przechodzi przez granicę.

## Dodatek rc19 · logowanie z telefonu

- Panel po stronie telefonu pokazywał „Wymagane logowanie” po jednej odmowie (403). Przeglądarka, która wysyła dane logowania dopiero na wezwanie, nigdy go nie dostawała, bo stacja wzywała tylko przy otwarciu strony. Teraz panel powtarza odrzucone zapytanie raz z nagłówkiem `X-Login`, a stacja odpowiada wtedy wezwaniem, które przeglądarka załatwia sama.
- Identyfikator logowania przetrwa reset układu (pamięć RTC). Po odłączeniu zasilania powstaje nowy.
- Dziennik rc18 z 12,8 h: 28 resetów, wszystkie INT_WDT, wszystkie w trakcie nadawania, przy 10 dBm. 522 zaniki INA, wszystkie do 2 s od nadawania. 5 V bez zapaści. Przyczyna sprzętowa pozostaje.

## Dodatek rc20 · stacja znikała z sieci

- Biblioteka Wi-Fi nie łączy się ponownie po przyczynach 34 (brak potwierdzeń) i 202 (odrzucone logowanie na słabym łączu). Ratował dopiero własny punkt dostępowy: 45 s czekania, 2 min poza siecią domową i od nowa. Teraz stacja sama ponawia co 14 s, a we własny punkt przechodzi po 5 min, jeśli sieć od startu już działała. Nowe, jeszcze niesprawdzone dane sieci: nadal 45 s.
- Po godzinie bez sieci jeden restart (tylko „zawsze włączone”, bez trwającego wgrywania i bez właściciela w panelu).
- Pomiar mocy Wi-Fi raz na start, nie po każdym zerwaniu. Powtarzany, gdy ruter przestaje odpowiadać.
- `solar.local`: do 8 pytań na raz z kolejki, odpowiedź na pytanie o IPv6 (telefony czekały), ważność 120 s.
- Panel: gdy cztery wolne odpowiedzi zajmą wszystkie miejsca, zawieszony klient jest usuwany po 8 s, nie 30 s.
- `/log` za końcem pliku daje pustą odpowiedź zamiast błędu 503.
- Dziennik zapisuje przejście na własny punkt i restart z powodu braku sieci.

## Dodatek rc21 · skok zegara procesora

- Dziennik z 17.12, 1 W: zegar główny cofnął się w trakcie nadawania o 1 073 754 ms (2^30 µs, jeden bit). Wszystkie odliczania, także sterownika Wi-Fi, czekały przez ten czas i stacja była poza siecią. Układ kontrolny (watchdog) tego nie widzi.
- Skok większy niż 5 s: zapis dziennika i natychmiastowy restart. Granica mocy jest wtedy już obniżona o 3 dB. Nie w trakcie wgrywania ani próby nowego obrazu.
- `WIFI DROP`: pierwszy wpis zerwania, potem najwyżej jeden na minutę z sumą. Wcześniej jedno zerwanie zużywało godzinny limit wpisów.
- To ochrona, nie naprawa: zakłócenie przy 1 W pozostaje sprawą ekranowania, masy i anteny.

## Dodatek rc22 · wyłączanie automatycznego obniżania mocy

- `svc txauto off`: moc zostaje jak ustawiona (granica 22 dBm), także po resecie. `svc txauto on` przywraca ochronę. Przełącznik w panelu: Radio → Tor nadawczy. Zapis w NVS.
- Błędy przy nadawaniu nadal trafiają do dziennika, a `STAT` ma wtedy dopisek `locked`. Restart po skoku zegara działa dalej.

## Dodatek rc23 · płytka R04 (ESP32-S3) i temperatura akumulatora

- Nowe środowisko `SQ6RT_S3_E22P`: ESP32-S3 N16R8 + E22P, piny z rysunku obudowy R04 (SPI 39–42, DIO1 1, BUSY 2, NRST 21, EN 4, INA3221 na I²C 8/9). Wersja C3 bez zmian w działaniu.
- DS18B20 na akumulatorze (IO5, 4,7 kΩ do 3,3 V, także zasilanie pasożytnicze): własne zadanie co 30 s, Skip ROM, konwersja z linią trzymaną w stanie wysokim, CRC, 85 °C traktowane jako brak konwersji. Wynik w `/live` (pola 66–68), w MQTT (`battC`) i w `svc power`.
- Dziennik: `BATT TEMP` przy zmianie stanu czujnika (błędy najwyżej raz na godzinę) i `COLD CHARGE`, gdy akumulator ładuje się poniżej 0 °C. Panel: wiersz „Temperatura” przy akumulatorze i alarm ładowania na mrozie.
- To pomiar i ostrzeżenie. Samo odcięcie ładowania na mrozie wymaga jeszcze tranzystora na plusie panelu.

## Dodatek rc24 · nowy panel i OTA na ESP32-S3

- Panel www w nowym układzie: zakładki w nagłówku, na telefonie zostają u góry ekranu przy przewijaniu; skróty do kart na początku każdej zakładki; karta radia z częstotliwością i licznikami RX/TX/FWD na Przeglądzie. Funkcje i dane bez zmian. Karty „Od uruchomienia” (PV, akumulator, stacja 5 V) znowu w trzech kolumnach.
- Panel pokazuje model z rzeczywistego układu (R04: ESP32-S3 N16R8, I²C 8/9; R03: ESP32-C3, I²C 20/21). Stacja podaje w nagłówku `X-Solar-Target` numer układu i rozmiar slotu OTA, także przy awarii radia.
- Aktualizacja sprawdza w przeglądarce i w firmware, czy obraz jest na ten sam układ (C3 = 5, S3 = 9) i czy mieści się w slocie. Wcześniej firmware przyjmował tylko obrazy C3, więc wersja S3 do rc23 nie dała się zaktualizować przez OTA – R04 wgrywaj od rc24.
- Testy: OTA i panel także dla obrazu S3 (w CI zadanie `firmware-s3`), odrzucenie obrazu z innego układu, nawigacja dotykiem po zmianie wysokości okna.

## Dodatek rc25 · dopracowany wygląd panelu

- Przepływ energii: przewody świecą kolorem kanału, energia płynie jako świecące kropki z okresową „kometą”, kierunek pokazuje okrągły znacznik ze strzałką. Węzeł pulsuje, aktywne urządzenia mają poświatę, słońce obraca się powoli przy produkcji PV. Ruch zatrzymuje przycisk „Wstrzymaj ruch”, utrata połączenia i ustawienie systemu „ogranicz ruch”.
- Wykresy: wygładzone linie bez przesterowań (krzywa monotoniczna, nie dorysowuje wartości spoza pomiaru), gradientowe wypełnienia, poświata linii, znacznik wybranej godziny i ostatniej próbki. Na wykresach godzinowych pas minimum–maksimum jako jednolite pole. Przerwy w danych nadal widać jako przerwy.
- Sparkline'y na Przeglądzie z wypełnieniem i punktem bieżącej wartości, równa grubość linii. Pierścień Direct/Flood, słupki dób i archiwum z zaokrągleniami i gradientem; zmiany w porównaniu okresów jako kolorowe etykiety.
- Karty, nagłówek, zakładki i przyciski z delikatnym gradientem, cieniem i rozmyciem tła. Kolorystyka, układ, dane, identyfikatory i działanie bez zmian. Panel po kompresji +2,4 kB.
- Płytka R04 (ESP32-S3) przez USB: `SolarMesh-rc25-S3-USB.command` na gałęzi `firmware`, bez logowania do GitHuba. Sprawdza, czy to ESP32-S3 z 16 MB pamięci, robi prywatną kopię całych 16 MB, a zapis wykonuje dopiero po wpisaniu TAK. Nowa płytka dostaje pełny obraz od 0x0 (bootloader, partycje, aplikacja; obszar z kluczami węzła nie jest zapisywany). Płytka z SolarMesh dostaje samą aplikację, ustawienia i klucze zostają. Opcja `--przywroc` zapisuje kopię z powrotem. Na gałęzi są też `SolarMesh-6.6-rc25-S3-app.bin` (OTA z panelu) i `SolarMesh-6.6-rc25-S3-merged.bin`.
