"""Instrukcja montazu R04: HTML -> PDF (headless Chrome)."""
import json, subprocess, html, pathlib
R = pathlib.Path(__file__).resolve().parent
W = json.load(open(R / 'przewody.json'))
def col(c): return '#2b2b2b' if c == '#111111' else c
def esc(s): return html.escape(str(s))

CSS = r"""
@page { size: A4; margin: 0; }
@page wide { size: A4 landscape; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { font-family: Inter, 'Fira Sans', sans-serif; color: #1b2b3a; font-size: 10.2pt; line-height: 1.42; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { width: 210mm; height: 297mm; padding: 13mm 13mm 16mm; position: relative; overflow: hidden; break-after: page; }
.page.wide { page: wide; width: 297mm; height: 210mm; padding: 9mm 10mm 13mm; }
.foot { position: absolute; left: 13mm; right: 13mm; bottom: 7mm; font-size: 8pt; color: #7b8b9b; display: flex; justify-content: space-between; border-top: 1px solid #dde3e9; padding-top: 2mm; }
.page.wide .foot { left: 10mm; right: 10mm; bottom: 5mm; }
h1 { font-size: 25pt; margin: 0 0 1mm; letter-spacing: -0.3pt; }
h2 { font-size: 15pt; margin: 0 0 3mm; letter-spacing: -0.2pt; }
h3 { font-size: 11pt; margin: 3.5mm 0 1.2mm; }
p { margin: 0 0 2mm; }
.sub { color: #5b6b7b; font-size: 11pt; margin-bottom: 6mm; }
.muted { color: #5b6b7b; }
.small { font-size: 8.8pt; }
ul, ol { margin: 0 0 2mm; padding-left: 5mm; }
li { margin: 0 0 1mm; }
.img { width: 100%; display: block; }
.box { border: 1.2px solid #c9d3dc; border-radius: 3mm; padding: 3mm 4mm; margin: 0 0 3mm; background: #fff; }
.warn { border-color: #e0b14a; background: #fff8e6; }
.red { border-color: #e39a9a; background: #fff3f3; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 4mm; }
.grid3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 3mm; }
table { width: 100%; border-collapse: collapse; font-size: 9pt; }
th { text-align: left; font-weight: 700; color: #5b6b7b; border-bottom: 1.5px solid #9fb0bf; padding: 1.2mm 1.5mm; }
td { border-bottom: 1px solid #e3e8ed; padding: 1.1mm 1.5mm; vertical-align: top; }
.n { display: inline-block; width: 6.2mm; height: 6.2mm; border-radius: 50%; color: #fff; font-weight: 800; font-size: 8pt; text-align: center; line-height: 6.2mm; }
.step { display: grid; grid-template-columns: 74mm 1fr; gap: 5mm; margin-bottom: 4.5mm; align-items: start; }
.step .t h3 { margin-top: 0; }
.num { display: inline-block; background: #1b2b3a; color: #fff; border-radius: 1.6mm; padding: 0.3mm 2mm; margin-right: 1.5mm; font-size: 10pt; }
code, .mono { font-family: 'DejaVu Sans Mono', monospace; font-size: 8.6pt; }
pre { font-family: 'DejaVu Sans Mono', monospace; font-size: 8.4pt; background: #f2f5f8; border: 1px solid #dde3e9; border-radius: 2mm; padding: 2mm 3mm; margin: 1mm 0 2.5mm; white-space: pre-wrap; }
.tag { display: inline-block; font-size: 8pt; font-weight: 700; color: #fff; background: #d23b3b; border-radius: 1.2mm; padding: 0.2mm 1.6mm; }
.cover-hero { display: grid; grid-template-columns: 1.2fr 1fr; gap: 6mm; align-items: center; margin: 2mm 0 6mm; }
.stepw { margin-bottom: 5mm; break-inside: avoid; }
.stepw .cols { columns: 2; column-gap: 6mm; }
.stepw .cols li { break-inside: avoid; }
.stepw img { display: block; margin: 1.5mm auto 0; }
.fit { display:block; width:100%; object-fit: contain; }
"""

