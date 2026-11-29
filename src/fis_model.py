"""
fis_model.py - Mamdani FIS: ryzyko anulowania rezerwacji hotelowej
Dataset: Hotel Booking Demand (Antonio, Almeida, Nunes, 2019), Kaggle: jessemostipak/hotel-booking-demand

Wejscia:
  lead_time                 [0, 365] dni     (wartosci > 365 obcinane do 365)
  previous_cancellations    [0, 5]   szt.    (wartosci > 5 obcinane do 5)
  total_of_special_requests [0, 5]   szt.
Wyjscie:
  cancel_risk               [0, 100] %

Operatory: AND = min, implikacja = min, agregacja = max, defuzyfikacja = centroid.
"""
import numpy as np

# ---------------------------------------------------------------- funkcje przynaleznosci
def trimf(x, p):
    a, b, c = p
    x = np.asarray(x, dtype=float)
    left = np.where(b > a, (x - a) / (b - a + 1e-12), (x >= b).astype(float))
    right = np.where(c > b, (c - x) / (c - b + 1e-12), (x <= b).astype(float))
    return np.clip(np.minimum(left, right), 0.0, 1.0)

def trapmf(x, p):
    a, b, c, d = p
    x = np.asarray(x, dtype=float)
    left = np.where(b > a, (x - a) / (b - a + 1e-12), (x >= b).astype(float))
    right = np.where(d > c, (d - x) / (d - c + 1e-12), (x <= c).astype(float))
    return np.clip(np.minimum(np.minimum(left, right), 1.0), 0.0, 1.0)

MF_FUN = {"trimf": trimf, "trapmf": trapmf}

# ---------------------------------------------------------------- zmienne lingwistyczne
# Wersja v2 (finalna) - parametry dopasowane do rozkladow w danych (mediana lead_time ok. 69 dni, P75 ok. 160 dni)
VARIABLES_V2 = {
    "lead_time": {
        "range": (0, 365), "unit": "dni",
        "sets": {
            "krotki":  ("trapmf", (0, 0, 30, 90)),
            "sredni":  ("trimf",  (30, 120, 210)),
            "dlugi":   ("trapmf", (150, 250, 365, 365)),
        },
    },
    "previous_cancellations": {
        "range": (0, 5), "unit": "szt.",
        "sets": {
            "brak":   ("trimf",  (0, 0, 1)),
            "pojedyncze": ("trimf", (0, 1, 3)),
            "wiele":  ("trapmf", (1, 3, 5, 5)),
        },
    },
    "total_of_special_requests": {
        "range": (0, 5), "unit": "szt.",
        "sets": {
            "brak":   ("trimf",  (0, 0, 1)),
            "kilka":  ("trimf",  (0, 1.5, 3)),
            "wiele":  ("trapmf", (2, 3, 5, 5)),
        },
    },
}

# Wersja v1 (pierwsza) - rowny podzial zakresu lead_time, bez wiedzy o rozkladzie danych.
# Zachowana do porownania v1 vs v2 (strojenie) w validate.py i plots.py.
VARIABLES_V1 = {
    "lead_time": {
        "range": (0, 365), "unit": "dni",
        "sets": {
            "krotki":  ("trapmf", (0, 0, 60, 150)),
            "sredni":  ("trimf",  (60, 180, 300)),
            "dlugi":   ("trapmf", (240, 330, 365, 365)),
        },
    },
    "previous_cancellations": VARIABLES_V2["previous_cancellations"],
    "total_of_special_requests": VARIABLES_V2["total_of_special_requests"],
}

OUTPUT = {
    "name": "cancel_risk", "range": (0, 100), "unit": "%",
    "sets": {
        "niskie":         ("trapmf", (0, 0, 15, 35)),
        "srednie":        ("trimf",  (20, 40, 60)),
        "wysokie":        ("trimf",  (45, 65, 85)),
        "bardzo_wysokie": ("trapmf", (70, 85, 100, 100)),
    },
}

INPUT_NAMES = ["lead_time", "previous_cancellations", "total_of_special_requests"]

# ---------------------------------------------------------------- baza regul (27 regul, pelna tablica)
# Wiedza ekspercka (revenue management) + zaleznosci z danych:
#  - dlugi lead_time -> wieksze ryzyko (gosc ma czas zmienic plany),
#  - historia anulowan -> silny sygnal ryzyka (zbiory: brak / pojedyncze / wiele),
#  - specjalne zyczenia -> zaangazowanie goscia -> mniejsze ryzyko.
# Konstrukcja: punkty L(krotki=0, sredni=1, dlugi=2) + P(brak=0, kilka=2, wiele=3) + R(brak=0, kilka=-1, wiele=-2)
#  wynik <=0 -> niskie, 1 -> srednie, 2 -> wysokie, >=3 -> bardzo_wysokie  (tablica przejrzana recznie)
_L = {"krotki": 0, "sredni": 1, "dlugi": 2}
_P = {"brak": 0, "pojedyncze": 2, "wiele": 3}
_R = {"brak": 0, "kilka": -1, "wiele": -2}
_OUT = {0: "niskie", 1: "srednie", 2: "wysokie", 3: "bardzo_wysokie"}

