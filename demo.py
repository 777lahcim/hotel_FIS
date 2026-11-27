"""
demo.py - demonstracja dzialania FIS (prezentacja na zajeciach)

Tryby:
  python demo.py --lead 210 --prev 0 --req 0       # pojedyncze wnioskowanie (CLI)
  python demo.py --interactive                     # wprowadzanie wartosci z klawiatury
  python demo.py --gui                             # suwaki matplotlib + podglad agregacji wyjscia
"""
import argparse
import numpy as np
from src.fis_model import MamdaniFIS, decision, VARIABLES_V2, rules_as_text

fis = MamdaniFIS()

def run_once(lead, prev, req, verbose=True):
    risk, w, _ = fis.evaluate(lead, prev, req, return_details=True)
    risk = float(risk[0]); w = w[0]
    label, action = decision(risk)
    if verbose:
        print("\n=== WEJSCIA ===")
        print(f"  lead_time                 = {lead} dni")
        print(f"  previous_cancellations    = {prev}")
        print(f"  total_of_special_requests = {req}")
        print("=== ROZMYWANIE ===")
        for name, x in zip(["lead_time", "previous_cancellations", "total_of_special_requests"], [lead, prev, req]):
            mu = fis.fuzzify(name, x)
            print(f"  {name:26s}: " + ", ".join(f"{k}={float(v[0]) if np.ndim(v) else float(v):.2f}" for k, v in mu.items()))
        print("=== AKTYWNE REGULY (sila > 0) ===")
        txt = rules_as_text()
        for i in np.argsort(-w):
            if w[i] <= 0: break
            print(f"  [{w[i]:.2f}] {txt[i]}")
        print("=== WYNIK ===")
        print(f"  Ryzyko anulowania: {risk:.1f} %  ->  {label}")
        print(f"  Rekomendowane dzialanie: {action}\n")
    return risk

def interactive():
    print("Podaj wartosci (Enter = koniec).")
    while True:
        s = input("lead_time [dni]: ").strip()
        if not s: break
        p = float(input("previous_cancellations: ") or 0)
        r = float(input("total_of_special_requests: ") or 0)
        run_once(float(s), p, r)

def gui():
    import matplotlib.pyplot as plt
    from matplotlib.widgets import Slider
    fig, ax = plt.subplots(figsize=(9, 5.5))
    plt.subplots_adjust(bottom=0.33)
    ax_l = plt.axes([0.15, 0.20, 0.7, 0.03]); ax_p = plt.axes([0.15, 0.14, 0.7, 0.03]); ax_r = plt.axes([0.15, 0.08, 0.7, 0.03])
    s_l = Slider(ax_l, "lead_time", 0, 365, valinit=120, valstep=1)
    s_p = Slider(ax_p, "prev_cancel", 0, 5, valinit=0, valstep=1)
    s_r = Slider(ax_r, "special_req", 0, 5, valinit=0, valstep=1)

    def update(_=None):
        ax.clear()
        risk, _, agg = fis.evaluate(s_l.val, s_p.val, s_r.val, return_details=True)
        for k, mu in fis.out_mf.items():
            ax.plot(fis.y, mu, "--", lw=1, label=k)
        ax.fill_between(fis.y, agg[0], color="#6764f6", alpha=0.45, label="agregacja")
        ax.axvline(risk[0], color="#FF000F", lw=2.5)
        label, action = decision(float(risk[0]))
        ax.set_title(f"Ryzyko anulowania = {risk[0]:.1f}%  ({label})\n{action}", fontsize=11)
        ax.set_xlabel("cancel_risk [%]"); ax.set_ylabel("mu"); ax.set_ylim(0, 1.05); ax.legend(loc="upper left", fontsize=8)
        fig.canvas.draw_idle()

    for s in (s_l, s_p, s_r): s.on_changed(update)
    update(); plt.show()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lead", type=float); ap.add_argument("--prev", type=float, default=0); ap.add_argument("--req", type=float, default=0)
    ap.add_argument("--interactive", action="store_true"); ap.add_argument("--gui", action="store_true")
    a = ap.parse_args()
    if a.gui: gui()
    elif a.interactive: interactive()
    elif a.lead is not None: run_once(a.lead, a.prev, a.req)
    else: ap.print_help()