pages = []
def page(body, wide=False, title=''):
    pages.append((body, wide, title))

# ---------------- 1. okladka
page(f"""
<h1>SQ6RT Solar R04</h1>
<div class="sub">Instrukcja montażu stacji solarnej MeshCore · obudowa v10 · firmware od 6.6-rc24 (SQ6RT_S3_E22P) · grudzień 2026</div>
<div class="cover-hero"><img class="img" src="okladka_wnetrze.png"><img class="img" src="okladka_zamknieta.png"></div>
<div class="grid2">
<div>
<h3>Kolejność pracy</h3>
<ol>
<li>Wydrukuj próbę zamka (00 + jedna dźwignia 11 + jeden kabłąk 12) i sprawdź domykanie.</li>
<li>Wydrukuj resztę części (str. 2) i kup drobnicę (str. 3).</li>
<li>Wgraj firmware na <b>gołą</b> płytkę ESP32-S3, zanim cokolwiek do niej przylutujesz (str. 15).</li>
<li>Utnij przewody wg tabeli (str. 7) i przylutuj je do płytek <b>na stole</b>.</li>
<li>Złóż obudowę krok po kroku (str. 10–14).</li>
<li>Sprawdź na stole: radio, pomiary, temperatura, Wi-Fi (str. 15–16).</li>
<li>Dopiero potem dach (str. 16). Aktualizacje już tylko przez OTA z panelu.</li>
</ol>
</div>
<div>
<div class="box warn">
<h3 style="margin-top:0">Najważniejsze zasady</h3>
<ul class="small">
<li>Bez insertów: każda śruba wkręca się w otwór pilotowy 2,6 mm i sama robi gwint. Nie używaj dłuższych śrub niż w tabeli.</li>
<li>Najpierw przewody w korytka na dnie, potem tacki – korytka biegną <b>pod</b> tackami.</li>
<li>Lutuj bez ogniw w koszyku, bez panelu i bez USB.</li>
<li>Nigdy dwa źródła 5 V naraz: przed USB do komputera odepnij przewód 8.</li>
<li>Radio włączaj tylko z anteną albo obciążeniem 50 Ω.</li>
<li>Nowa płytka = nowa tożsamość węzła. Stary moduł C3 zostaw nietknięty – jego klucze zostają na nim.</li>
</ul>
</div>
<div class="box small"><b>Układ</b> (widok od pokrywy, gniazdo N u góry, maszt po lewej): antena 868 MHz u góry po prawej, najbliżej niej tylko akumulator.
Wszystko czułe na w.cz. na dole: ESP32-S3 i INA3221 ok. 15 cm od gniazda N, komora radiowa z E22P w prawym dolnym rogu za ekranem z blachy (A, B, daszek C).
Ładowarka w lewym górnym rogu, INA pod nią, ESP pod INA – zasilanie płynie z góry na dół. Na dole dławik M12 i SMA Wi-Fi.</div>
</div>
</div>
""", title='Wstęp')

# ---------------- 2. czesci do druku
page("""
<h2>Części do druku</h2>
<p class="muted small">P1S, PETG, warstwa 0,2 mm, <b>bez podpór</b> (nawisy sprawdzone na modelu – są tylko mostki). Jeśli nie podano inaczej: 3 obrysy, wypełnienie ok. 25 %.
08 drukuj z TPU. Części 03, 04, 08, 09, 10 są bez zmian z R03 – jeśli masz je wydrukowane, użyj ich.</p>
<img class="img" src="Czesci_druk.png" style="width:100%">
""", title='Druk')

