# Ściąga do obrony – FIS: ryzyko anulowania rezerwacji hotelowej

Wszystkie liczby w tym pliku pochodzą z aktualnego kodu (`src/fis_model.py`) i z wyników `validate.py` / `scenarios.py`.

---

## 1. Projekt w dwóch zdaniach

System wnioskowania rozmytego **typu Mamdani** szacuje dla każdej rezerwacji **ryzyko anulowania (0–100 %)** na podstawie trzech danych znanych w chwili rezerwacji. Na tej podstawie podpowiada recepcji / revenue managerowi, **co zrobić z rezerwacją**: zwykłe potwierdzenie, przypomnienie, przedpłata albo depozyt + uwzględnienie w overbookingu.

- **Użytkownik:** recepcja i revenue manager hotelu. Wynik może się wyświetlać przy rezerwacji w systemie hotelowym (PMS).
- **Problem:** w danych **37 %** rezerwacji jest anulowanych → puste pokoje i utracony przychód.
- **Dlaczego logika rozmyta:**
  - pojęcia eksperta są nieostre („rezerwacja z dużym wyprzedzeniem”, „gość z historią anulowań”), a granica 89 / 91 dni nie powinna zmieniać decyzji skokowo;
  - wiedza ma postać reguł słownych IF–THEN;
  - decyzja musi być wyjaśnialna dla personelu: widać, które reguły zadziałały.

---

## 2. Dane

| | |
|---|---|
| Zbiór | **Hotel Booking Demand** – Antonio N., de Almeida A., Nunes L. (2019), *Data in Brief* 22, 41–49 |
| Źródło | Kaggle: `jessemostipak/hotel-booking-demand` (plik `data/hotel_bookings.csv`, 17 MB) |
| Zakres | 2 hotele w Portugalii (City Hotel, Resort Hotel), przyjazdy 07.2015 – 08.2017 |
| Rozmiar | **119 390 rezerwacji**, 32 kolumny, etykieta `is_canceled` (0/1) |
| Anulowane | **37,0 %** (City 41,7 %, Resort 27,8 %) |

**Rola danych:** FIS **nie jest uczony** na danych. Dane posłużyły do:
1. wyboru wejść i ich zakresów;
2. ustawienia granic zbiorów `lead_time` (strojenie v1 → v2);
3. sprawdzenia wyników FIS z rzeczywistymi anulowaniami.

Reguły pochodzą z wiedzy eksperckiej (revenue management), a dane ją potwierdzają lub korygują.

Pliki `hotel_bookings_csv_czysty.csv` / `.xlsx` to okrojona kopia danych (tylko 5 używanych kolumn). Kod z nich nie korzysta.

---

## 3. Zmienne

### Wejścia (wszystkie znane w chwili rezerwacji → system jest **obserwowalny**)

| Zmienna | Znaczenie | Zakres | Jednostka | Skąd w praktyce |
|---|---|---|---|---|
| `lead_time` | ile dni przed przyjazdem zrobiono rezerwację | 0–365 (więcej → obcinane do 365) | dni | data rezerwacji vs data przyjazdu w PMS |
| `previous_cancellations` | ile razy gość wcześniej anulował | 0–5 (więcej → obcinane do 5) | szt. | profil gościa w PMS |
| `total_of_special_requests` | liczba życzeń specjalnych (łóżko, piętro, widok…) | 0–5 | szt. | formularz rezerwacji |

Dane o rozkładach:
- `lead_time`: mediana **69** dni (City 74, Resort 57), P25 = 18, P75 = **160**, P90 = 265, maks. 737. Powyżej 365 dni jest tylko 2,6 % rezerwacji, stąd obcięcie.
- `previous_cancellations` > 5: tylko 0,17 % rezerwacji.

### Wyjście

`cancel_risk` – ryzyko anulowania, **0–100 %** → przekładane na decyzję:

