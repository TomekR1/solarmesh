# SolarMesh 6.6 · korzystanie z panelu
Po restarcie przy wygaśnięciu logowania panel wstrzymuje odczyty. Kliknij Zaloguj ponownie. Podczas przejścia ze starszej wersji w razie braku potwierdzenia odśwież stronę ręcznie i sprawdź wersję przed kolejnym zapisem.
Od rc5 po zalogowaniu administratora wybierz BIN, porównaj SHA-256 i potwierdź zapis w przeglądarce. Przy instalowaniu rc5 z wcześniejszej wersji trzeba jeszcze zatwierdzić komendę wyświetloną przez stary panel. Używaj zaufanej sieci lokalnej.
W Serwisie wybierz czas Wi-Fi i opcjonalnie start po restarcie. Zapisz wybór. Domyślnie 60 minut bez autostartu. Tryb bez limitu obejmuje też zwykły AP. Tryb ratunkowy trwa 60 minut, samo BLE 15 minut. Po zaniku sieci domowej obowiązuje przejście na AP po ok. 45 s. Do OTA użyj adresu IP z svc status.

W trybie SQ6RT-Solar wybierz Serwis → Domowe Wi-Fi → Szukaj sieci.
Wybierz nazwę sieci 2,4 GHz WPA Personal, wpisz hasło i kliknij Zapisz i połącz.
Po zmianie sieci odczytaj nowy adres przez svc status. Jeśli sieć jest
ukryta, wybierz Wpisz ręcznie. Nazwy z pionową kreską nie są obsługiwane.
Wyszukiwanie i połączenie z routerem wymagają potwierdzenia na urządzeniu.

## Raport do testów

**Serwis → Pobierz raport testowy** zapisuje lokalny plik TXT z czasem ostatniego odczytu według komputera, wersją panelu, czasem pracy stacji, wynikiem startu radia, licznikami, stanem pamięci, pomiarami trzech szyn i dziennikiem restartów. Gdy stacja przestanie odpowiadać, możesz pobrać ostatni odczyt z tej karty. Sprawdź datę i godzinę raportu. Plik pomija hasła, adresy IP i pozycje sąsiadów. Zbierz osobne raporty przed próbą i po niej zgodnie z TEST-NA-STOLE.txt.

## Czas pracy bez słońca

W **Zasilaniu** wpisz energię pozostałą ponad wybraną rezerwę, np. z BMS. Dla 12 Wh i poboru 0,5 W wynik to 24 h. Pasek pokazuje pierwszą dobę. Liczba godzin może być większa. Pojemność nominalna rozładowanego częściowo akumulatora zawyży wynik. Panel nie wylicza poziomu naładowania z napięcia. Wpis pozostaje stały do zmiany lub odświeżenia karty.

Po potwierdzeniu boczników panel sumuje energię oddaną przez ogniwa i dzieli przez zmierzony czas w zakończonych godzinach z historii. Każda wybrana godzina ma przynajmniej 95% pokrycia pomiarem, najwyżej 0,01 Wh bezwzględnego bilansu PV i 0,01 Wh ładowania oraz dodatnie rozładowanie. Gdy brakuje takich godzin, wybierz własny pomiar poboru z ogniw w W. Zmiany temperatury, ruchu radiowego i czasu pracy Wi-Fi wpływają na rzeczywisty czas.

## Mapa i powiadomienia

W **Radiu** wybierz numer na siatce lub nazwę na liście. Mapa podaje orientacyjne położenie bez podkładu ulic. Pokazuje ostatnie bezpośrednie ogłoszenia z pozycją w prawidłowym zakresie poza parą 0°, 0°. Brak współrzędnych w kolejnym ogłoszeniu usuwa znacznik. Po wpisaniu własnej szerokości i długości w stopniach otrzymasz odległość po powierzchni kuli oraz azymut od północy. Gdy znaczniki się nakładają, skorzystaj z listy. Pozycje sąsiadów trafiają do lokalnej odpowiedzi /diag. Własne wpisane położenie pozostaje w karcie. CSV i raporty MQTT nie zawierają pozycji.

