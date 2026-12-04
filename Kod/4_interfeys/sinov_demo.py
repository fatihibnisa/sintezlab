"""Veb-ilovani beshta namuna jadval va to'rtta model bilan sinash. Server ishlab turgan bo'lishi kerak (port 8003).
Natija: results/demo_tests.json"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

RES = Path(__file__).resolve().parents[1] / "results"
TESTS = [("aholi_royxati_namuna.csv", "income", ""), ("bank_mijozlari_namuna.csv", "omonat_ochdi", ""),
         ("bemorlar_diabet_namuna.csv", "readmitted", '{"diag_1": "toifali"}'), ("talabalar_baholari.csv", "G3", ""),
         ("telekom_abonentlar_namuna.csv", "Churn", "")]
MODELS = ["GaussianCopula", "CTGAN", "TVAE", "DP-Marginal"]

out = []
for name, target, types in TESTS:
    for model in MODELS:
        q = urllib.parse.urlencode({"name": name, "model": model, "target": target, "types": types})
        d = json.loads(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:8003/api/demo?{q}", method="POST"), timeout=900).read())
        if "xato" in d:
            print(name, model, "xato:", d["xato"]); continue
        fo = d["foydalilik"]
        r = {"fayl": name, "model": model, "qatorlar": d["qatorlar"], "olib_tashlangan": d["tozalash"]["olib_tashlangan_id"],
             "ustun": d["ustun_oxshashligi"], "korr": d["korrelyatsiya_oxshashligi"], "metrika": fo["metrika"],
             "real": fo["real"]["asosiy"], "synth": fo["synth"]["asosiy"],
             "dcr": d["maxfiylik"]["dcr_ratio"], "aniq": d["maxfiylik"]["exact_copies"], "soniya": d["soniya"]}
        out.append(r)
        print(f"{name:30s} {model:15s} ustun {r['ustun']:.3f}  korr {r['korr']:.3f}  {r['metrika']} {r['real']:.3f} -> {r['synth']:.3f}  "
              f"DCR {r['dcr']:.2f}  nusxa {r['aniq']:.2%}  {r['soniya']} s")
(RES / "demo_tests.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