| Ryzyko | Klasa | Działanie |
|---|---|---|
| < 30 % | NISKIE | standardowe potwierdzenie rezerwacji |
| 30–50 % | UMIARKOWANE | automatyczny e-mail z przypomnieniem 14 dni przed przyjazdem |
| 50–70 % | WYSOKIE | prośba o przedpłatę / częściowy depozyt, kontakt z gościem |
| ≥ 70 % | BARDZO WYSOKIE | wymagany depozyt; pokój wliczany do puli overbookingu |

---

## 4. Model FIS

### Typ: Mamdani – dlaczego
- Wiedza ekspercka daje się zapisać jako reguły IF–THEN z wnioskiem słownym („ryzyko wysokie”).
- Wyjście też jest zmienną lingwistyczną (niskie … bardzo wysokie), więc personel rozumie wynik.
- **Sugeno:** wyjście byłoby funkcją / stałą bez naturalnej interpretacji słownej.
- **ANFIS:** wymaga uczenia, a uczenie „rozmywa” czytelność reguł i parametrów. Celem była interpretowalność, a nie maksymalna dokładność.

### Operatory
| Operacja | Wybór | Uzasadnienie |
|---|---|---|
| AND | **min** | reguła jest tak pewna, jak jej najsłabsza przesłanka (standard Mamdani) |
| Implikacja | **min** | obcięcie zbioru wyjściowego na wysokości siły reguły |
| Agregacja | **max** | każda reguła może „poprzeć” swój wniosek; bierzemy najsilniejsze poparcie |
| Defuzyfikacja | **centroid** | wynik uwzględnia cały kształt zbioru zagregowanego, płynne przejścia |
| OR | max (nieużywany – wszystkie reguły to AND) | |

Wszystkie reguły mają wagę 1. Baza jest kompletna (3×3×3), więc dla każdego wejścia odpala co najmniej jedna reguła.

### Funkcje przynależności (wersja finalna v2)

| Zmienna | Zbiór | Typ | Parametry |
|---|---|---|---|
| lead_time [dni] | krótki | trapmf | 0, 0, 30, 90 |
| | średni | trimf | 30, 120, 210 |
| | długi | trapmf | 150, 250, 365, 365 |
| previous_cancellations [szt.] | brak | trimf | 0, 0, 1 |
| | pojedyncze | trimf | 0, 1, 3 |
| | wiele | trapmf | 1, 3, 5, 5 |
| special_requests [szt.] | brak | trimf | 0, 0, 1 |
| | kilka | trimf | 0, 1.5, 3 |
| | wiele | trapmf | 2, 3, 5, 5 |
| cancel_risk [%] | niskie | trapmf | 0, 0, 15, 35 |
| | średnie | trimf | 20, 40, 60 |
| | wysokie | trimf | 45, 65, 85 |
| | bardzo_wysokie | trapmf | 70, 85, 100, 100 |

**Dlaczego takie kształty i parametry:**
- **Trapezy na skrajach** dają „ramię”: wszystko ≥ 250 dni to w pełni „długi”, a 0–30 dni w pełni „krótki”. **Trójkąty w środku** mają jeden typowy punkt. Mało parametrów, łatwo je wyjaśnić.
- **lead_time:** granice dobrane do rozkładu danych:
  - „krótki” w pełni do 30 dni, zanika do 90 (okolice mediany 69);
  - „średni” ma szczyt w 120 dniach;
  - „długi” zaczyna się od 150 (okolice P75 = 160).
- **Zakładkowanie zbiorów** (np. 30–90, 150–210) daje płynne przejścia zamiast skoku decyzji.
- **prev_cancel i special_req są liczbami całkowitymi**, więc zbiory zaczepiono w punktach 0, 1, 3. Co z tego wynika w praktyce:
  - prev = 0 → brak = 1;
  - prev = 1 → pojedyncze = 1;
  - prev = 2 → pojedyncze 0,5 i wiele 0,5;
  - prev ≥ 3 → wiele = 1;
  - req = 1 i req = 2 → kilka = 0,67 (identycznie!);
  - req ≥ 3 → wiele = 1.
