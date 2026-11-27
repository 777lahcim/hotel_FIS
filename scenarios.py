"""
scenarios.py - scenariusze testowe (wejscie -> wynik -> oczekiwane zachowanie) -> results/scenarios.csv
  python scenarios.py
"""
import os, csv
from src.fis_model import MamdaniFIS, decision

SCENARIOS = [
    # id, opis, lead, prev, req, oczekiwane
    ("S1", "Last-minute, nowy gosc, 2 zyczenia", 3, 0, 2, "niskie"),
    ("S2", "Standard, 3 mies. wczesniej, bez zyczen", 120, 0, 0, "srednie"),
    ("S3", "Bardzo wczesna rezerwacja, bez zyczen", 300, 0, 0, "wysokie"),
    ("S4", "Wczesna rezerwacja + 1 wczesniejsze anulowanie", 200, 1, 0, "bardzo wysokie"),
    ("S5", "Krotki lead, ale 3 wczesniejsze anulowania", 14, 3, 0, "bardzo wysokie"),
    ("S6", "Dlugi lead, ale 3 specjalne zyczenia", 250, 0, 3, "srednie"),
    ("S7", "Graniczny: lead > zakresu (500 dni), 8 anulowan", 500, 8, 0, "bardzo wysokie (obciecie do zakresu)"),
    ("S8", "Graniczny: przejscie krotki/sredni (lead = 60)", 60, 0, 0, "miedzy niskie a srednie"),
]

if __name__ == "__main__":
    fis = MamdaniFIS()
    here = os.path.dirname(os.path.abspath(__file__)); os.makedirs(f"{here}/results", exist_ok=True)
    rows = []
    for sid, desc, l, p, r, exp in SCENARIOS:
        y = float(fis.evaluate(l, p, r)[0]); lab, act = decision(y)
        rows.append([sid, desc, l, p, r, round(y, 1), lab, exp, act])
        print(f"{sid}: lead={l:>3} prev={p} req={r} -> {y:5.1f}% {lab:15s} (oczekiwane: {exp})")
    with open(f"{here}/results/scenarios.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";"); w.writerow(["id", "opis", "lead_time", "prev_cancel", "special_req", "risk_%", "klasa", "oczekiwane", "dzialanie"]); w.writerows(rows)