# ---------------- 3. sruby i drobnica
screws = [('Zamek – oś dźwigni', 'M3 × 16, łeb najwyżej 3 mm (imbus DIN 912 albo soczewkowy)', '7', 'przez ucho z otworem 3,4, wkręca się w drugie ucho'),
          ('Zamek – oś kabłąka', 'M3 × 30', '7', 'przez kabłąk, wkręca się w dźwignię'),
          ('Tacki do korpusu', 'M3 × 8', '8', 'NIE dłuższe – otwór w słupku ma 7 mm'),
          ('INA3221 do tacki', 'M2 × 6', '3', ''),
          ('Ładowarka do tacki', 'wkręt M2,5 × 6', '4', ''),
          ('Masa ekranu (blacha A)', 'M3 × 8 + nakrętka + 2 podkładki ząbkowane', '1', 'oczko przewodu 19 od strony komory'),
          ('Krzyżak do dna korpusu', 'M3 × 14 + podkładka', '4', 'ślepe otwory od spodu; M3 × 16 doszłaby do dna'),
          ('Panel do krzyżaka', 'M5 × 25 + 2 podkładki + nakrętka samohamowna', '4', 'z dystansami 04 (8 mm)')]
rows = ''.join(f'<tr><td>{a}</td><td><b>{b}</b></td><td style="text-align:center">{c}</td><td class="muted">{d}</td></tr>' for a, b, c, d in screws)
page(f"""
<h2>Śruby, elektronika i drobnica</h2>
<table><tr><th>Gdzie</th><th>Śruba</th><th>Szt.</th><th>Uwagi</th></tr>{rows}</table>
<div class="grid2" style="margin-top:4mm">
<div>
<h3>Elektronika</h3>
<ul class="small">
<li>ESP32-S3 N16R8 (YD, dwa USB-C, złącze U.FL) – rezystor 0 Ω przestaw na U.FL.</li>
<li>E22P-868M30S.</li>
<li>INA3221 (fioletowa płytka) z bocznikami R100.</li>
<li>Waveshare Solar Power Manager (D).</li>
<li>3 × 21700 (1S3P), przewody P+ i P− przylutowane do koszyka wcześniej.</li>
<li>DS18B20 w obudowie TO-92.</li>
<li>Panel 18 V 10 W (Voc 22,3 V, Isc 0,60 A).</li>
<li>Gniazdo N grodziowe na nakrętkę z pigtailem do IPEX (≥ 15 cm) + antena 868 MHz 40 cm z wtykiem N.</li>
<li>Gniazdo SMA grodziowe z pigtailem U.FL (ok. 13,5 cm) + antena Wi-Fi 2,4 GHz.</li>
<li>Kondensator 470–1000 µF (≥ 10 V, low-ESR) + 2 × 100 nF ceramiczne.</li>
<li>Rezystory: 10 kΩ (przy E22P) i 4,7 kΩ (przy ESP).</li>
<li>Bezpiecznik F1 w oprawce, jak w R03.</li>
</ul>
</div>
<div>
<h3>Mechanika i drobnica</h3>
<ul class="small">
<li>Dławik M12 z wkładką na 2 kable 2–3 mm (np. VIOX 1003-M12-H2-3) – panel i zasilanie zewnętrzne.</li>
<li>Blacha Al 1 mm albo laminat FR4 1 mm na ekran A, B, C (str. 9).</li>
<li>Opaski 4,8 × 300 mm × 2 (koszyk) i cienka opaska albo gumka (E22P na tacce).</li>
<li>2 obejmy ślimakowe (taśma do 16 mm) na maszt Ø 30–40 – długość licz razem z drogą przez siodło.</li>
<li>2 kawałki filamentu 1,75 mm (blokada sworzni).</li>
<li>Przewody: 0,5 mm² (zasilanie), 0,35 mm², 0,14 mm² (sygnały), koszulka termokurczliwa, oczko M3.</li>
<li>Przewód z rozłączką (Dupont) na przewód 8 – łatwo odepniesz go przed USB.</li>
<li>Taśma samowulkanizująca na złącze N z anteną.</li>
<li>Klej (kondensator na ekranie E22P), opcjonalnie taśma miedziana (styk daszka C z blachą A).</li>
<li>Opcja: odpowietrznik membranowy M12 do komory RF, gdyby zbierała się para.</li>
</ul>
</div>
</div>
""", title='Zakupy')

# ---------------- 4-6 grafiki
page('<img class="fit" src="G1_Zasilanie.png" style="height:186mm">', wide=True, title='Zasilanie i pomiary')
page('<img class="fit" src="G2_Sygnaly.png" style="height:186mm">', wide=True, title='Sygnały')
page('<img class="img" src="G3_Mapy_pinow.png" style="width:100%">', title='Mapy pinów')