**Dziennik** rejestruje 10 ostatnich zmian ostrzeżeń w otwartej karcie. Możesz włączyć dźwięk i usłyszeć sygnał próbny. Niskie napięcie korzysta z progu stacji. Awaria radia, utrata łączności i brak pomiaru mają osobne komunikaty. Przy synchronizacji NTP i potwierdzonych bocznikach panel ostrzega, gdy w ostatniej zakończonej godzinie pracy między 10 a 15 czasu polskiego uzysk wyniósł do 0,01 Wh przy pokryciu co najmniej 95%. Zacienienie i pogoda też mogą powodować taki wynik. Ostrzeżenia zależą od odświeżania karty. Uśpiona przeglądarka może opóźniać odczyty i wyciszać dźwięk. Nie ma wysyłki SMS, poczty ani powiadomień push.

## Dane 30 i 365 dni

1. Użyj jednego węzła na temat **sq6rt/solar/state**. Potrzebny jest działający lokalny broker MQTT w zaufanej sieci, port 1883, bez logowania i szyfrowania. W Zasilaniu potwierdź boczniki i w sekcji Raportowanie zapisz adres IPv4 brokera.
2. W katalogu wydania uruchom `bash Archiwum-Mac.command`. Program pyta o adres brokera. Pierwsze uruchomienie tworzy .venv-archive i instaluje paho-mqtt 2.1.0. Na Linuksie po instalacji tej biblioteki w środowisku Python 3.9+ użyj `python3 archiwum/solar.py ADRES_IP`. Parametr `--folder` pozwala wybrać katalog danych. Domyślnie program zapisuje solar.sqlite, historia.json oraz historia.csv w ~/Documents/SolarMesh-Archiwum. Dla nowej stacji wybierz nowy folder.
3. Zostaw działający program. Stacja publikuje przy połączeniu i co około minutę w domowym Wi-Fi. Domyślne okno wynosi 60 minut. W trybie AP i z wyłączonym Wi-Fi nie ma raportów do brokera. Włączenie archiwum nie przedłuża okna. Pierwszy świeży raport wyznacza początek, kolejny zgodny pozwala policzyć energię. Raport zapamiętany przez broker jest pomijany. Dane obejmują różnice liczników z tej samej sesji pomiarowej i tego samego dnia według zegara komputera w strefie Europe/Warsaw.
4. W **Zasilanie → Bilans długoterminowy** wybierz historia.json z komputera. Po aktualizacji pliku wczytaj go ponownie. Wybierz 30 dni ze słupkami dziennymi lub 365 dni z sumami miesięcznymi. Zakres kończy się datą ostatniego raportu. Pierwszy i ostatni miesiąc mogą być niepełne. Dotknij słupka lub użyj strzałek. Wczytanie pliku odbywa się w przeglądarce. DEMO.html pokazuje przykładowy rok.

Program przechowuje do 365 dni. Zlicza tylko czas zmierzony przez stację. Przerwa w Wi-Fi w ciągu jednego dnia może zostać objęta bilansem, jeśli liczniki zachowały ciągłość. Odcinki przez północ, zmianę skali, restart lub niezgodność zegarów są pomijane. Krótkie okno raz na dobę da tylko część dobowego wyniku. Liczba dni z danymi i czas pomiaru pomagają ocenić kompletność. Brak produkcji i brak pomiaru mają różne znaczenie. Siedem dób na ESP obejmuje czas pracy urządzenia niezależnie od archiwum kalendarzowego.

## Gdy stacja zaczyna działać inaczej