- **Wyjście:** 4 zbiory, środki ciężkości ok. **13 / 40 / 65 / 88,5 %**. Stąd na wykresach „tarasy” na tych poziomach.

### Baza reguł – 27 reguł (pełna tablica 3 × 3 × 3)

Ogólna postać: `IF lead_time IS … AND previous_cancellations IS … AND special_requests IS … THEN cancel_risk IS …`

**Jak powstały:** punktacja + przegląd ekspercki.
- Punkty: L (krótki 0, średni 1, długi 2) + P (brak 0, pojedyncze 2, wiele 3) + R (brak 0, kilka −1, wiele −2).
- Suma ≤ 0 → niskie, 1 → średnie, 2 → wysokie, ≥ 3 → bardzo wysokie.
- Potem ręczny przegląd tablicy i **2 korekty** (R06, R21).

**Logika reguł:**
- dłuższe wyprzedzenie → większe ryzyko (gość ma czas zmienić plany, porównuje oferty);
- historia anulowań → silny sygnał ryzyka (największa waga);
- życzenia specjalne → gość jest zaangażowany → mniejsze ryzyko.

| special_req = **brak** | prev: brak | pojedyncze | wiele |
|---|---|---|---|
| lead krótki | N (R01) | W (R04) | BW (R07) |
| lead średni | Ś (R10) | BW (R13) | BW (R16) |
| lead długi | W (R19) | BW (R22) | BW (R25) |

| special_req = **kilka** | brak | pojedyncze | wiele |
|---|---|---|---|
| lead krótki | N (R02) | Ś (R05) | W (R08) |
| lead średni | N (R11) | W (R14) | BW (R17) |
| lead długi | Ś (R20) | BW (R23) | BW (R26) |

| special_req = **wiele** | brak | pojedyncze | wiele |
|---|---|---|---|
| lead krótki | N (R03) | **Ś (R06)*** | Ś (R09) |
| lead średni | N (R12) | Ś (R15) | W (R18) |
| lead długi | **Ś (R21)*** | W (R24) | BW (R27) |

N – niskie, Ś – średnie, W – wysokie, BW – bardzo wysokie.

\* **Korekty eksperckie** (punktacja dawała „niskie”):
- **R06:** historia anulowań nie może dać ryzyka niskiego, nawet przy krótkim lead i wielu życzeniach;
- **R21:** długi horyzont utrzymuje ryzyko co najmniej średnie, mimo wielu życzeń.

---

## 5. Jak działa wnioskowanie – przykład krok po kroku

**Wejście (demo): lead_time = 200, prev_cancel = 1, special_req = 0**

1. **Rozmywanie:**
   - lead 200 → średni = (210−200)/90 = **0,11**, długi = (200−150)/100 = **0,50**, krótki = 0;
   - prev 1 → pojedyncze = **1**;
   - req 0 → brak = **1**.
2. **Siła reguł (AND = min):**
   - R22 (długi, pojedyncze, brak) = min(0,50; 1; 1) = **0,50** → bardzo wysokie;
   - R13 (średni, pojedyncze, brak) = min(0,11; 1; 1) = **0,11** → bardzo wysokie;
   - pozostałe = 0.
3. **Implikacja (min):** zbiór „bardzo wysokie” obcięty na 0,50 i na 0,11.
4. **Agregacja (max):** wychodzi „bardzo wysokie” obcięte na 0,50.
5. **Defuzyfikacja (centroid):** **86,9 %** → BARDZO WYSOKIE → depozyt + pula overbookingu.

**Drugi przykład (granica zbiorów): lead = 60, prev = 0, req = 0**
- krótki = 0,5, średni = 0,33;
- R01 → niskie (0,5), R10 → średnie (0,33);
- centroid z dwóch obciętych zbiorów = **25,4 %**, czyli wynik pośredni między „tarasami” 13 % i 40 %.