# ---------------- 7 tabela przewodow
trs = ''.join(f'<tr><td><span class="n" style="background:{col(w["col"])}">{w["n"]}</span></td><td>{esc(w["name"])}</td><td class="muted">{esc(w["g"])}</td>'
              f'<td style="text-align:right;white-space:nowrap"><b>{esc(w["L"])} mm</b></td></tr>' for w in W)
page(f"""
<h2>Przewody – co, skąd, dokąd i ile uciąć</h2>
<p class="small muted">Długość to trasa w korytkach + końcówki do lutowania lub zacisku + 2 cm zapasu (już wliczone). Koncentryk 16: długość minimalna.
Numer i kolor przewodu są te same na wszystkich rysunkach.</p>
<table><tr><th style="width:9mm">Nr</th><th>Przewód</th><th>Przekrój</th><th style="text-align:right">Długość</th></tr>{trs}</table>
<div class="grid2" style="margin-top:3mm">
<div class="box small"><b>Korytka na dnie</b> (wysokość 5,5 mm, biegną pod tackami)<br>
K1 koncentryk 868 – szczelina między prawą ścianą a koszykiem · K2 zasilanie z dławika wzdłuż ściany masztu ·
K3 pionowe między akumulatorem a ładowarką/INA (tu F1) · K4 pod koszykiem (przewód 7), z przerwami na opaski ·
K5/K9 między INA a ESP, dalej do blachy A · K6 między ładowarką a INA · K8 pod INA (5 V i GND w dół) · K7 antena Wi-Fi przy dolnej ścianie.</div>
<div class="box small"><b>Zasady</b><br>
Do komory radiowej wchodzą tylko: zasilanie radia 10+11 i EN 13 przez górne okno blachy A, SPI 14 i NRST 15 przez dolne wycięcie, koncentryk 16 szczeliną przy ścianie.
10 i 11 skręć ze sobą. GND ładowarki to „gwiazda”: przewody 9 i 11 osobno z zacisku, nie łącz ich po drodze.</div>
</div>
""", title='Przewody')

# ---------------- 8 trasa przewodow
page('<img class="fit" src="Przewody_R04.png" style="height:186mm">', wide=True, title='Prowadzenie przewodów')

# ---------------- 9 komora RF
page(f"""
<h2>Komora radiowa i ekran</h2>
<img class="img" src="Blachy_Al_R04.png" style="margin-bottom:4mm">
<div class="grid2">
<div>
<h3>Blachy</h3>
<ul class="small">
<li>Al 1 mm albo laminat FR4 1 mm. Wymiary z tolerancją −0,5/+0 mm, zadziory usuń.</li>
<li><b>A</b> (pionowa) stoi w rowkach przy słupku narożnym. Okno u góry: 5 V, GND i EN radia. Dolne wycięcia: SPI i NRST.</li>
<li><b>B</b> (pozioma) końcami w słupkach; przy ścianie zostaje 3 mm na koncentryk.</li>
<li><b>C</b> (daszek) leży na półkach i krawędziach A i B, dociska go pokrywa. Pewniej: pasek taśmy miedzianej na styku C–A.</li>
<li>A i B nasuwasz z góry na końcu – wycięcia są otwarte od dołu, więc przechodzą nad ułożonymi przewodami.</li>
</ul>
</div>
<div>
<h3>Masa ekranu i antena</h3>
<ul class="small">
<li>Aluminium się nie lutuje: w otwór Ø 3,2 blachy A śruba M3 × 8, nakrętka, podkładki ząbkowane po obu stronach, oczko przewodu 19 od strony komory. Drugi koniec 19 do padu 12 (GND) E22P.</li>
<li>Laminat FR4: wszystko lutujesz, śruba niepotrzebna.</li>
<li>Koncentryk 868 (16): z gniazda N łukiem nad narożnikiem koszyka do szczeliny przy ścianie, w dół między ścianą a słupkiem blachy B do komory. Nadmiar zwiń w komorze. Trasa ok. 15 cm.</li>
<li>Wtyk IPEX dociśnij prosto, bez naprężania przewodu.</li>
</ul>
</div>
</div>
<div class="box warn small">E22P: pady 11 i 12 są 2,61 mm od końca <b>bez</b> IPEX – ten koniec leży przy blasze A. Pady 1–3 i 20–22 (przy IPEX) zostają wolne. Przed lutowaniem sprawdź na module, gdzie jest pin 1.</div>
""", title='Komora RF')

