"""SintezLab - maxfiylikni saqlovchi sintetik ma'lumotlar veb-ilovasi (FastAPI).
Foydalanuvchi jadval (CSV) yuklaydi -> tizim uni avtomatik tozalaydi -> tanlangan generativ model bilan
sintetik nusxa yaratadi -> o'xshashlik, foydalilik va maxfiylik hisobotini beradi.
Ishga tushirish: run_site.bat  (yoki: uvicorn app:app --port 8003)
"""
import io
import json
import re
import sys
import threading
import time
import uuid
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "3_model"))
sys.path.append(str(ROOT / "5_avtomat"))
import avtomat  # noqa: E402
from evaluate import column_similarity, correlation_similarity, one_hot, privacy, utility  # noqa: E402
from lightgbm import LGBMClassifier, LGBMRegressor  # noqa: E402
from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, r2_score  # noqa: E402
from generators import CTGAN, TVAE, DPMarginal, GaussianCopula  # noqa: E402

RES = ROOT / "results"
OUTDIR = RES / "yaratilgan"
OUTDIR.mkdir(parents=True, exist_ok=True)
DEMO = ROOT.parent / "Visual" / "Demo_jadvallar"
LOCK = threading.Lock()
app = FastAPI(title="SintezLab")


def read_json(name):
    p = RES / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


@app.get("/api/summary")
def summary():
    return {"metrics": read_json("metrics.json"), "dataset": read_json("dataset_info.json"),
            "cleaning": read_json("cleaning_info.json"),
            "demo": [p.name for p in sorted(DEMO.glob("*.csv"))] if DEMO.exists() else []}


# ---------------- avtomatik tozalash ----------------
def auto_clean(df, types=None):
    types = types or {}
    rep = {"qatorlar": int(len(df)), "ustunlar": int(df.shape[1])}
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    df = df.replace(["?", "", " ", "NA", "N/A", "null"], np.nan)
    empty = [c for c in df.columns if df[c].isna().all()]
    df = df.drop(columns=empty)
    # identifikatorlar (har qatorda noyob qiymat) - to'g'ridan-to'g'ri shaxsni aniqlaydi, olib tashlanadi
    # sonli o'lchovlar (masalan, to'lov summasi) ham noyob bo'lishi mumkin, shuning uchun ular saqlanadi
    def is_id(c):
        if df[c].nunique() <= 0.95 * len(df):
            return False
        conv = pd.to_numeric(df[c], errors="coerce")
        if conv.notna().mean() <= 0.95:
            return True                      # noyob matn: ism, telefon, pasport, mijoz kodi
        if (conv.dropna() % 1 != 0).any():
            return False                     # kasr sonlar - o'lchov (summa, vazn)
        # noyob butun sonlar: nomi ID ga o'xshasa yoki qiymatlar ketma-ket raqamlash bo'lsa - identifikator
        name = str(c).lower()
        if name.endswith("id") or re.search(r"(^|[_\s-])(raqam|nomer|nbr|number|code|kod|phone|tel|telefon|passport|pinfl|inn)($|[_\s-])", name):
            return True
        return conv.max() - conv.min() + 1 <= 2 * len(df)
    ids = [c for c in df.columns if is_id(c)]
    df = df.drop(columns=ids)
    numeric, categorical = [], []
    for c in df.columns:
        conv = pd.to_numeric(df[c], errors="coerce")
        auto_num = conv.notna().mean() > 0.95 and conv.nunique() > 15
        # foydalanuvchi turini o'zi belgilagan bo'lsa (masalan, kod ko'rinishidagi sonlar toifali) - shu ishlatiladi
        if types.get(c, "sonli" if auto_num else "toifali") == "sonli" and conv.notna().mean() > 0.5:
            df[c] = conv; numeric.append(c)
        else:
            # yozuvdagi farqlarni birxillashtirish: ">50K." va ">50K" bitta qiymat
            df[c] = df[c].astype(str).str.strip().str.rstrip(".").replace("nan", np.nan); categorical.append(c)
    rep["nan"] = int(df.isna().sum().sum())
    for c in numeric:
        df[c] = df[c].fillna(df[c].median())
    for c in categorical:
        df[c] = df[c].fillna("Unknown")
        rare = df[c].value_counts()[lambda s: s < 5].index      # juda kam uchraydigan qiymat shaxsni oshkor qilishi mumkin
        if len(rare):
            df.loc[df[c].isin(rare), c] = "Other"
    dups = int(df.duplicated().sum())
    rep.update({"olib_tashlangan_id": ids, "bosh_ustunlar": empty, "takrorlar": dups,
                "sonli": numeric, "toifali": categorical})
    return df.reset_index(drop=True), rep