**Skąd „tarasy” na powierzchni:** gdy wszystkie aktywne reguły wskazują ten sam zbiór wyjściowy, centroid jest równy środkowi tego zbioru niezależnie od siły reguły. Dlatego np. dla lead 90–150 przy braku historii i życzeń wynik stoi na 40 %. Wynik zmienia się tylko w strefach zakładkowania zbiorów wejściowych.

---

## 6. Implementacja

- **Język:** Python 3 (działa na 3.7+).
- **Biblioteki:**
  - **NumPy:** obliczenia, własna wektorowa implementacja Mamdaniego;
  - **pandas:** wczytanie danych, walidacja;
  - **matplotlib:** wykresy i GUI demo.
- **Implementacja własna**, bez gotowej biblioteki fuzzy. Dzięki temu mamy pełną kontrolę nad każdym krokiem i szybko liczymy 119 tys. rezerwacji naraz (paczkami po 5000).
- **MATLAB:** eksport do `hotel_cancel_risk.fis` (Fuzzy Logic Toolbox). Ten sam model można sprawdzić przez `readfis` / `evalfis` / `gensurf` / `ruleview`.

| Plik | Za co odpowiada |
|---|---|
| `src/fis_model.py` | **serce projektu:** funkcje przynależności (trimf, trapmf), zmienne v1 i v2, 27 reguł + korekty, klasa `MamdaniFIS` (rozmywanie → reguły → agregacja → centroid), progi decyzji |
| `demo.py` | demo: `--lead 200 --prev 1 --req 0` (wypisuje rozmywanie, aktywne reguły z siłą, wynik i działanie), `--interactive` (wpisywanie z klawiatury), `--gui` (suwaki + wykres zbioru zagregowanego) |
| `scenarios.py` | 8 scenariuszy testowych → `results/scenarios.csv` |
| `plots.py` | wykresy → `figures/`: funkcje przynależności, v1 vs v2, powierzchnie 3D, przekroje 2D, macierz reguł |
| `validate.py` | weryfikacja na 119 390 rezerwacjach: AUC, accuracy, precision, recall, kalibracja, klasy → `results/metrics.txt`, `figures/validation_*.png` |
| `export_matlab_fis.py` | generuje `hotel_cancel_risk.fis` z modelu Pythona (ten sam model, nie osobny) |
| `run_fis.m` | demo w MATLAB-ie: scenariusze + 2 powierzchnie |
| `README.md` | instrukcja uruchomienia |

**Uruchomienie:**
```
pip install -r requirements.txt
python demo.py --lead 200 --prev 1 --req 0
python demo.py --gui
python scenarios.py
python plots.py
python validate.py
```

---

## 7. Scenariusze testowe (8/8 zgodnych z oczekiwaniami)

| | Opis | lead | prev | req | Ryzyko | Klasa |
|---|---|---|---|---|---|---|
| S1 | last-minute, nowy gość, 2 życzenia | 3 | 0 | 2 | 14,3 % | niskie |
| S2 | standard, 3 miesiące wcześniej | 120 | 0 | 0 | 40,0 % | umiarkowane |
| S3 | bardzo wczesna rezerwacja | 300 | 0 | 0 | 65,0 % | wysokie |
| S4 | wczesna + 1 wcześniejsze anulowanie | 200 | 1 | 0 | 86,9 % | b. wysokie |
| S5 | krótki lead, ale 3 anulowania | 14 | 3 | 0 | 88,5 % | b. wysokie |
| S6 | długi lead, ale 3 życzenia | 250 | 0 | 3 | 40,0 % | umiarkowane |
| S7 | poza zakresem (500 dni, 8 anulowań) | 500 | 8 | 0 | 88,5 % | b. wysokie |
| S8 | granica krótki/średni | 60 | 0 | 0 | 25,4 % | niskie |

