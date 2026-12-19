# SQ6RT Solar – obudowa R04 (v9)

Druk: `druk/*.stl` (PETG, uszczelka TPU, bez insertów i bez podpór). Instrukcja: `START_R04.txt`,
przewody: `Przewody_R04.png`, ekran komory RF: `Blachy_Al_R04.png`.

Źródło: `Solar_R04.py` (CadQuery). Sprawdzenia: `check.py` (kolizje złożenia ze śrubami, opaskami i koncentrykiem),
`solder_check.py` (miejsce na lutowanie), `sweep.py` (ruch zamka), `overhang.py` (nawisy).
Koszyk 3×21700 (Flex, enif, Thingiverse 456900) nie jest tu dołączony. `kosz.py` robi z niego wersję R04
(komory +0,5 mm szerzej i dłużej, okno na DS18B20 w przegrodzie); `check.py` oczekuje jej w `druk/06_Flex_3x21700_R04_czujnik.stl`.
Czujnik temperatury akumulatora obsługuje firmware od 6.6-rc23 (środowisko `SQ6RT_S3_E22P`, IO5).