# ---------------- 10-12 montaz
def step(n, title, img, body, w=160):
    im = f'<img src="{img}" style="width:{w}mm">' if img else ''
    return f'<div class="stepw"><h3><span class="num">{n}</span>{title}</h3><div class="cols">{body}</div>{im}</div>'
S1 = step(1, 'Przepusty', 'krok_K1.png', """<ul class="small">
<li>Gniazdo N: od środka, nakrętka z zewnątrz we wnęce Ø 30.</li>
<li>SMA: gniazdo od środka, nakrętka z zewnątrz.</li>
<li>Dławik M12: nakrętka od środka w kieszeni Ø 22.</li>
<li>Uszczelki gniazd i dławika dokręć – to dolna, mokra strona.</li></ul>""")
S2 = step(2, 'Akumulator i czujnik', 'krok_K2.png', """<ul class="small">
<li>Przewód 7 (BAT− → P−) w korytko K4 i dwie opaski pod mostki – <b>przed</b> koszykiem, bo K4 jest pod nim.</li>
<li>DS18B20 z przylutowanym przewodem 20 włóż w okno przegrody nóżkami do góry – zanim włożysz ogniwa; ogniwa go dociskają.</li>
<li>Koszyk 06 z ogniwami (P+/P− przylutowane wcześniej). Opaski przez przerwy w ogranicznikach, dociągnij.</li>
<li>Przewód 20: rowkiem nad przegrodą, przy końcu koszyka w dół, przez przerwę w żebrze K9.</li></ul>""")
S3 = step(3, 'Przewody w korytka', None, """<ul class="small">
<li>F1 w korytko K3. Pozostałe przewody w korytka K2–K9 wg rysunku na str. 8 – <b>zanim</b> przykręcisz tacki.</li>
<li>10 i 11 skręć ze sobą; 9 i 11 osobno z zacisku GND ładowarki.</li>
<li>Pigtail Wi-Fi 17 w korytko K7 przy dolnej ścianie.</li></ul>""")
S4 = step(4, 'INA3221 i ładowarka', None, """<ul class="small">
<li>INA: wszystkie przewody przylutuj <b>na stole</b> (od góry w otwory), potem płytka na tackę 14 (M2 × 6 × 3), tacka do korpusu (M3 × 8 × 2).</li>
<li>Ładowarka: tacka 15 (M3 × 8 × 2), płytka (M2,5 × 6 × 4), potem przewody w zaciski śrubowe – od góry jest dostęp śrubokrętem.</li></ul>""")
S5 = step(5, 'ESP32-S3 i E22P', 'krok_K3.png', """<ul class="small">
<li>ESP (już z firmware): przewody przylutuj do końcówek pinów na stole, 4,7 kΩ od spodu między J1-2 a J1-5. Przełóż przewody przez szczeliny tacki 13 (pod listwami) i wciśnij płytkę aż zaskoczy zatrzask. Tacka M3 × 8 × 2.</li>
<li>E22P na tacce 05, na stole: przewody do padów, mostek 7–8, 10 kΩ między 6 a 5, kondensator na ekranie (nóżki ok. 5 mm do 10 i 11) + 2 × 100 nF. Opaskę albo gumkę załóż <b>wzdłuż</b> modułu przez otwory na końcach tacki. Tacka M3 × 8 × 2, wtyk IPEX.</li></ul>""", w=150)
S6 = step(6, 'Ekran komory RF', 'krok_K4.png', """<ul class="small">
<li>Koncentryk 16 w szczelinę przy ścianie (po włożeniu koszyka), wtyk na IPEX.</li>
<li>Blachy A i B nasuń z góry.</li>
<li>Śruba masy w otworze A: oczko przewodu 19 od strony komory, podkładki ząbkowane po obu stronach.</li></ul>""")
S7 = step(7, 'Daszek C', 'krok_K5.png', """<ul class="small">
<li>Daszek C połóż na półkach – zamyka komorę od góry. Dociśnie go pokrywa.</li>
<li>Sprawdź, że żaden przewód nie leży na krawędzi blach.</li></ul>""")
S8 = step(8, 'Siodła, uszczelka, pokrywa', 'krok_K6.png', """<ul class="small">
<li><b>Przed pokrywą</b> nasuń siodła 09 na prowadnice od strony pokrywy do oporu przy dnie (rozstaw 86 mm). Sworznie 10 włóż poprzecznie, przez otwór na końcu każdego przełóż kawałek filamentu 1,75 i zagnij końce.</li>
<li>Uszczelkę 08 włóż w rowek korpusu płaską stopką w dół, końcówką wargi ku zewnętrznemu występowi.</li>
<li>Pokrywa dociska ogniwa (1,6 mm luzu) – koszyk nie podskoczy.</li></ul>""")
S9 = step(9, 'Zamki', 'krok_zamek.png', """<ul class="small">
<li>Dźwignia 11 między uszami: oś M3 × 16 przez ucho z otworem 3,4 i dźwignię, wkręca się w drugie ucho. Łeb najwyżej 3 mm.</li>
<li>Kabłąk 12: oś M3 × 30 przez kabłąk, wkręca się w dźwignię.</li>
<li>Zamykanie: poprzeczkę kabłąka załóż na zaczep pokrywy, dźwignię dociśnij w dół do ściany. Za ciężko? Kabłąk 12B (o 0,3 mm dłuższy).</li></ul>""", w=150)
page(f'<h2>Montaż krok po kroku</h2>{S1}{S2}', title='Montaż 1–2')
page(f'{S3}{S4}{S5}', title='Montaż 3–5')
page(f'{S6}{S7}', title='Montaż 6–7')
page(f'{S8}{S9}', title='Montaż 8–9')
page(f"""
<h2>Panel i maszt</h2>
<img src="krok_K7.png" style="width:128mm;display:block;margin:0 auto 4mm">
<div class="grid2">
<div>
<h3><span class="num">10</span>Krzyżak i panel</h3>
<ul class="small">
<li>Krzyżak 03 przykręć do dna korpusu: 4 × M3 × 14 z podkładkami w ślepe otwory od spodu (dno zostaje szczelne). Nie dłuższe – M3 × 16 doszłaby do dna otworu.</li>
<li>Między krzyżak a ramę panelu włóż 4 dystanse 04 (8 mm). Śruby M5 × 25 z podkładkami i nakrętkami samohamownymi.</li>
<li>Przed montażem sprawdź na swoim panelu rozstaw otworów 180 × 211 mm i luz śrub od laminatu.</li>
<li>Panel pionowo (jak w R03) – stały kąt względem obudowy.</li>
</ul>
</div>
<div>
<h3><span class="num">11</span>Maszt</h3>
<ul class="small">
<li>Rura opiera się na obu skosach 120° w wycięciach V siodeł (Ø 30 i Ø 40 – sprawdzone na modelu). Profil kwadratowy ustaw płaską ścianką do siodła.</li>
<li>Każde siodło ma osobny kanał 17,4 × 6,2 mm na taśmę obejmy do 16 mm. Długość obejmy licz razem z drogą przez siodło.</li>
<li>Gniazdo N do góry, dławik w dół. Zostaw miejsce na otwarcie zamków i zdjęcie pokrywy od tyłu.</li>
</ul>
</div>
</div>
<div class="box red small"><b>Bezpieczeństwo.</b> To prototyp bez prób obciążeniowych i wiatrowych. Na dach: dwie wytrzymałe metalowe obejmy i niezależna asekuracja metalowej ramy panelu do masztu. Obudowę osobno zabezpiecz przed upadkiem. Bez tego zostań przy próbie na ziemi.</div>
""", title='Montaż 10–11')

