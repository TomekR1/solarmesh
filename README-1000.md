# SolarMesh 6.6-rc6H5 • SQ6RT C3 E22P
Obraz aplikacji do zdalnego wgrania w zaufanej sieci lokalnej. Uruchomienie H5 na fizycznej stacji pozostaje niepotwierdzone. Wyniki lokalne zawiera TESTY-1000.txt.

`SolarMesh-6.6-rc6H5-app.bin` • 1 306 368 B  
SHA-256 `912f4e97488411d9b65e6ec6b6f1a12460672aa91b5f14b9f5f7045fce958e18`

## Przejście z H2 na H5
1. Węzeł domowy z uprawnieniami Wi-Fi wysyła do dachu po LoRa prywatną wiadomość `svc wifi`. Adres zwraca `svc status`. Pole WWW=ready potwierdza tylko lokalne uruchomienie serwera na ESP. H2 może nadal pozostawać niedostępny z Maca. Ograniczona rola nie pozwala na reset ESP.
2. Przy błędzie 0 B w H2 zamknij karty panelu i użyj SolarMesh OTA.app na Macu. Zawiera obraz H5 i sprawdza jego sumę. Domyślny adres to 192.168.0.111. Gdy stacja zgłasza inny, wpisz go i kliknij Połącz. Program czeka do około 15 minut na trzy kolejne odpowiedzi po maksymalnie 10 sekund. Wymaga działającej sieci między urządzeniami.
3. Po uzyskaniu łączności wpisz hasło WWW konta admin wyłącznie w lokalnym oknie, kliknij Sprawdź wersję, potem Wgraj i uruchom. Klient używa HTTP Digest. Nie zapisuje hasła na dysku. Nie wyłączaj zasilania ani komputera. Przy sprawnie działającym panelu można wybrać plik -app.bin bezpośrednio w WWW. Korzystaj z jednego klienta naraz.
4. Po restarcie aktualizator sprawdza nowy identyfikator rozruchu, zmianę partycji, identyfikator obrazu i gotowość radia. Po utracie końcowego potwierdzenia sprawdza wynik bez ponownego zlecania restartu. Po zmianie adresu DHCP użyj adresu ze statusu. Przy wykryciu tego samego gotowego obrazu program pomija zapis.

## Zmiany w H5
W H2 limit pierwszego odczytu stanu wynosił 3,5 s, a otwarcia sesji 9 s. Komunikat 0 B mógł oznaczać brak potwierdzenia pierwszego bloku. H5 ponawia odczyt stanu, otwarcie sesji i ustalanie pozycji przy chwilowej niedostępności urządzenia. Każdy etap ma limit 32 prób i około 150 s. Po utracie odpowiedzi klient sprawdza pozycję dla tego samego obrazu i sesji. Zmiana sesji, niepoprawne przesunięcie, konflikt obrazu lub sześć kolejnych prób bez postępu zatrzymują zapis. Blok ma 1536 B, ostatni może być krótszy. Po 5 minutach bezczynności OTA lub restarcie ESP częściową sesję trzeba zacząć od początku.

W trybie STA po OTA stacja podejmuje próbę odnowienia Wi-Fi po 30 s bez uwierzytelnionego żądania. Polecenie svc wifi może też zlecić odnowienie po tym czasie. W trakcie OTA po co najmniej 45 s bez aktywności panelu i zapisu stacja próbuje połączyć się ponownie, zachowując pozycję i stan obliczania sumy w RAM. Między próbami obowiązuje odstęp co najmniej 60 s. Automatyczny punkt dostępowy po utracie routera ponawia próbę połączenia z domową siecią po 120 s, gdy nie obsługuje klienta, skanowania ani aktualizacji. Ręcznie wybrany tryb AP pozostaje aktywny.

Stacja ogłasza bieżący adres IPv4. W trybie STA wyłącza usypianie modemu podczas sesji OTA i przez 90 s po svc wifi lub starcie po aktualizacji. Nie wyłącza oszczędzania w trybie Wi-Fi z BLE. Serwer zwalnia puste połączenie po 1,5 s. Zmiany w stacji zaczną działać dopiero po wgraniu H5.

W odpowiedzi svc status pole ota oznacza liczbę bajtów w sesji albo -1 przy jej braku. httpIdle podaje czas w sekundach od ostatniego uwierzytelnionego żądania lub uruchomienia WWW. retry liczy próby przywrócenia Wi-Fi, up podaje sekundy od startu, rssi to sygnał Wi-Fi w dBm lub 0 przy braku odczytu.

## Historia

Historia w panelu obejmuje 1000 stacji z poprawnych ogłoszeń MeshCore, bez pakietów Share. Identyfikatorem jest pełny 32-bajtowy klucz publiczny. Tabela pokazuje skrót, pełny klucz jest w atrybucie title. Czas pochodzi od nadawcy. Osobna lista 50 bezpośrednich sąsiadów pozostaje aktywna. To historia stacji, nie skrzynka wiadomości ani lista kontaktów LilyGO. Przekazywanie pakietów odbywa się na bieżąco zgodnie z regułami MeshCore.

