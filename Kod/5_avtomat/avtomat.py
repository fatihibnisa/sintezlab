"""5-bosqich. Avtomatik rejim: Kod/data/yangi/ papkasiga tashlangan har bir CSV jadval avtomatik tozalanadi,
Gauss kopulasi bilan sintetik nusxasi yaratiladi va hisoboti saqlanadi. Asl fayl data/yangi/ishlangan/ ga ko'chiriladi.

Server (4_interfeys/app.py) bu papkani har 10 soniyada tekshiradi. Alohida ishlatish ham mumkin:
    python 5_avtomat/avtomat.py      (papkani bir marta tekshiradi)
"""
import json
import shutil
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INBOX = ROOT / "data" / "yangi"
DONE = INBOX / "ishlangan"
LOG = ROOT / "results" / "avtomat_jurnal.json"
for p in (INBOX, DONE):
    p.mkdir(parents=True, exist_ok=True)


def journal():
    return json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else []


def check_inbox(generate):
    """generate(raw_df, fayl_nomi) -> hisobot. Har bir yangi fayl uchun chaqiriladi."""
    files = sorted(p for p in INBOX.iterdir() if p.is_file() and p.suffix.lower() in (".csv", ".txt"))
    for f in files:
        if time.time() - f.stat().st_mtime < 2:        # fayl hali yozilayotgan bo'lishi mumkin
            continue
        entry = {"fayl": f.name, "vaqt": time.strftime("%Y-%m-%d %H:%M:%S")}
        try:
            raw = pd.read_csv(f, sep=None, engine="python")
            r = generate(raw, f.name)
            entry.update(holat="muvaffaqiyatli", id=r["id"], qatorlar=r["qatorlar"])
        except Exception as e:
            entry.update(holat="xato", xato=str(e)[:200])
        shutil.move(str(f), DONE / f"{time.strftime('%Y%m%d_%H%M%S')}_{f.name}")
        LOG.write_text(json.dumps([entry] + journal()[:99], ensure_ascii=False, indent=1), encoding="utf-8")
        print("Avtomatik ishlandi:", entry)


if __name__ == "__main__":
    import sys
    sys.path.append(str(ROOT / "4_interfeys"))
    from app import generate
    check_inbox(lambda raw, name: generate(raw, name, "GaussianCopula", 0, 1.0, "", auto=True))
