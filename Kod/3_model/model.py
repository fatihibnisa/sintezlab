"""3-bosqich. Generativ modellarni o'qitish, sintetik ma'lumot yaratish va uni baholash.

Ishga tushirish (Kod papkasidan):  python 3_model/model.py   (~15-25 daqiqa, CPU)
Natija: data/processed/synthetic_<model>.csv, models/*.pt, results/metrics.json, Visual/Rasmlar/3_Model/*.png
"""
import json
import sys
import time
import warnings
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore")

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from config import CATEGORICAL, MODEL_COLORS, MODELS, NUMERIC, PICTURES, PROCESSED, RESULTS, TARGET
from evaluate import column_similarity, correlation_similarity, privacy, utility
from generators import CTGAN, TVAE, DPMarginal, GaussianCopula

OUT = PICTURES / "3_Model"
sns.set_theme(style="whitegrid")
FAST = "--tez" in sys.argv          # tez sinov rejimi


def main():
    train = pd.read_csv(PROCESSED / "train.csv")
    holdout = pd.read_csv(PROCESSED / "holdout.csv")
    print(f"O'qitish: {train.shape}, holdout: {holdout.shape}")
    gens = [GaussianCopula(), CTGAN(epochs=3 if FAST else 60), TVAE(epochs=3 if FAST else 80), DPMarginal(epsilon=1.0)]
    # --faqat DP-Marginal : faqat ko'rsatilgan modellar qayta o'qitiladi, qolganlari saqlangan fayldan olinadi
    only = sys.argv[sys.argv.index("--faqat") + 1].split(",") if "--faqat" in sys.argv else None
    old = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8")) if only else {}
    old_hist = json.loads((RESULTS / "histories.json").read_text()) if only else {}

    synth, report, histories = {}, {}, {}
    base = utility(train, holdout, TARGET, CATEGORICAL, ">50K")
    report["Real"] = {"utility": base}
    print(f"Haqiqiy ma'lumotda o'qitilgan model (TRTR): ROC-AUC {base['roc_auc']:.3f}")
    for g in gens:
        if only and g.name not in only:
            print(f"{g.name}: saqlangan sintetik ma'lumot ishlatiladi")
            s, sec = pd.read_csv(PROCESSED / f"synthetic_{g.name}.csv"), old[g.name]["seconds"]
            if g.name in old_hist:
                histories[g.name] = old_hist[g.name]
        else:
            t = time.time()
            print(f"{g.name} o'qitilmoqda...")
            g.fit(train, NUMERIC, CATEGORICAL)
            s = g.sample(len(train), seed=1)
            sec = round(time.time() - t, 1)
            s.to_csv(PROCESSED / f"synthetic_{g.name}.csv", index=False)
            joblib.dump(g, MODELS / f"{g.name}.joblib")
            if hasattr(g, "history"):
                histories[g.name] = g.history
        cols = column_similarity(train, s, NUMERIC, CATEGORICAL)
        corr, _, _ = correlation_similarity(train, s, NUMERIC, CATEGORICAL)
        util = utility(s, holdout, TARGET, CATEGORICAL, ">50K")
        priv = privacy(train, holdout, s, NUMERIC, CATEGORICAL)
        synth[g.name] = s
        report[g.name] = {"seconds": sec, "column_similarity": float(np.mean(list(cols.values()))), "per_column": cols,
                          "correlation_similarity": float(corr), "utility": util,
                          "privacy": {k: v for k, v in priv.items() if not k.startswith("dcr_s") and k != "dcr_holdout"}}
        report[g.name]["_dcr"] = (priv["dcr_synth"], priv["dcr_holdout"])
        print(f"  {g.name}: ustun o'xshashligi {report[g.name]['column_similarity']:.3f}, korrelyatsiya {corr:.3f}, "
              f"TSTR ROC-AUC {util['roc_auc']:.3f}, DCR nisbati {priv['dcr_ratio']:.2f}, aniq nusxa {priv['exact_copies']:.2%}, {sec} s")

    dcr = {k: v.pop("_dcr") for k, v in report.items() if "_dcr" in v}
    with open(RESULTS / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    with open(RESULTS / "histories.json", "w") as f:
        json.dump(histories, f)
    plots(train, synth, report, dcr, histories)
    print("Tayyor.")


def plots(train, synth, report, dcr, histories):
    names = list(synth)
    summary = pd.DataFrame({
        "Ustunlar o'xshashligi": [report[n]["column_similarity"] for n in names],
        "Korrelyatsiya o'xshashligi": [report[n]["correlation_similarity"] for n in names],
        "Foydalilik (TSTR AUC / real AUC)": [report[n]["utility"]["roc_auc"] / report["Real"]["utility"]["roc_auc"] for n in names],
    }, index=names)
    summary.plot.bar(figsize=(10, 4.6), rot=0, color=["#7e57c2", "#26a69a", "#ffa726"])
    plt.ylim(0, 1.05); plt.title("Sintetik ma'lumot sifati (1 ga yaqin - yaxshi)"); plt.legend(loc="lower right")
    plt.tight_layout(); plt.savefig(OUT / "01_sifat_taqqoslovi.png", dpi=130); plt.close()

    fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
    for n in ["Real"] + names:
        d = train if n == "Real" else synth[n]
        sns.kdeplot(d["age"], ax=ax[0], label=n, color=MODEL_COLORS[n], lw=2.2 if n == "Real" else 1.4)
    ax[0].set_title("Yosh taqsimoti: haqiqiy va sintetik"); ax[0].legend()
    top = train["education"].value_counts().head(8).index
    share = pd.DataFrame({n: (train if n == "Real" else synth[n])["education"].value_counts(normalize=True).reindex(top).fillna(0) for n in ["Real"] + names})
    share.plot.bar(ax=ax[1], color=[MODEL_COLORS[n] for n in share.columns], rot=30)
    ax[1].set_title("Ma'lumoti ustuni: ulushlar")
    plt.tight_layout(); plt.savefig(OUT / "02_taqsimotlar.png", dpi=130); plt.close()

    fig, ax = plt.subplots(1, len(names) + 1, figsize=(4.2 * (len(names) + 1), 4))
    _, a, _ = correlation_similarity(train, train, NUMERIC, CATEGORICAL)
    sns.heatmap(a, ax=ax[0], cmap="RdBu_r", vmin=-1, vmax=1, cbar=False, xticklabels=False, yticklabels=False); ax[0].set_title("Haqiqiy")
    for i, n in enumerate(names, 1):
        _, _, b = correlation_similarity(train, synth[n], NUMERIC, CATEGORICAL)
        sns.heatmap(b, ax=ax[i], cmap="RdBu_r", vmin=-1, vmax=1, cbar=False, xticklabels=False, yticklabels=False); ax[i].set_title(n)
    plt.suptitle("Ustunlar orasidagi bog'liqlik matritsalari"); plt.tight_layout()
    plt.savefig(OUT / "03_korrelyatsiya_matritsalari.png", dpi=130); plt.close()

    plt.figure(figsize=(9, 4.5))
    vals = [report["Real"]["utility"]["roc_auc"]] + [report[n]["utility"]["roc_auc"] for n in names]
    plt.bar(["Real (TRTR)"] + names, vals, color=[MODEL_COLORS["Real"]] + [MODEL_COLORS[n] for n in names])
    for i, v in enumerate(vals):
        plt.text(i, v + 0.01, f"{v:.3f}", ha="center")
    plt.ylim(0.4, 1); plt.title("Foydalilik: sintetikda o'qitilgan model haqiqiy holdout'da (ROC-AUC)")
    plt.tight_layout(); plt.savefig(OUT / "04_foydalilik.png", dpi=130); plt.close()

    fig, ax = plt.subplots(1, len(names), figsize=(4.2 * len(names), 3.8), sharey=True)
    for i, n in enumerate(names):
        s, h = dcr[n]
        ax[i].hist(h, bins=40, alpha=.5, color="#90a4ae", label="holdout→train", density=True)
        ax[i].hist(s, bins=40, alpha=.6, color=MODEL_COLORS[n], label="sintetik→train", density=True)
        ax[i].set_title(f"{n}: DCR"); ax[i].legend(fontsize=8)
    plt.tight_layout(); plt.savefig(OUT / "05_maxfiylik_dcr.png", dpi=130); plt.close()

    if histories:
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
        if "CTGAN" in histories:
            h = pd.DataFrame(histories["CTGAN"]); ax[0].plot(h.epoch, h.G, label="Generator"); ax[0].plot(h.epoch, h.D, label="Diskriminator")
            ax[0].set_title("CTGAN o'qitish jarayoni"); ax[0].legend()
        if "TVAE" in histories:
            h = pd.DataFrame(histories["TVAE"]); ax[1].plot(h.epoch, h["loss"], color="#ffa726"); ax[1].set_title("TVAE yo'qotish funksiyasi")
        plt.tight_layout(); plt.savefig(OUT / "06_oqitish_jarayoni.png", dpi=130); plt.close()


if __name__ == "__main__":
    main()
