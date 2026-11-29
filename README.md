# FIS: Ryzyko anulowania rezerwacji hotelowej (Mamdani)

Projekt zaliczeniowy FIS 2026/2027. System wnioskowania rozmytego typu Mamdani szacuje ryzyko anulowania rezerwacji
(0–100 %) i rekomenduje działanie dla recepcji / revenue managera (potwierdzenie, przypomnienie, przedpłata, overbooking).

Dane: Hotel Booking Demand (Antonio, Almeida, Nunes, Data in Brief 22, 2019), Kaggle:
https://www.kaggle.com/datasets/jessemostipak/hotel-booking-demand – 119 390 rezerwacji, 2 hotele w Portugalii, 07.2015–08.2017.

## Model
| Element | Wartość |
|---|---|
| Typ | Mamdani (reguły czytelne dla eksperta, wyjście jako zbiór rozmyty) |
| Wejścia | lead_time [0–365 dni], previous_cancellations [0–5], total_of_special_requests [0–5] |
| Wyjście | cancel_risk [0–100 %] – niskie / średnie / wysokie / bardzo_wysokie |
| Reguły | 27 (pełna tablica 3×3×3) |
| Operatory | AND = min, implikacja = min, agregacja = max, defuzyfikacja = centroid |
| Decyzja | <30 % potwierdzenie; 30–50 % przypomnienie; 50–70 % przedpłata; ≥70 % depozyt + pula overbookingu |

## Struktura
```
src/fis_model.py        model: funkcje przynależności (v1 i v2), reguły, wnioskowanie, decyzja
demo.py                 demo na prezentację (CLI / tryb interaktywny / GUI z suwakami)
scenarios.py            scenariusze testowe -> results/scenarios.csv
plots.py                funkcje przynależności, macierz reguł, trendy 2D, powierzchnie 3D -> figures/
validate.py             weryfikacja na hotel_bookings.csv (AUC, accuracy, kalibracja, klasy, v1 vs v2)
export_matlab_fis.py    eksport do hotel_cancel_risk.fis (MATLAB Fuzzy Logic Toolbox)
hotel_cancel_risk.fis   gotowy plik FIS dla MATLAB
run_fis.m               demo w MATLAB (evalfis + gensurf)
data/README_data.md     skąd pobrać dane
```

## Uruchomienie (Python ≥ 3.7, sprawdzone na 3.7 i nowszych)
```
pip install -r requirements.txt
python demo.py --lead 200 --prev 1 --req 0     # pojedyncze wnioskowanie z wyjaśnieniem aktywnych reguł
python demo.py --gui                           # suwaki – główne demo na prezentacji
python demo.py --interactive
python scenarios.py
python plots.py
python validate.py                             # wymaga data/hotel_bookings.csv (dołączony w repozytorium)
```
Zalecana kolejność: `scenarios.py` → `plots.py` → `validate.py` → `demo.py --gui` (demo na prezentacji).
`validate.py` zapisuje `results/metrics.txt` oraz wykresy `figures/validation_*.png`, które są na slajdzie 13 prezentacji („Ocena poprawności i strojenie”).

## Wyniki walidacji (119 390 rezerwacji, próg decyzji 50 %)
| Wersja | AUC | accuracy | precision | recall |
|---|---|---|---|---|
| v1 (równy podział lead_time) | 0.689 | 69,6 % | 80,9 % | 23,4 % |
| v2 (granice wg rozkładu danych) | 0.723 | 70,1 % | 71,4 % | 32,2 % |

Punkt odniesienia: model „nikt nie anuluje” ma accuracy 63,0 %. Rzeczywisty odsetek anulowań rośnie z klasą decyzji (24 % → 47 % → 63 % → 98 %). FIS zaniża ryzyko dla lead_time 8–180 dni (np. 8–30 dni: dane 28 %, FIS 15 %).

## MATLAB (opcjonalnie)
```
fis = readfis('hotel_cancel_risk.fis'); evalfis(fis,[200 1 0])
run_fis
```

## Ograniczenia
FIS nie jest uczony – dane służą do weryfikacji i strojenia parametrów. Reguła „wiele wcześniejszych anulowań → bardzo wysokie”
pochodzi z wiedzy eksperckiej; w danych grupy z 2–5 anulowaniami są małe (231 rezerwacji) i anulują rzadziej niż grupa z 1 anulowaniem (94 %). Pominięto deposit_type (w danych „Non Refund”
ma paradoksalnie bardzo wysoki odsetek anulowań – artefakt danych), typ hotelu, kanał sprzedaży, segment rynku.

## Narzędzia generatywne
Asystent AI został użyty do wsparcia przy szkielecie kodu, wykresach i układzie slajdów. Zespół zweryfikował
reguły, parametry i wyniki oraz odpowiada za ich poprawność.
