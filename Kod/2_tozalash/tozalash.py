"""2-bosqich. Ma'lumotlarni tozalash va generativ modellarga tayyorlash.

Qadamlar: "?" -> NaN -> to'ldirish, yozuv farqlarini birlashtirish (">50K." -> ">50K"),
keraksiz ustunni olib tashlash (fnlwgt - so'rov og'irligi, shaxsga oid emas),
takrorlarni olib tashlash, train / holdout ga ajratish.
Holdout qismi generatorlarga ko'rsatilmaydi: u foydalilik (TSTR) va maxfiylik (DCR) baholash uchun.
Ishga tushirish (Kod papkasidan):  python 2_tozalash/tozalash.py
"""
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from config import CATEGORICAL, CORAL, NUMERIC, PICTURES, PROCESSED, PURPLE, RAW, RESULTS, SEED, TARGET, TEAL, TEST_SIZE

OUT = PICTURES / "2_Tozalash"


def main():
    df = pd.read_csv(RAW / "adult_full.csv")
    print("Boshlang'ich o'lcham:", df.shape)
    df = df.replace("?", np.nan)
    nan_before = df.isna().sum()
    print("Bo'sh qiymatlar:", int(nan_before.sum()), nan_before[nan_before > 0].to_dict())

    df[TARGET] = df[TARGET].str.replace(".", "", regex=False)       # test faylida ">50K." deb yozilgan
    # faqat haqiqiy takrorlar (barcha ustunlar, jumladan fnlwgt, bir xil) olib tashlanadi;
    # fnlwgt siz bir xil ko'rinadigan qatorlar - bir xil xususiyatli turli odamlar
    dups = int(df.duplicated().sum())
    df = df.drop_duplicates().reset_index(drop=True)
    df = df.drop(columns=["fnlwgt"])
    # bo'sh toifalar alohida "Unknown" toifasi sifatida saqlanadi (ma'lumot yo'qligi ham axborot)
    for c in ["workclass", "occupation", "native_country"]:
        df[c] = df[c].fillna("Unknown")
    print(f"Takrorlar olib tashlandi: {dups}, qoldi: {len(df)}")

    # juda kam uchraydigan mamlakatlar birlashtiriladi - kam uchraydigan qiymat shaxsni oshkor qilishi mumkin
    counts = df["native_country"].value_counts()
    rare = counts[counts < 50].index
    df.loc[df["native_country"].isin(rare), "native_country"] = "Other"
    print("Kam uchraydigan mamlakatlar 'Other' ga birlashtirildi:", len(rare))

    train, holdout = train_test_split(df, test_size=TEST_SIZE, stratify=df[TARGET], random_state=SEED)
    train.to_csv(PROCESSED / "train.csv", index=False)
    holdout.to_csv(PROCESSED / "holdout.csv", index=False)
    print(f"O'qitish: {len(train)}, holdout: {len(holdout)}")
    print("Daromad >50K ulushi: %.2f%%" % (100 * (df[TARGET] == ">50K").mean()))

    info = {"nan_before": int(nan_before.sum()), "nan_by_col": {k: int(v) for k, v in nan_before[nan_before > 0].items()},
            "duplicates_removed": dups, "rare_countries": int(len(rare)), "rows": int(len(df)),
            "train": int(len(train)), "holdout": int(len(holdout)), "numeric": NUMERIC, "categorical": CATEGORICAL,
            "high_income_share": round(float((df[TARGET] == ">50K").mean()), 4)}
    with open(RESULTS / "cleaning_info.json", "w") as f:
        json.dump(info, f, indent=2)

    nb = nan_before[nan_before > 0]
    pd.DataFrame({"Oldin": nb, "Keyin": 0}).plot.bar(color=[CORAL, TEAL], rot=0, figsize=(7, 4))
    plt.title("Bo'sh qiymatlar: tozalashdan oldin va keyin"); plt.tight_layout()
    plt.savefig(OUT / "01_nan_oldin_keyin.png", dpi=130); plt.close()

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(["O'qitish (generator uchun)", "Holdout (baholash uchun)"], [len(train), len(holdout)], color=[PURPLE, TEAL])
    ax.set_title("Ma'lumotlarni ajratish"); plt.tight_layout()
    plt.savefig(OUT / "02_train_holdout.png", dpi=130); plt.close()


if __name__ == "__main__":
    main()
