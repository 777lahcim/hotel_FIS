"""
plots.py - wykresy funkcji przynaleznosci, powierzchnie 3D i trendy 2D -> figures/
  python plots.py
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from src.fis_model import MamdaniFIS, VARIABLES_V1, VARIABLES_V2, OUTPUT, MF_FUN

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures"); os.makedirs(OUT, exist_ok=True)
COLORS = ["#FF000F", "#6764f6", "#4F9A78", "#EEB84A"]
fis = MamdaniFIS()
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})

def plot_var(ax, name, spec, title=None):
    lo, hi = spec["range"]; x = np.linspace(lo, hi, 600)
    for c, (k, (t, p)) in zip(COLORS, spec["sets"].items()):
        ax.plot(x, MF_FUN[t](x, p), color=c, lw=2.5, label=f"{k}")
    ax.set_title(title or name, fontsize=12, fontweight="bold"); ax.set_xlabel(f"{name} [{spec['unit']}]"); ax.set_ylabel("μ(x)")
    ax.set_ylim(0, 1.08); ax.legend(fontsize=9, frameon=False, loc="center right")

def membership_all():
    fig, axs = plt.subplots(2, 2, figsize=(11, 6.4))
    for ax, n in zip(axs.flat[:3], ["lead_time", "previous_cancellations", "total_of_special_requests"]):
        plot_var(ax, n, VARIABLES_V2[n])
    plot_var(axs.flat[3], "cancel_risk", OUTPUT, "cancel_risk (wyjście)")
    fig.tight_layout(); fig.savefig(f"{OUT}/mf_all.png", dpi=160); plt.close(fig)

def lead_v1_v2():
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.4))
    plot_var(axs[0], "lead_time", VARIABLES_V1["lead_time"], "lead_time – v1 (równy podział)")
    plot_var(axs[1], "lead_time", VARIABLES_V2["lead_time"], "lead_time – v2 (wg rozkładu danych)")
    fig.tight_layout(); fig.savefig(f"{OUT}/lead_v1_v2.png", dpi=160); plt.close(fig)

def surface(xname, yname, fixed, fname, title):
    rng = {n: VARIABLES_V2[n]["range"] for n in VARIABLES_V2}
    xs = np.linspace(*rng[xname], 60); ys = np.linspace(*rng[yname], 40)
    X, Y = np.meshgrid(xs, ys)
    args = dict(fixed); args[xname] = X; args[yname] = Y
    Z = fis.evaluate_batch(np.broadcast_to(args["lead_time"], X.shape).ravel(),
                           np.broadcast_to(args["previous_cancellations"], X.shape).ravel(),
                           np.broadcast_to(args["total_of_special_requests"], X.shape).ravel()).reshape(X.shape)
    fig = plt.figure(figsize=(7.5, 5.6)); ax = fig.add_subplot(111, projection="3d")
    s = ax.plot_surface(X, Y, Z, cmap="coolwarm", edgecolor="none", alpha=0.95)
    ax.set_xlabel(xname); ax.set_ylabel(yname); ax.set_zlabel("cancel_risk [%]"); ax.set_zlim(0, 100)
    ax.set_title(title, fontsize=12, fontweight="bold"); ax.view_init(28, -130)
    fig.colorbar(s, shrink=0.6, pad=0.1); fig.tight_layout(); fig.savefig(f"{OUT}/{fname}", dpi=160); plt.close(fig)

def trends_2d():
    lt = np.linspace(0, 365, 200)
    fig, axs = plt.subplots(1, 2, figsize=(11, 4))
    for c, p in zip(COLORS, [0, 1, 3]):
        axs[0].plot(lt, fis.evaluate_batch(lt, np.full_like(lt, p), np.zeros_like(lt)), color=c, lw=2.5, label=f"prev_cancel = {p}")
    axs[0].set_title("Ryzyko vs lead_time (special_req = 0)", fontweight="bold")
    for c, r in zip(COLORS, [0, 1, 2, 3]):
        axs[1].plot(lt, fis.evaluate_batch(lt, np.zeros_like(lt), np.full_like(lt, r)), color=c, lw=2.5, label=f"special_req = {r}")
    axs[1].set_title("Ryzyko vs lead_time (prev_cancel = 0)", fontweight="bold")
    for ax in axs:
        for thr in (30, 50, 70): ax.axhline(thr, color="grey", ls=":", lw=1)
        ax.set_xlabel("lead_time [dni]"); ax.set_ylabel("cancel_risk [%]"); ax.set_ylim(0, 100); ax.legend(frameon=False, fontsize=9)
    fig.tight_layout(); fig.savefig(f"{OUT}/trends_2d.png", dpi=160); plt.close(fig)

def rule_matrix():
    from src.fis_model import RULES
    L = ["krotki", "sredni", "dlugi"]; P = ["brak", "pojedyncze", "wiele"]; R = ["brak", "kilka", "wiele"]
    lvl = {"niskie": 0, "srednie": 1, "wysokie": 2, "bardzo_wysokie": 3}
    short = {"niskie": "N", "srednie": "Ś", "wysokie": "W", "bardzo_wysokie": "BW"}
    d = {a: o for a, o in RULES}
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.3))
    from matplotlib.colors import ListedColormap
    cmap = ListedColormap(["#4F9A78", "#EEB84A", "#ff957e", "#FF000F"])
    for ax, r in zip(axs, R):
        M = np.array([[lvl[d[(l, p, r)]] for p in P] for l in L])
        ax.imshow(M, cmap=cmap, vmin=0, vmax=3)
        for i, l in enumerate(L):
            for j, p in enumerate(P):
                ax.text(j, i, short[d[(l, p, r)]], ha="center", va="center", fontsize=13, fontweight="bold", color="white" if M[i, j] in (0, 3) else "black")
        ax.set_xticks(range(3)); ax.set_xticklabels(P); ax.set_yticks(range(3)); ax.set_yticklabels(L)
        ax.set_xlabel("previous_cancellations"); ax.set_title(f"special_requests = {r}", fontweight="bold")
    axs[0].set_ylabel("lead_time")
    fig.tight_layout(); fig.savefig(f"{OUT}/rule_matrix.png", dpi=160); plt.close(fig)

if __name__ == "__main__":
    membership_all(); lead_v1_v2(); trends_2d(); rule_matrix()
    surface("lead_time", "previous_cancellations", {"total_of_special_requests": 0}, "surface_lead_prev.png", "special_requests = 0")
    surface("lead_time", "total_of_special_requests", {"previous_cancellations": 0}, "surface_lead_req.png", "previous_cancellations = 0")
    print("Zapisano wykresy w", OUT)