def make_model(name, epsilon, n):
    # kichik jadvalda bitta epoxa kam qadamdan iborat - epoxalar soni jadval hajmiga moslanadi
    if name == "CTGAN":
        return CTGAN(epochs=int(np.clip(300000 / n, 20, 150)), log=lambda *_: None)
    if name == "TVAE":
        return TVAE(epochs=int(np.clip(200000 / n, 40, 150)), log=lambda *_: None)
    if name == "DP-Marginal":
        return DPMarginal(epsilon=epsilon)
    return GaussianCopula()


def profile(real, synth, numeric, categorical):
    """Har bir ustun uchun haqiqiy va sintetik taqsimotlar (grafik uchun ixcham ko'rinishda)."""
    out = {}
    for c in numeric:
        edges = np.unique(np.quantile(real[c], np.linspace(0, 1, 21)))
        if len(edges) < 3:
            edges = np.linspace(real[c].min(), real[c].max() + 1, 11)
        r, _ = np.histogram(real[c], bins=edges); s, _ = np.histogram(np.clip(synth[c], edges[0], edges[-1]), bins=edges)
        out[c] = {"turi": "sonli", "labels": [f"{edges[i]:.0f}" for i in range(len(edges) - 1)],
                  "real": (r / r.sum()).round(4).tolist(), "synth": (s / max(s.sum(), 1)).round(4).tolist()}
    for c in categorical:
        top = real[c].value_counts(normalize=True).head(12)
        sv = synth[c].astype(str).value_counts(normalize=True).reindex(top.index).fillna(0)
        out[c] = {"turi": "toifali", "labels": top.index.astype(str).tolist(), "real": top.round(4).tolist(), "synth": sv.round(4).tolist()}
    return out


def target_kind(df, target, numeric):
    if target in numeric:
        return "regressiya"
    k = df[target].nunique()
    return "binar" if k == 2 else "ko'p sinfli" if 2 < k <= 20 else None


def utility_any(train_df, holdout, target, numeric, categorical, kind):
    """Foydalilik (TSTR) har xil maqsad turi uchun: binar - ROC-AUC, ko'p sinfli - aniqlik, sonli - R²."""
    if kind == "binar":
        pos = holdout[target].astype(str).value_counts().index[-1]
        r = utility(train_df, holdout, target, categorical, pos)
        return {"asosiy": r["roc_auc"], "roc_auc": r["roc_auc"], "aniqlik": r["accuracy"]}
    feats = [c for c in holdout.columns if c != target]
    cat = [c for c in categorical if c != target]
    cols = pd.get_dummies(holdout[feats].astype({c: str for c in cat}), columns=cat).columns
    Xtr, Xte = one_hot(train_df[feats], cols, cat), one_hot(holdout[feats], cols, cat)
    Xtr.columns = Xte.columns = [f"f{i}" for i in range(Xtr.shape[1])]
    if kind == "regressiya":
        ytr, yte = train_df[target].astype(float), holdout[target].astype(float)
        p = LGBMRegressor(n_estimators=300, learning_rate=0.05, random_state=42, verbose=-1).fit(Xtr, ytr).predict(Xte)
        return {"asosiy": float(r2_score(yte, p)), "r2": float(r2_score(yte, p)), "mae": float(mean_absolute_error(yte, p))}
    ytr, yte = train_df[target].astype(str), holdout[target].astype(str)
    if ytr.nunique() < 2:
        p = np.full(len(yte), ytr.iloc[0])
    else:
        p = LGBMClassifier(n_estimators=300, learning_rate=0.05, random_state=42, verbose=-1).fit(Xtr, ytr).predict(Xte)
    return {"asosiy": float(accuracy_score(yte, p)), "aniqlik": float(accuracy_score(yte, p)), "f1": float(f1_score(yte, p, average="macro"))}


def select_columns(raw, keep, rename):
    """Foydalanuvchi tanlagan ustunlarni qoldiradi va ularga yangi nom beradi."""
    raw.columns = [str(c).strip() for c in raw.columns]
    if keep:
        raw = raw[[c for c in raw.columns if c in keep]]
    if rename:
        raw = raw.rename(columns={k: v.strip() for k, v in rename.items() if v and v.strip()})
        if raw.columns.duplicated().any():
            raise ValueError("Ustunlarning yangi nomlari takrorlanmasligi kerak")
    return raw