Po zapełnieniu kolejna nowa stacja zastępuje najstarszą według kolejności dodania. Odświeżenie znanej stacji nie przesuwa kursora. Plik /spiffs/stations.v1 zajmuje maksymalnie 176000 B danych. Dwie wersje rekordu z CRC, bufor 12 ogłoszeń, indeks w RAM. Zapis po zmianie nazwy, typu lub położenia albo po co najmniej 30 minutach według czasu ogłoszenia. Przy przeciążeniu lub zaniku zasilania można stracić niezapisane wpisy. Zapis wstrzymywany podczas OTA i przy małej ilości miejsca. Odczyt historii na żądanie po 20 wpisów.
Wi-Fi w trybie STA korzysta z oszczędzania energii. Po siedmiu nieudanych próbach wykrycia INA ponowna próba następuje co 5 minut. Brak pomiaru poboru. LoRa pozostaje w nasłuchu.

## Budowa i testy
PlatformIO, Python 3 z zopfli, Node.js i Chrome. Panel.h już wygenerowany. Po zmianie panelu wykonaj npm ci i python3 makepanel.py. Kompilacja musi przejść kontrolę rozmiaru OTA. Zapas 4352 B dotyczy dołączonej kompilacji, wynik może zależeć od narzędzi.

    npm ci
    python3 makepanel.py
    pio run -e SQ6RT_C3_E22P
    g++ -std=c++11 -Ivariants/sq6rt tests/stations.cpp -o /tmp/solar-stations && /tmp/solar-stations
    python3 tests/mesh_mac.py
    python3 tests/roof.py
    python3 tests/services.py
    export CHROMIUM='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    node tests/stations.cjs
    node tests/login_small.cjs
    node tests/panel_small.cjs
    node tests/loss.cjs
    node tests/outage.cjs
    python3 tests/ota.py
    python3 ota_mac.py --pack .pio/build/SQ6RT_C3_E22P/firmware.bin SolarMesh-H5.command
    python3 tests/mac_ota.py SolarMesh-H5.command

Testy komputerowe używają pliku tymczasowego, symulowanego radia i odpowiedzi HTTP. Na sprzęcie trzeba sprawdzić SPIFFS po restarcie i odbiór w czasie zapisu. Do sprawdzenia trasy użyj dwóch klientów i SolarMesh pośrodku, sprawdzając trasę i przyrost FWD w obu kierunkach. Do testu liczników unikaj resetu przy otwieraniu USB.

## Zaufany węzeł domowy
Wersja H1 dodaje rolę 65 (41 w zapisie szesnastkowym na liście ACL). Dla wpisanego klucza publicznego węzła działa prywatna wiadomość MeshCore do SQ6RT Solar o dokładnej treści svc wifi albo svc status. Można też pobrać standardowy status radiowy. Węzeł może zlecić włączenie Wi-Fi bez logowania radiowego. Panel WWW nadal wymaga hasła. Aplikacja musi sterować urządzeniem, którego klucz wpisano. Przekazywanie dowolnej wiadomości od obcej stacji jako polecenia przez domowy nie jest częścią tej funkcji.

## Dodawanie administratora po Wi-Fi
Otwórz panel WWW w zaufanej sieci. Po zalogowaniu wybierz Serwis → Uprawnienia węzłów. Wklej pełny klucz publiczny urządzenia domowego (64 znaki szesnastkowe) albo kliknij istniejący wpis. Porównaj klucz z tym na urządzeniu domowym. Wybierz Administrator dachu, kliknij Zapisz uprawnienia i zatwierdź. Po udanym zapisie panel pokaże zaktualizowaną listę. Administrator może zmieniać hasła i uprawnienia. Tą samą drogą można ograniczyć rolę do włączenia Wi-Fi i statusu lub usunąć wpis. Pozostaw działający węzeł uprawniony do włączania Wi-Fi.

W wersji H2 zmiany uprawnień z WWW wymagają logowania panelu. Nowa lista trafia do pliku tymczasowego. Po sprawdzeniu długości zapisu zastępuje poprzednią. Przy przerwaniu zmiany nazwy podczas zapisu urządzenie próbuje przywrócić starszy plik przy starcie. Pojemność tabeli dostępu jest niezależna od historii 1000 stacji. Pełna tabela nie przyjmuje nowego klucza przez WWW, aby uniknąć wyparcia innych wpisów.

Testy uprawnień wykonują python3 tests/home.py, python3 tests/roles.py i node tests/roles.cjs. W symulacji użyto lokalnych plików i zastępczych tożsamości. Testy panelu obejmują wersję po minifikacji.


## Źródła aktualizatora macOS
Rozpakuj archiwum do katalogu work. Projekt PlatformIO znajduje się w six, aplikacja w gui. Do przebudowy aplikacji wymagany jest Swift, narzędzia wiersza poleceń Apple i moduł requests dla /usr/bin/python3. Wersja dostarczona na Macu ma już wbudowany obraz. Po własnej kompilacji firmware sprawdź nową sumę SHA-256 i zaktualizuj image_sha w gui/worker.py. Uruchom w katalogu gui.

    swiftc -O main.swift -o SolarOTA
    bash bundle.sh
    /usr/bin/python3 -E -B test_gui.py
