"""Veb-ilova uchun namuna jadvallarni tayyorlash (UCI ochiq ma'lumotlari, CC BY 4.0).
Har bir jadvalga avtomatik tozalashni ko'rsatish uchun shaxsiy raqam (ID) ustuni qo'shiladi yoki asl ID saqlanadi.
Natija: Visual/Demo_jadvallar/*.csv
Ishga tushirish (Kod papkasidan): python 1_dataset/demo_jadvallar.py
"""
import io
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[2] / "Visual" / "Demo_jadvallar"
OUT.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(7)


def zip_file(url, member):
    """UCI arxivini yuklab, ichidagi (kerak bo'lsa ichma-ich arxivdagi) faylni o'qiydi."""
    data = urllib.request.urlopen(url, timeout=120).read()
    z = zipfile.ZipFile(io.BytesIO(data))
    for name in z.namelist():
        if name.endswith(member):
            return z.read(name)
        if name.endswith(".zip"):
            inner = zipfile.ZipFile(io.BytesIO(z.read(name)))
            for n in inner.namelist():
                if n.endswith(member):
                    return inner.read(n)
    raise FileNotFoundError(member)


def bank():
    df = pd.read_csv(io.BytesIO(zip_file("https://archive.ics.uci.edu/static/public/222/bank+marketing.zip", "bank-full.csv")), sep=";")
    df = df.sample(3000, random_state=7).reset_index(drop=True)
    df.insert(0, "mijoz_id", RNG.choice(np.arange(100000, 999999), len(df), replace=False))
    return df.rename(columns={"y": "omonat_ochdi"})


def diabetes():
    df = pd.read_csv(io.BytesIO(zip_file("https://archive.ics.uci.edu/static/public/296/diabetes+130-us+hospitals+for+years+1999-2008.zip", "diabetic_data.csv")))
    cols = ["encounter_id", "patient_nbr", "race", "gender", "age", "admission_type_id", "time_in_hospital", "num_lab_procedures",
            "num_procedures", "num_medications", "number_outpatient", "number_emergency", "number_inpatient", "diag_1",
            "number_diagnoses", "A1Cresult", "insulin", "change", "diabetesMed", "readmitted"]
    return df[cols].sample(3000, random_state=7).reset_index(drop=True)


def students():
    df = pd.read_csv(io.BytesIO(zip_file("https://archive.ics.uci.edu/static/public/320/student+performance.zip", "student-por.csv")), sep=";")
    df.insert(0, "talaba_id", np.arange(1, len(df) + 1))
    return df


for name, fn in [("bank_mijozlari_namuna.csv", bank), ("bemorlar_diabet_namuna.csv", diabetes), ("talabalar_baholari.csv", students)]:
    df = fn()
    df.to_csv(OUT / name, index=False)
    print(f"{name}: {df.shape[0]} qator, {df.shape[1]} ustun")
