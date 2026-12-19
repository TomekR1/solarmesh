# SQ6RT Solar – obudowa R04 (v10)

**Instrukcja montażu: `Instrukcja_R04.pdf`** (16 stron: części, śruby, schemat zasilania, sygnały, mapy pinów, tabela przewodów,
kroki montażu z renderami, panel i maszt, pierwsze wgranie firmware S3, uwagi na dach).

Druk: `druk/*.stl` (PETG, uszczelka TPU, bez insertów i bez podpór). Skrót: `START_R04.txt`,
przewody: `Przewody_R04.png`, ekran komory RF: `Blachy_Al_R04.png`, grafiki i rendery: `grafiki/`.

Źródło: `Solar_R04.py` (CadQuery). Sprawdzenia: `check.py` (kolizje złożenia ze śrubami, opaskami i koncentrykiem),
`solder_check.py` (miejsce na lutowanie), `sweep.py` (ruch zamka), `overhang.py` (nawisy).
Koszyk 3×21700 (Flex, enif, Thingiverse 456900) nie jest tu dołączony. `kosz.py` robi z niego wersję R04
(komory +0,5 mm szerzej i dłużej, okno na DS18B20 w przegrodzie); `check.py` oczekuje jej w `druk/06_Flex_3x21700_R04_czujnik.stl`.
Czujnik temperatury akumulatora obsługuje firmware od 6.6-rc23 (środowisko `SQ6RT_S3_E22P`, IO5).

Rysunki: `grafiki.py` (schematy G1–G3 z `przewody.json`), `kroki.py` (rendery kroków montażu), `czesci.py` (arkusz części),
`instrukcja.py` (HTML → PDF w Chrome). `r03asm.py` wyciąga siodła, sworznie, krzyżak i dystanse z `Zlozenie_R03.step`
do `r03asm/` – R04 ma ten sam obrys, prowadnice i rozstaw krzyżaka (kroki.py sprawdza, że nic nie wchodzi w korpus).

Projekty Bambu Studio (P1S 0.4, PETG/TPU, obrysy i wypełnienie ustawione, części ułożone): `druk_3mf/*.3mf`, opis w `druk_3mf/CZYTAJ.txt`.
Płyta 4 (tacki, koszyk, zamki) nie jest tu dołączona, bo zawiera koszyk Flex – robi ją `b3mf/make_3mf.py`.
Generator `b3mf/` korzysta z profili BBL z BambuStudio (tag v02.00.02.57) i szablonu `template_project_settings.json`
(Metadata/project_settings.config z resources/calib/pressure_advance/auto_pa_line_single.3mf) – oba spoza repozytorium.