1. W **Przeglądzie** sprawdź czas ostatniej ramki, liczniki od startu i kierunek przepływu energii. Wartości po prawej stronie miniwykresów są bieżące. Linie pokazują średnią moc PV i stacji oraz średnie napięcie akumulatora w kolejnych godzinach pracy. Skala każdej linii jest niezależna.
2. Wybierz na wykresie **6, 12 lub 24 h** i wskaż godzinę palcem, myszą albo strzałkami. Home i End przechodzą do skrajnych punktów. Przełącz widok z ruchu radiowego na RSSI lub energię. Wskaźnik pozostaje na tej samej pozycji względem bieżącej godziny. Dotknięcie legendy ukrywa wybraną serię. CSV obejmuje wszystkie miary z wybranego zakresu.
3. **Porównanie okresów** zestawia ostatnie zakończone 1, 3 albo 6 godzin z analogicznym okresem bezpośrednio wcześniej. Wybór 2 × 3 h oznacza godziny od −3 do −1 względem godzin od −6 do −4. Zmiana to ostatni wynik minus wcześniejszy. Kolory sygnalizują kierunek zmiany. Spadek poboru może być korzystny.
4. **Ruch od startu** rozdziela rozpoznane ramki Direct i Flood. Udział błędów RX to błędy odczytu podzielone przez sumę udanych i nieudanych odczytów. Ramki nieodebrane przez antenę nie wchodzą do tego rachunku. Szczyt RX pochodzi z ostatnich zakończonych godzin zachowanych w historii. Wskaźnik liczby RX na godzinę pojawia się po minucie pracy.
5. W **Radiu** wyszukaj sąsiada po nazwie lub ID. Posortuj listę według ostatniego ogłoszenia, liczby ogłoszeń, RSSI, SNR albo nazwy. CSV zawiera widoczny zestaw w wybranej kolejności. Sąsiedzi są rozpoznawani po bezpośrednich ogłoszeniach. Zestawienie obejmuje maksymalnie 50 wpisów od startu.
6. W **Zasilaniu** wybierz słupek doby, aby odczytać uzysk, pobór, energię ładowania i rozładowania, bilans oraz czas pomiaru. Wpisz moc znamionową panelu w Wp. Dla uzysku 13 Wh i panelu 10 Wp równoważny czas pełnej mocy wynosi 1,30 h. Ten wskaźnik zależy także od odbiorników i ładowarki.

## Interpretacja pomiarów

- Okresy obejmują czas działania modułu. Bieżąca godzina i doba jeszcze trwają. Po restarcie historia wraca do ostatniego udanego zapisu. Brakująca końcówka sprzed restartu nie zostanie odzyskana.
- Średnie RSSI i SNR przy porównaniu okresów są ważone liczbą odebranych ramek. Bez odebranych ramek pole sygnału pozostaje puste.
- Pole „Pomiar” pokazuje część czasu objętą prawidłowym pomiarem energii. Zmiana tego pola jest podana w punktach procentowych. W porównaniu ukrywamy Wh przy pokryciu poniżej 95% danego okresu. To przyjęty próg prezentacji. Odczyty częściowe pozostają dostępne na wykresie i w eksporcie. Panel nie dopisuje brakującej energii. Przed interpretacją sprawdź boczniki.
- Panel pamięta w przeglądarce wybraną wielkość, zakres, długość okresu porównania i moc Wp dla danego adresu. Jeżeli pod tym samym adresem obsługujesz inną stację, sprawdź Wp.
- Do odpowiedzi /diag dodano na końcu wierszy H czas pomiaru z danego okresu w ms. Podsumowania /diag i /live otrzymały na końcu czas od początku bieżącej godziny pracy w ms. Nie zmieniono formatu historii we flash ani sterowania radiem.

## Źródła porównania

| Rozwiązanie | Przydatne funkcje | Zastosowanie w SolarMesh |
|---|---|---|
| [MeshMonitor](https://github.com/Yeraze/meshmonitor#readme) | Widoki telemetrii, RSSI i SNR, filtrowanie, sortowanie i eksport węzłów | Lista sąsiadów, zestawienie ramek i statystyki sygnału |
| [Victron VRM](https://www.victronenergy.com/media/pg/VRM_Portal_manual/en/advanced-dashboard---analyse-the-data-of-an-installation.html) | Zestawianie pomiarów i analiza fragmentów historii | Zakresy czasu i wspólny wybór godziny dla danych zasilania oraz radia |
| [Home Assistant Energy](https://www.home-assistant.io/dashboards/energy/) | Porównanie z wcześniejszym okresem oraz wykresy produkcji i zużycia | Dwa zamknięte okresy i wybór doby na wykresie |
| [Meshtastic Telemetry](https://meshtastic.org/docs/configuration/module/telemetry/) | Oddzielne wskaźniki czasu radiowego i zajętości kanału | Czas TX i szacowany czas RX. Brak procentu zajętości całego kanału, bo dostępne liczniki go nie mierzą |
