"""1-bosqich. Datasetni yuklab olish, o'qish va dastlabki tahlil.

UCI Adult (Census Income): 1994-yil AQSh aholi ro'yxatidan olingan 48 842 kishi haqida
yosh, ma'lumoti, kasbi, oilaviy holati, irqi, jinsi, daromadi kabi shaxsiy ma'lumotlar.
Ishga tushirish (Kod papkasidan):  python 1_dataset/dataset_tahlil.py
"""
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from config import ADULT_URL, COLUMNS, NUMERIC, PICTURES, PURPLE, RAW, RESULTS, TEAL

OUT = PICTURES / "1_Dataset"
sns.set_theme(style="whitegrid")


def download():
    files = [RAW / "adult.data", RAW / "adult.test"]
    if all(f.exists() for f in files):
        return files
    print("Yuklanmoqda:", ADULT_URL)
    data = urllib.request.urlopen(ADULT_URL, timeout=60).read()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for f in files:
            f.write_bytes(z.read(f.name))
    return files


def save(name):
    plt.tight_layout()
    plt.savefig(OUT / name, dpi=130)
    plt.close()


def main():
    train_file, test_file = download()
    a = pd.read_csv(train_file, header=None, names=COLUMNS, skipinitialspace=True)
    b = pd.read_csv(test_file, header=None, names=COLUMNS, skipinitialspace=True, skiprows=1)
    df = pd.concat([a, b], ignore_index=True)
    df.to_csv(RAW / "adult_full.csv", index=False)

    print("=== Umumiy ma'lumot ===")
    print("Qatorlar (kishilar):", len(df), " Ustunlar:", df.shape[1])
    print("Fayl hajmi: %.1f MB" % ((train_file.stat().st_size + test_file.stat().st_size) / 1024 ** 2))
    missing = (df == "?").sum()
    print("\n=== Bo'sh qiymatlar ('?' bilan yozilgan) ===")
    print(missing[missing > 0].to_string())
    print("'?' bor qatorlar:", int((df == "?").any(axis=1).sum()))
    print("To'liq takrorlangan qatorlar:", int(df.duplicated().sum()))
    print("Daromad yozuvlari:", df["income"].value_counts().to_dict())
    print("\n=== Sonli ustunlar ===")
    print(df[NUMERIC].describe().round(1).to_string())

    info = {"rows": int(len(df)), "columns": int(df.shape[1]),
            "missing": {k: int(v) for k, v in missing[missing > 0].items()},
            "rows_with_missing": int((df == "?").any(axis=1).sum()), "duplicates": int(df.duplicated().sum())}
    with open(RESULTS / "dataset_info.json", "w") as f:
        json.dump(info, f, indent=2)

    sample = df[["age", "workclass", "education", "marital_status", "occupation", "race", "sex", "hours_per_week", "income"]].head(8)
    fig, ax = plt.subplots(figsize=(14, 3.2))
    ax.axis("off")
    t = ax.table(cellText=sample.values, colLabels=sample.columns, loc="center", cellLoc="center")
    t.auto_set_font_size(False); t.set_fontsize(9); t.scale(1, 1.5)
    for (r, _), c in t.get_celld().items():
        if r == 0:
            c.set_facecolor(PURPLE); c.set_text_props(color="white", weight="bold")
    ax.set_title("Datasetning dastlabki 8 qatori (shaxsiy ma'lumotlar)")
    save("01_dataset_head.png")

    fig, ax = plt.subplots(1, 2, figsize=(12, 4.3))
    sns.histplot(df["age"], bins=40, color=PURPLE, ax=ax[0]); ax[0].set_title("Yosh taqsimoti")
    sns.histplot(df["hours_per_week"], bins=40, color=TEAL, ax=ax[1]); ax[1].set_title("Haftalik ish soatlari")
    save("02_sonli_taqsimot.png")

    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
    df["education"].value_counts().head(10).plot.barh(color=PURPLE, ax=ax[0]); ax[0].set_title("Ma'lumoti (10 ta eng ko'p)")
    df["occupation"].value_counts().head(10).plot.barh(color=TEAL, ax=ax[1]); ax[1].set_title("Kasbi (10 ta eng ko'p)")
    save("03_toifali_taqsimot.png")

    plt.figure(figsize=(6.5, 5))
    sns.heatmap(df[NUMERIC].corr(), annot=True, fmt=".2f", cmap="Purples", square=True)
    plt.title("Sonli belgilar korrelyatsiyasi")
    save("04_korrelyatsiya.png")
    print("\nGrafiklar saqlandi:", OUT)


if __name__ == "__main__":
    main()