# ---------------- 13 uruchomienie
page("""
<h2>Uruchomienie</h2>
<div class="box warn small"><b>Przed pierwszym włączeniem</b> – multimetrem, bez ogniw i bez panelu:
brak zwarcia 5 V–GND (ESP J1-21/J1-22 i E22P pady 9+10/11) oraz P+–P−; kanały INA nie są połączone ze sobą (VIN− to wyjścia boczników, nie masa);
minusy PV−, BAT− i GND 5 V idą bezpośrednio, poza INA; F1 włożony; antena 868 albo obciążenie 50 Ω na gnieździe N.</div>
<h3>Pierwsze wgranie firmware – tylko raz, na nową, gołą płytkę ESP</h3>
<ol class="small">
<li>Obraz: GitHub → repozytorium <b>TomekR1/solarmesh</b> → Actions → ostatni zielony przebieg <b>build</b> na gałęzi <b>feature/solar-66</b> → Artifacts → <b>solarmesh-s3</b> (wersja od rc24 – starsza wersja S3 nie przyjmie aktualizacji OTA).
W ZIP-ie jest <code>firmware-merged.bin</code> i <code>SHA256SUMS</code>. Sprawdź: <code>shasum -a 256 firmware-merged.bin</code> ma dać tę samą sumę.</li>
<li>esptool: z instalacji PlatformIO albo osobno:
<pre>python3 -m venv ~/esptool-venv &amp;&amp; ~/esptool-venv/bin/pip install esptool==4.8.1</pre></li>
<li>Płytkę bez przewodów podłącz złączem <b>USB</b> (nie COM) i odczytaj port: <code>ls /dev/cu.usbmodem*</code>. Gdy płytka nie odpowiada: przytrzymaj BOOT, naciśnij RST, puść BOOT.</li>
<li>Najpierw kopia całej pamięci (zasada: nic bez kopii), potem zapis. W miejsce PORT wpisz port z punktu 3:
<pre>cd ~/Downloads/solarmesh-s3
E=~/esptool-venv/bin/esptool.py
mkdir -p ~/Documents/SQ6RT-USB-backups
$E --chip esp32s3 --port PORT read_flash 0 0x1000000 ~/Documents/SQ6RT-USB-backups/s3.bin
$E --chip esp32s3 --port PORT write_flash 0x0 firmware-merged.bin</pre></li>
</ol>
<div class="box red small"><b>Uwaga.</b> <code>firmware-merged.bin</code> zapisuje pamięć od adresu 0 i kasuje NVS – ustawienia i klucze węzła. Dlatego tylko pierwszy raz, na nowej płytce.
Każda następna aktualizacja wyłącznie przez OTA z panelu (plik aplikacji, nie „merged”). Narzędzie Wgraj-USB.command z repozytorium jest dla ESP32-C3 – nie używaj go do S3.</div>
<h3>Sprawdzenie na stole (konsola USB)</h3>
<p class="small">Po montażu: przed podłączeniem USB do komputera <b>odepnij przewód 8</b>. Konsola: <code>screen /dev/cu.usbmodem* 115200</code> (wyjście: Ctrl+A, K, Y).
Polecenia z START.txt w repozytorium, każde osobno:</p>
<pre>svc rf
svc status
get radio
svc power
svc report</pre>
<p class="small">Oczekiwane: komunikat E22P OK, w <code>svc power</code> trzy kanały INA i temperatura pakietu („ T x.xC”). Samo OK nie dowodzi łączności – sprawdź drugim węzłem odbiór, nadawanie i przekazanie pakietu (liczniki RX, TX i FWD).
Nie wysyłaj nikomu wyniku <code>svc keys</code>.</p>
""", title='Uruchomienie')

