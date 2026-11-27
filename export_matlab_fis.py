"""
export_matlab_fis.py - eksport modelu do formatu MATLAB Fuzzy Logic Toolbox (.fis)
  python export_matlab_fis.py   ->  hotel_cancel_risk.fis
W MATLAB:  fis = readfis('hotel_cancel_risk.fis'); fuzzyLogicDesigner(fis); evalfis(fis,[200 1 0])
"""
import os
from src.fis_model import VARIABLES_V2, OUTPUT, RULES, INPUT_NAMES

def fmt(p): return "[" + " ".join(str(v) for v in p) + "]"

def export(path):
    L = ["[System]", "Name='hotel_cancel_risk'", "Type='mamdani'", "Version=2.0", "NumInputs=3", "NumOutputs=1",
         f"NumRules={len(RULES)}", "AndMethod='min'", "OrMethod='max'", "ImpMethod='min'", "AggMethod='max'", "DefuzzMethod='centroid'", ""]
    for i, n in enumerate(INPUT_NAMES, 1):
        v = VARIABLES_V2[n]
        L += [f"[Input{i}]", f"Name='{n}'", f"Range={fmt(v['range'])}", f"NumMFs={len(v['sets'])}"]
        L += [f"MF{j}='{k}':'{t}',{fmt(p)}" for j, (k, (t, p)) in enumerate(v["sets"].items(), 1)] + [""]
    L += ["[Output1]", f"Name='{OUTPUT['name']}'", f"Range={fmt(OUTPUT['range'])}", f"NumMFs={len(OUTPUT['sets'])}"]
    L += [f"MF{j}='{k}':'{t}',{fmt(p)}" for j, (k, (t, p)) in enumerate(OUTPUT["sets"].items(), 1)] + ["", "[Rules]"]
    idx = [{k: j for j, k in enumerate(VARIABLES_V2[n]["sets"], 1)} for n in INPUT_NAMES]
    oidx = {k: j for j, k in enumerate(OUTPUT["sets"], 1)}
    for ant, o in RULES:
        L.append(" ".join(str(idx[i][a]) for i, a in enumerate(ant)) + f", {oidx[o]} (1) : 1")
    open(path, "w").write("\n".join(L) + "\n")

if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hotel_cancel_risk.fis"); export(out); print("Zapisano", out)