def generate(raw, name, model_name, rows, epsilon, target, auto=False, keep=None, rename=None, types=None):
    t0 = time.time()
    raw = select_columns(raw, keep, rename)
    new = lambda c: rename[c].strip() if rename and rename.get(c, "").strip() else c
    target = new(target) if target else target
    df, rep = auto_clean(raw, {new(k): v for k, v in (types or {}).items()})
    if len(df) < 50 or df.shape[1] < 2:
        raise ValueError("Jadvalda kamida 50 qator va 2 ta ustun bo'lishi kerak")
    if len(df) > 20000:
        df = df.sample(20000, random_state=0).reset_index(drop=True); rep["namuna"] = 20000
    numeric, categorical = rep["sonli"], rep["toifali"]
    rng = np.random.default_rng(0)
    mask = rng.random(len(df)) < 0.8
    train, holdout = df[mask].reset_index(drop=True), df[~mask].reset_index(drop=True)
    model = make_model(model_name, epsilon, len(train)).fit(train, numeric, categorical)
    synth = model.sample(int(min(rows, 50000)) if rows > 0 else len(df), seed=1)   # qatorlar soni foydalanuvchi tanlovi bo'yicha
    cols = column_similarity(train, synth, numeric, categorical)
    corr, a, b = correlation_similarity(train, synth, numeric, categorical)
    priv = privacy(train, holdout, synth, numeric, categorical, n=1500)
    result = {"id": uuid.uuid4().hex[:10], "fayl": name, "model": model_name, "epsilon": epsilon if model_name == "DP-Marginal" else None,
              "tozalash": rep, "qatorlar": int(len(synth)), "soniya": round(time.time() - t0, 1),
              "ustun_oxshashligi": float(np.mean(list(cols.values()))), "har_ustun": {k: round(float(v), 4) for k, v in cols.items()},
              "korrelyatsiya_oxshashligi": float(corr),
              "korrelyatsiya": {"ustunlar": list(a.columns), "real": a.round(3).values.tolist(), "synth": b.round(3).values.tolist()},
              "maxfiylik": {k: v for k, v in priv.items() if k not in ("dcr_synth", "dcr_holdout")},
              "dcr": {"synth": np.round(priv["dcr_synth"][:1500], 4).tolist(), "holdout": np.round(priv["dcr_holdout"][:1500], 4).tolist()},
              "taqsimot": profile(train, synth, numeric, categorical),
              "namuna_real": train.head(6).astype(str).to_dict("records"), "namuna_synth": synth.head(6).astype(str).to_dict("records")}
    if auto and not target:                 # avtomatik rejimda maqsad ustuni nomidan taxmin qilinadi
        target = next((c for c in df.columns if re.search(r"income|churn|target|class|label", c, re.I) and df[c].nunique() == 2), "")
    result.update(avtomatik=auto, vaqt=time.strftime("%Y-%m-%d %H:%M:%S"),
                  ustun_nomlari={k: v for k, v in (rename or {}).items() if v and v.strip() and v.strip() != k})
    kind = target_kind(df, target, numeric) if target and target in df.columns else None
    if kind:
        metr = {"binar": "ROC-AUC", "ko'p sinfli": "Aniqlik", "regressiya": "R²"}[kind]
        result["foydalilik"] = {"maqsad": target, "turi": kind, "metrika": metr,
                                "real": utility_any(train, holdout, target, numeric, categorical, kind),
                                "synth": utility_any(synth, holdout, target, numeric, categorical, kind)}
    synth.to_csv(OUTDIR / f"{result['id']}.csv", index=False)
    (OUTDIR / f"{result['id']}.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return result


@app.post("/api/generate")
async def api_generate(request: Request, name: str = "jadval.csv", model: str = "GaussianCopula",
                       rows: int = 0, epsilon: float = 1.0, target: str = "", keep: str = "", rename: str = "", types: str = ""):
    body = await request.body()
    try:
        raw = pd.read_csv(io.BytesIO(body), sep=None, engine="python")
        with LOCK:
            return generate(raw, name, model, rows, epsilon, target, keep=_j(keep), rename=_j(rename), types=_j(types))
    except Exception as e:
        return {"xato": str(e)[:300]}


def _j(text):
    return json.loads(text) if text else None


@app.post("/api/demo")
def api_demo(name: str, model: str = "GaussianCopula", rows: int = 0, epsilon: float = 1.0, target: str = "",
             keep: str = "", rename: str = "", types: str = ""):
    try:
        raw = pd.read_csv(DEMO / Path(name).name, sep=None, engine="python")
        with LOCK:
            return generate(raw, name, model, rows, epsilon, target, keep=_j(keep), rename=_j(rename), types=_j(types))
    except Exception as e:
        return {"xato": str(e)[:300]}


# ---------------- 5-bosqich: avtomatik rejim va tarix ----------------
def watcher():
    """Kod/data/yangi/ papkasini har 10 soniyada tekshiradi."""
    while True:
        try:
            with LOCK:
                avtomat.check_inbox(lambda raw, name: generate(raw, name, "GaussianCopula", 0, 1.0, "", auto=True))
        except Exception as e:
            print("Kuzatuvchi xatosi:", e)
        time.sleep(10)


@app.on_event("startup")
def start_watcher():
    threading.Thread(target=watcher, daemon=True).start()


def preview(raw, name):
    """Sintezdan oldin jadval tuzilishi: har bir ustun qanday aniqlangani va tozalashda nima bo'lishi."""
    df, rep = auto_clean(raw)
    cols = []
    for c in raw.columns:
        c2 = str(c).strip()
        col = raw[c].replace(["?", "", " ", "NA", "N/A", "null"], np.nan)
        turi = ("identifikator" if c2 in rep["olib_tashlangan_id"] else "bo'sh" if c2 in rep["bosh_ustunlar"]
                else "sonli" if c2 in rep["sonli"] else "toifali")
        cols.append({"nom": c2, "turi": turi, "bosh": int(col.isna().sum()), "noyob": int(col.nunique()),
                     "namuna": [str(v) for v in col.dropna().unique()[:3]]})
    return {"fayl": name, "qatorlar": int(len(raw)), "ustunlar": cols, "tozalash": rep,
            "ishlanadi": int(min(len(df), 20000)), "katta": len(df) > 20000}


@app.post("/api/preview")
async def api_preview(request: Request, name: str = "jadval.csv"):
    try:
        return preview(pd.read_csv(io.BytesIO(await request.body()), sep=None, engine="python"), name)
    except Exception as e:
        return {"xato": f"Faylni o'qib bo'lmadi: {str(e)[:200]}"}


@app.post("/api/preview_demo")
def api_preview_demo(name: str):
    return preview(pd.read_csv(DEMO / Path(name).name, sep=None, engine="python"), name)


@app.get("/api/report/{rid}")
def report(rid: str):
    p = OUTDIR / f"{Path(rid).name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"xato": "Hisobot topilmadi"}


@app.delete("/api/report/{rid}")
def delete_report(rid: str):
    for ext in (".json", ".csv"):
        (OUTDIR / f"{Path(rid).name}{ext}").unlink(missing_ok=True)
    return {"ok": True}


@app.get("/api/history")
def history(limit: int = 8):
    items = []
    for p in sorted(OUTDIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]:
        d = json.loads(p.read_text(encoding="utf-8"))
        m = d["maxfiylik"]
        items.append({"id": d["id"], "fayl": d["fayl"], "model": d["model"], "qatorlar": d["qatorlar"], "soniya": d["soniya"],
                      "ustun": d["ustun_oxshashligi"], "korr": d["korrelyatsiya_oxshashligi"], "dcr": m["dcr_ratio"],
                      "xavfsiz": m["exact_copies"] <= m["exact_holdout"] * 1.5 + 0.01 and m["dcr_ratio"] >= 0.8,
                      "foydalilik": d["foydalilik"]["synth"].get("asosiy", d["foydalilik"]["synth"].get("roc_auc")) if d.get("foydalilik") else None,
                      "metrika": d["foydalilik"].get("metrika", "ROC-AUC") if d.get("foydalilik") else None,
                      "avtomatik": d.get("avtomatik", False), "vaqt": d.get("vaqt", time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime)))})
    return {"tarix": items, "jami": len(list(OUTDIR.glob("*.json"))), "kutilmoqda": len([p for p in avtomat.INBOX.iterdir() if p.is_file()]),
            "jurnal": avtomat.journal()[:5], "papka": str(avtomat.INBOX)}


@app.get("/api/columns")
def api_columns(name: str):
    raw = pd.read_csv(DEMO / Path(name).name, sep=None, engine="python", nrows=200)
    return {"ustunlar": list(raw.columns)}


@app.get("/api/download/{rid}")
def download(rid: str):
    path = OUTDIR / f"{Path(rid).name}.csv"
    return FileResponse(path, filename=f"sintetik_{rid}.csv", media_type="text/csv")


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