# ---------------- 14 panel i dach
page("""
<h2>Panel www i dach</h2>
<div class="grid2">
<div>
<h3>Panel www</h3>
<ul class="small">
<li>Wi-Fi i logowanie jak w START.txt: Serwis → Domowe Wi-Fi → Szukaj sieci → sieć 2,4 GHz WPA Personal → Zapisz i połącz. Adres po zmianie sieci: <code>svc status</code>.</li>
<li>W Serwisie ustaw czas działania Wi-Fi (domyślnie 60 minut).</li>
<li><b>CH1</b> – napięcie i prąd panelu (produkcja).</li>
<li><b>CH2</b> – prąd akumulatora: plus = ładowanie, minus = rozładowanie.</li>
<li><b>CH3</b> – całe 5 V stacji: ESP i radio razem.</li>
<li><b>Temperatura</b> – DS18B20 w koszyku. Ostrzega o ładowaniu na mrozie.
„Brak pomiaru”: sprawdź przewód 20 i rezystor 4,7 kΩ; podróbka bez zasilania pasożytniczego – nóżkę 3 (VDD) daj na 3,3 V trzecią żyłą.</li>
<li>Firmware aktualizuj już tylko przez OTA z panelu.</li>
</ul>
<h3>Płytka ESP po przyjściu</h3>
<ul class="small">
<li>Tacka zrobiona na 63,5 × 28 mm (dokumentacja YD-ESP32-S3). Zmierz płytkę i sprawdź, czy antena modułu nie wystaje poza płytkę – jeśli wymiar jest inny, poprawię jeden parametr.</li>
<li>Porównaj opisy pinów na płytce z mapą na str. 6 (IO1, IO2, IO4, IO5, IO8, IO9, IO21, IO39–IO42).</li>
</ul>
</div>
<div>
<h3>Uwagi na dach</h3>
<ul class="small">
<li><b>Napięcie panelu zimą.</b> Voc 22,3 V na mrozie rośnie do ok. 25,5 V. To blisko granic: INA3221 26 V, kondensatory wejściowe ładowarki 25 V (układ CN3791 do 28 V). Pierwszej zimy patrz na CH1 w panelu – gdy zbliża się do 25 V, daj znać.</li>
<li><b>Mróz.</b> CN3791 nie ma czujnika temperatury i ładuje też poniżej 0 °C. DS18B20 mierzy temperaturę pakietu, panel ostrzega. Samo odcięcie ładowania wymaga jeszcze tranzystora na plusie panelu.</li>
<li><b>Wilgoć.</b> Gdyby zbierała się para – odpowietrznik membranowy M12 w dolnej ścianie komory RF (x ≈ −50).</li>
<li><b>Antena.</b> Najlepiej krótki kabel N–N i antena wyżej na maszcie, dalej od obudowy. Złącze owiń taśmą samowulkanizującą. Długą antenę podeprzyj osobno.</li>
<li><b>Maszt uziemiony.</b></li>
<li>Po każdej zmianie sprawdź pustą obudowę w docelowym położeniu, także przy przepustach, zanim włożysz ogniwa.</li>
</ul>
<h3>Pliki w paczce</h3>
<ul class="small">
<li><code>druk/</code> – 17 plików STL do druku i START_R04.txt.</li>
<li><code>grafiki/</code> – schematy, mapy pinów, trasa przewodów, blachy, rendery kroków.</li>
<li><code>zrodla/</code> – model CadQuery (Solar_R04.py) i skrypty rysunków.</li>
</ul>
</div>
</div>
""", title='Panel i dach')

out = ['<!doctype html><html lang="pl"><head><meta charset="utf-8"><title>SQ6RT Solar R04 – instrukcja</title><style>', CSS, '</style></head><body>']
for i, (body, wide, title) in enumerate(pages, 1):
    out.append(f'<section class="page{" wide" if wide else ""}">{body}<div class="foot"><span>SQ6RT Solar R04 · instrukcja montażu</span><span>{esc(title)} · str. {i} / {len(pages)}</span></div></section>')
out.append('</body></html>')
(R / 'Instrukcja_R04.html').write_text(''.join(out), encoding='utf-8')
subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--no-pdf-header-footer', '--run-all-compositor-stages-before-draw',
                '--virtual-time-budget=8000', f'--print-to-pdf={R / "Instrukcja_R04.pdf"}', (R / 'Instrukcja_R04.html').as_uri()],
               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print('ok', len(pages), 'stron')