**Co pokazują:**
- S2 → S3: większe wyprzedzenie podnosi ryzyko z 40 do 65 %.
- S4, S5: historia anulowań dominuje nad resztą.
- S6: życzenia obniżają ryzyko długiej rezerwacji do średniego.
- S7: obcinanie do zakresu działa stabilnie.
- S8: płynne przejście między zbiorami.

---

## 8. Trendy (wykresy)

- **Powierzchnia ryzyko(lead_time, prev_cancel)** przy req = 0:
  - ryzyko rośnie z oboma wejściami;
  - już 1 wcześniejsze anulowanie daje „bardzo wysokie” dla średniego i długiego lead.
- **Powierzchnia ryzyko(lead_time, special_req)** przy prev = 0: życzenia obniżają ryzyko na całym zakresie.
- **Przekroje 2D:**
  - przy braku historii i życzeń próg 30 % przekraczany jest ok. 60–90 dni, a próg 50 % ok. 200 dni;
  - linia dla prev = 1 zaczyna się na 65 % i od ok. 90 dni dochodzi do 88 %;
  - dla prev = 3 ryzyko jest stałe, ok. 87–88,5 %.
- **Linie req = 1, 2, 3 nakładają się** (przy prev = 0). To nie błąd:
  - req = 1 i 2 mają identyczną przynależność (kilka = 0,67);
  - przy braku historii „kilka” i „wiele” prowadzą do tych samych klas wyjścia (krótki/średni → niskie, długi → średnie dzięki korekcie R21).
- **Drobne „falowanie”** (np. 88,5 → 86,5 % przy prev = 3) wynika z centroidu, gdy aktywne są dwa zbiory wyjściowe o różnej szerokości. Nie zmienia to klasy decyzji.

---

## 9. Strojenie v1 → v2

Zmieniono **tylko zbiory `lead_time`**. Reguły i operatory zostały bez zmian.

| | krótki | średni | długi |
|---|---|---|---|
| **v1** (równy podział 0–365) | 0, 0, 60, 150 | 60, 180, 300 | 240, 330, 365, 365 |
| **v2** (wg rozkładu danych) | 0, 0, 30, 90 | 30, 120, 210 | 150, 250, 365, 365 |

- **Problem v1:** „krótki” obejmował rezerwacje aż do 150 dni, choć połowa rezerwacji ma lead ≤ 69 dni. Dla 60–250 dni ryzyko było zaniżone (np. 100 dni: 25 % w v1 vs 40 % w v2).
- **Efekt strojenia:**

| | AUC | accuracy | precision | recall |
|---|---|---|---|---|
| v1 | 0,689 | 69,6 % | 80,9 % | 23,4 % |
| **v2** | **0,723** | **70,1 %** | 71,4 % | **32,2 %** |

v2 wykrywa wyraźnie więcej anulowań (recall 23 → 32 %) kosztem trochę większej liczby fałszywych alarmów (precision 81 → 71 %).

---

## 10. Ocena na danych (validate.py, 119 390 rezerwacji)

**Klasyfikacja przy progu 50 %** (ryzyko ≥ 50 % = „przewidujemy anulowanie”):
- **accuracy 70,1 %**, a model „nikt nie anuluje” daje 63,0 %;
- **AUC = 0,723**. To prawdopodobieństwo, że losowa anulowana rezerwacja dostanie wyższe ryzyko niż losowa nieanulowana; 0,5 to losowanie, 1,0 to ideał;
- TP 14 258, TN 69 450, FP 5 716, FN 29 966.

**Klasy decyzyjne vs rzeczywistość** (najważniejszy dowód sensowności):

| Klasa FIS | Udział rezerwacji | Rzeczywiście anulowane |
|---|---|---|
| NISKIE | 61 % | 24 % |
| UMIARKOWANE | 22 % | 47 % |
| WYSOKIE | 13 % | 63 % |
| BARDZO WYSOKIE | 4 % | 98 % |

→ odsetek anulowań **rośnie monotonicznie z klasą**, więc kolejność klas jest poprawna.

