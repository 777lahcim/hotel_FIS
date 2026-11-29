"""
validate.py - weryfikacja FIS na rzeczywistych danych (hotel_bookings.csv, 119 390 rezerwacji)
  python validate.py                       # domyslnie data/hotel_bookings.csv
  python validate.py --csv sciezka.csv

Wyniki: results/metrics.txt, results/calibration_lead.csv, results/risk_classes.csv,
        figures/validation_calibration.png, figures/validation_classes.png
FIS NIE jest uczony na danych - dane sluza do weryfikacji wiedzy eksperckiej i strojenia (v1 -> v2).
"""
import os, argparse
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from src.fis_model import MamdaniFIS, VARIABLES_V1, VARIABLES_V2, DECISIONS

HERE = os.path.dirname(os.path.abspath(__file__))

def auc_score(y, s):
    """AUC ROC (statystyka Manna-Whitneya, z obsluga remisow)."""
    y = np.asarray(y); s = np.asarray(s, dtype=float)
    ranks = pd.Series(s).rank(method="average").values
    n1 = float(y.sum()); n0 = float(len(y)) - n1   # float: na Windows int32 przepelnia n1*n0
    return (ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)

def metrics(y, risk, thr=50):
    pred = (risk >= thr).astype(int)
    tp = int(((pred == 1) & (y == 1)).sum()); tn = int(((pred == 0) & (y == 0)).sum())
    fp = int(((pred == 1) & (y == 0)).sum()); fn = int(((pred == 0) & (y == 1)).sum())
    acc = (tp + tn) / len(y); prec = tp / max(tp + fp, 1); rec = tp / max(tp + fn, 1)
    return dict(AUC=auc_score(y, risk), accuracy=acc, precision=prec, recall=rec,
                F1=2 * prec * rec / max(prec + rec, 1e-12), TP=tp, TN=tn, FP=fp, FN=fn,
                MAE_kalibracji=np.abs(risk / 100 - y).mean())

def classify(risk):
    edges = [-1] + [d[0] for d in DECISIONS]
    return pd.cut(risk, bins=edges, right=False, labels=[d[1] for d in DECISIONS])

def main(csv):
    df = pd.read_csv(csv)
    y = df["is_canceled"].values.astype(int)
    X = (df["lead_time"].values, df["previous_cancellations"].values, df["total_of_special_requests"].values)
    lines = [f"Plik: {csv}", f"Liczba rezerwacji: {len(df)}", f"Odsetek anulowanych (dane): {y.mean():.3f}",
             f"Baseline 'nikt nie anuluje' accuracy: {1 - y.mean():.3f}", ""]
    res = {}
    for tag, var in [("v1", VARIABLES_V1), ("v2", VARIABLES_V2)]:
        risk = MamdaniFIS(variables=var).evaluate_batch(*X)
        res[tag] = risk
        m = metrics(y, risk)
        lines.append(f"[{tag}] " + ", ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in m.items()))
    df["risk_v2"] = res["v2"]; df["risk_v1"] = res["v1"]

    # kalibracja wzgledem lead_time
    bins = [-1, 7, 30, 60, 90, 120, 180, 270, 365, 10_000]
    df["lead_bin"] = pd.cut(df["lead_time"], bins=bins)
    cal = df.groupby("lead_bin", observed=True).agg(n=("is_canceled", "size"), cancel_rate=("is_canceled", "mean"),
                                                    risk_v1=("risk_v1", "mean"), risk_v2=("risk_v2", "mean"))
    cal["cancel_rate"] *= 100
    cal.to_csv(f"{HERE}/results/calibration_lead.csv", sep=";", float_format="%.2f")

    # klasy decyzyjne: czy rzeczywisty odsetek anulowan rosnie z klasa?
    df["klasa"] = classify(df["risk_v2"].values)
    cls = df.groupby("klasa", observed=False).agg(n=("is_canceled", "size"), cancel_rate=("is_canceled", "mean"))
    cls["udzial_%"] = cls["n"] / len(df) * 100; cls["cancel_rate"] *= 100
    cls.to_csv(f"{HERE}/results/risk_classes.csv", sep=";", float_format="%.2f")

    # zmienne spoza modelu (do dyskusji ograniczen)
    extra = []
    for col in ["hotel", "deposit_type", "previous_cancellations", "total_of_special_requests"]:
        if col in df:
            g = df.groupby(col)["is_canceled"].agg(["size", "mean"])
            if col == "previous_cancellations": g = g.head(6)
            extra.append(f"\nOdsetek anulowan wg {col}:\n" + (g.assign(mean=lambda t: (t["mean"] * 100).round(1))).to_string())
    lines += ["", "Kalibracja wg lead_time [%]:", cal.round(1).to_string(), "", "Klasy decyzyjne (v2):", cls.round(1).to_string()] + extra
    txt = "\n".join(lines); print(txt)
    open(f"{HERE}/results/metrics.txt", "w", encoding="utf-8").write(txt)

    # wykresy
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(7.4, 3.5)); x = np.arange(len(cal))
    ax.bar(x, cal["cancel_rate"], color="#e4e7ff", edgecolor="#6764f6", label="dane: % anulowanych")
    ax.plot(x, cal["risk_v1"], "o--", color="#93a1ff", lw=2, label="FIS v1: średnie ryzyko")
    ax.plot(x, cal["risk_v2"], "o-", color="#FF000F", lw=2.5, label="FIS v2: średnie ryzyko")
    ticks = [f"{int(b.left) + 1}–{int(b.right)}" if b.right < 10_000 else f">{int(b.left)}" for b in cal.index]
    ax.set_xticks(x); ax.set_xticklabels(ticks, fontsize=9.5)
    ax.set_xlabel("lead_time [dni]"); ax.set_ylabel("%"); ax.set_ylim(0, 100); ax.legend(frameon=False, fontsize=9.5, loc="upper left")
    ax.set_title("Kalibracja: rzeczywisty odsetek anulowań vs wyjście FIS", fontweight="bold")
    fig.tight_layout(); fig.savefig(f"{HERE}/figures/validation_calibration.png", dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.6, 3.5))
    ax.bar(cls.index.astype(str), cls["cancel_rate"], color=["#4F9A78", "#EEB84A", "#ff957e", "#FF000F"])
    for i, (r, u) in enumerate(zip(cls["cancel_rate"], cls["udzial_%"])):
        ax.text(i, r + 2, f"{r:.0f}%\n(udział {u:.0f}%)", ha="center", fontsize=9)
    ax.set_xticks(range(len(cls))); ax.set_xticklabels(["NISKIE", "UMIARK.", "WYSOKIE", "B. WYSOKIE"], fontsize=10)
    ax.set_ylim(0, 110); ax.set_ylabel("rzeczywisty % anulowanych")
    ax.set_title("Klasy decyzyjne FIS vs rzeczywistość", fontweight="bold")
    fig.tight_layout(); fig.savefig(f"{HERE}/figures/validation_classes.png", dpi=160); plt.close(fig)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--csv", default=os.path.join(HERE, "data", "hotel_bookings.csv"))
    a = ap.parse_args()
    if not os.path.exists(a.csv):
        raise SystemExit(f"Brak pliku {a.csv}. Pobierz hotel_bookings.csv z Kaggle (patrz data/README_data.md).")
    main(a.csv)