def _build_rules():
    rules = []
    for l in _L:
        for p in _P:
            for r in _R:
                s = int(np.clip(_L[l] + _P[p] + _R[r], 0, 3))
                rules.append(((l, p, r), _OUT[s]))
    return rules

# Korekty eksperckie po przegladzie tablicy (punktacja byla zbyt "optymistyczna"):
#  - krotki lead + historia anulowan + wiele zyczen: historia anulowan nie moze dac ryzyka niskiego
#  - dlugi lead + brak historii + wiele zyczen: dlugi horyzont nadal utrzymuje ryzyko co najmniej srednie
_OVERRIDES = {("krotki", "pojedyncze", "wiele"): "srednie",
              ("dlugi", "brak", "wiele"): "srednie"}

def _apply_overrides(rules):
    return [(a, _OVERRIDES.get(a, o)) for a, o in rules]

RULES = _apply_overrides(_build_rules())

def rules_as_text(rules=RULES):
    out = []
    for i, ((l, p, r), o) in enumerate(rules, 1):
        out.append(f"R{i:02d}: IF lead_time IS {l} AND previous_cancellations IS {p} "
                   f"AND special_requests IS {r} THEN cancel_risk IS {o}")
    return out

# ---------------------------------------------------------------- wnioskowanie Mamdani (wektorowe)
class MamdaniFIS:
    def __init__(self, variables=VARIABLES_V2, output=OUTPUT, rules=RULES, n_points=201):
        self.vars = variables
        self.out = output
        self.rules = rules
        self.y = np.linspace(*output["range"], n_points)
        self.out_mf = {k: MF_FUN[t](self.y, p) for k, (t, p) in output["sets"].items()}

    def fuzzify(self, name, x):
        v = self.vars[name]
        x = np.clip(np.asarray(x, dtype=float), *v["range"])
        return {k: MF_FUN[t](x, p) for k, (t, p) in v["sets"].items()}

    def evaluate(self, lead_time, prev_cancel, special_req, return_details=False):
        lt = np.atleast_1d(np.asarray(lead_time, dtype=float))
        pc = np.atleast_1d(np.asarray(prev_cancel, dtype=float))
        sr = np.atleast_1d(np.asarray(special_req, dtype=float))
        lt, pc, sr = np.broadcast_arrays(lt, pc, sr)
        shape = lt.shape
        lt, pc, sr = lt.ravel(), pc.ravel(), sr.ravel()
        mu = [self.fuzzify("lead_time", lt),
              self.fuzzify("previous_cancellations", pc),
              self.fuzzify("total_of_special_requests", sr)]
        agg = np.zeros((lt.size, self.y.size))
        strengths = np.zeros((lt.size, len(self.rules)))
        for i, ((l, p, r), o) in enumerate(self.rules):
            w = np.minimum(np.minimum(mu[0][l], mu[1][p]), mu[2][r])          # AND = min
            strengths[:, i] = w
            clipped = np.minimum(w[:, None], self.out_mf[o][None, :])          # implikacja = min
            agg = np.maximum(agg, clipped)                                     # agregacja = max
        num = (agg * self.y[None, :]).sum(axis=1)
        den = agg.sum(axis=1)
        crisp = np.where(den > 0, num / np.where(den > 0, den, 1), 50.0)        # centroid
        crisp = crisp.reshape(shape)
        if return_details:
            return crisp, strengths, agg
        return crisp

    def evaluate_batch(self, lead_time, prev_cancel, special_req, chunk=5000):
        lt, pc, sr = (np.asarray(a, dtype=float) for a in (lead_time, prev_cancel, special_req))
        out = np.empty(lt.size)
        for s in range(0, lt.size, chunk):
            out[s:s+chunk] = self.evaluate(lt[s:s+chunk], pc[s:s+chunk], sr[s:s+chunk])
        return out

# ---------------------------------------------------------------- decyzja dla recepcji / revenue managera
DECISIONS = [
    (30,  "NISKIE",        "Standardowe potwierdzenie rezerwacji"),
    (50,  "UMIARKOWANE",   "Automatyczne przypomnienie e-mail 14 dni przed przyjazdem"),
    (70,  "WYSOKIE",       "Prosba o przedplate / czesciowy depozyt, kontakt z gosciem"),
    (101, "BARDZO WYSOKIE","Wymagany depozyt; pokoj uwzgledniany w puli overbookingu"),
]

def decision(risk):
    for thr, label, action in DECISIONS:
        if risk < thr:
            return label, action
    return DECISIONS[-1][1], DECISIONS[-1][2]