**Kalibracja względem lead_time** (dane vs średnie ryzyko FIS v2):

| lead [dni] | 0–7 | 8–30 | 31–60 | 61–90 | 91–120 | 121–180 | 181–270 | 271–365 | >365 |
|---|---|---|---|---|---|---|---|---|---|
| dane | 9,6 | 27,9 | 36,4 | 39,5 | 44,5 | 44,8 | 48,3 | 67,2 | 67,7 |
| FIS v2 | 14,7 | 15,0 | 18,0 | 25,9 | 31,6 | 33,9 | 54,7 | 66,1 | 61,4 |

Trend się zgadza (ryzyko rośnie z lead_time). Na krańcach FIS trafia dobrze, a **w przedziale 8–180 dni zaniża** ryzyko o 10–18 punktów procentowych.

---

## 11. Odstępstwa i ich wyjaśnienie

1. **Zaniżone ryzyko dla 8–180 dni.** Trzy wejścia nie tłumaczą wszystkiego. Dużą część anulowań w tym przedziale wyjaśniają zmienne spoza modelu: kanał sprzedaży, typ hotelu (City 42 % vs Resort 28 %), typ depozytu. Można by to poprawić strojeniem zbioru „średni” albo dodaniem wejść.
2. **„Wiele wcześniejszych anulowań”: dane nie potwierdzają reguły.**

   | prev_cancel | 0 | 1 | 2 | 3 | 4 | 5 |
   |---|---|---|---|---|---|---|
   | % anulowanych | 33,9 | **94,4** | 32,8 | 30,8 | 22,6 | 10,5 |
   | liczba rezerwacji | 112 906 | 6 051 | 116 | 65 | 31 | 19 |

   Grupy 2–5 to razem tylko **231 rezerwacji**, czyli za mało, by na nich opierać reguły. Prawdopodobnie to stali klienci firmowi / agencje, którzy rezerwują i anulują rutynowo. Reguła opiera się na wiedzy eksperckiej. Grupa prev = 1 (94 %) mocno potwierdza, że historia anulowań to silny sygnał.
3. **Klasa BARDZO WYSOKIE ma 98 % trafień,** głównie dzięki grupie prev = 1. Ta grupa nakłada się z rezerwacjami „Non Refund” (opisane niżej).
4. **deposit_type pominięty:** „Non Refund” (bezzwrotne) ma **99,4 %** anulowań, „No Deposit” 28,4 %. To paradoks (kto płaci bezzwrotnie, rzadziej powinien anulować), czyli najpewniej artefakt sposobu zapisu w danych, np. masowe rezerwacje grupowe agencji. Wymaga wyjaśnienia z hotelem, zanim użyje się tej zmiennej.
5. **special_requests: dane potwierdzają regułę:** 0 życzeń → 47,7 %, 1 → 22,0 %, 2 → 22,1 %, 3 → 17,9 %, 4 → 10,6 %, 5 → 5,0 % anulowań.

---

## 12. Wnioski

- **Cel osiągnięty:** działający FIS Mamdani ocenia ryzyko anulowania i wskazuje działanie dla recepcji. Klasy decyzyjne dobrze rozdzielają rezerwacje (24 % → 98 % anulowań).
- **Najważniejszy wniosek:** historia anulowań i wyprzedzenie rezerwacji to najsilniejsze sygnały, a życzenia specjalne działają ochronnie.
- **Wyjaśnialność:** dla każdej rezerwacji widać, które reguły zadziałały i z jaką siłą (`demo.py`).
- **Ograniczenia:**
  - tylko 3 wejścia;
  - reguły eksperckie, nieuczone;
  - FIS zaniża ryzyko dla średniego wyprzedzenia;
  - dane z 2 hoteli w Portugalii z lat 2015–2017, więc ograniczona przenaszalność.
- **Możliwe ulepszenia:**
  - nowe wejścia: deposit_type (po wyjaśnieniu), typ hotelu, kanał sprzedaży, segment rynku;
  - automatyczne strojenie parametrów (ANFIS / algorytm genetyczny) przy zachowaniu struktury reguł;
  - wersja Sugeno do szybkiego scoringu w PMS;
  - ocena na nowszych danych z innych hoteli; dobór progów 30/50/70 % pod koszty hotelu (koszt pustego pokoju vs koszt nadmiernego overbookingu).

---

## 13. Mapa slajdów – co który pokazuje

| # | Slajd | Kluczowy przekaz |
|---|---|---|
| 1 | Tytuł | problem, cel, użytkownik, skład zespołu |
| 2 | Problem i zastosowanie | 37 % anulowań; problem → dane → FIS → decyzja; dlaczego fuzzy |
| 3 | Zmienne | 3 wejścia + wyjście, zakresy, jednostki, pozyskanie z PMS, progi decyzji |
| 4 | Typ i architektura | dlaczego Mamdani; schemat: rozmywanie → reguły → agregacja → centroid |
| 5 | Zbiory rozmyte | tabela parametrów + wykresy funkcji przynależności |
| 6 | Baza wiedzy | 27 reguł, źródło wiedzy, punktacja + 2 korekty, operatory |
| 7 | Macierz reguł | pełna tablica 3×3×3 |
| 8 | Implementacja + demo | Python/NumPy, własna implementacja; demo 200/1/0 → 86,9 % |
| 9 | Scenariusze | 8 scenariuszy, wszystkie zgodne z oczekiwaniem |
| 10 | Powierzchnia 3D | lead × prev_cancel; tarasy = cecha Mamdani + centroid |
| 11 | Strojenie v1 → v2 | zbiory lead_time przed/po + druga powierzchnia (lead × special_req) |
| 12 | Przekroje 2D | progi 30/50/70 %; historia podnosi krzywą, życzenia obniżają |
| 13 | Ocena | scenariusze, AUC 0,723, accuracy 70,1 %, kalibracja, klasy decyzyjne, odstępstwo |
| 14 | Wnioski | wnioski, ograniczenia, rozwój |

---

## 14. Pojęcia, które trzeba umieć wytłumaczyć

- **Zmienna lingwistyczna:** zmienna, której wartościami są słowa („krótki”, „średni”, „długi”), a każde słowo to zbiór rozmyty na osi liczbowej.
- **Funkcja przynależności μ(x):** stopień (0–1), w jakim wartość x należy do zbioru; np. lead 200 jest „długi” w stopniu 0,5.
- **Rozmywanie (fuzyfikacja):** zamiana liczby na stopnie przynależności do wszystkich zbiorów danej zmiennej.
- **Siła odpalenia reguły:** min ze stopni przynależności przesłanek (AND = min).
- **Implikacja Mamdaniego (min):** obcięcie zbioru wyjściowego reguły na wysokości jej siły.
- **Agregacja (max):** złożenie obciętych zbiorów wszystkich reguł w jeden kształt.
- **Defuzyfikacja (centroid):** środek ciężkości zbioru zagregowanego, czyli jedna liczba (%).
- **Mamdani vs Sugeno:**
  - Mamdani: następnik reguły to zbiór rozmyty, a na końcu potrzebna jest defuzyfikacja;
  - Sugeno: następnik to funkcja / stała, a wynik to średnia ważona (szybsze, mniej czytelne).
- **ANFIS:** Sugeno + sieć neuronowa; parametry uczone z danych.
- **AUC:** jak dobrze wynik porządkuje rezerwacje (anulowane wyżej niż nieanulowane); nie zależy od progu.
- **Accuracy / precision / recall:**
  - accuracy: % trafnych decyzji;
  - precision: ile z oznaczonych jako „anuluje” naprawdę anulowało;
  - recall: ile anulowań wykryliśmy.
- **Kalibracja:** czy ryzyko 40 % oznacza, że w praktyce anuluje ok. 40 % takich rezerwacji.
