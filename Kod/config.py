"""Loyiha uchun umumiy sozlamalar."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
MODELS = ROOT / "models"
PICTURES = ROOT.parent / "Visual" / "Rasmlar"

# ochiq manba: UCI Adult (Census Income) - shaxsiy ma'lumotlarga o'xshash jadval
ADULT_URL = "https://archive.ics.uci.edu/static/public/2/adult.zip"
COLUMNS = ["age", "workclass", "fnlwgt", "education", "education_num", "marital_status", "occupation",
           "relationship", "race", "sex", "capital_gain", "capital_loss", "hours_per_week", "native_country", "income"]
NUMERIC = ["age", "education_num", "capital_gain", "capital_loss", "hours_per_week"]
CATEGORICAL = ["workclass", "education", "marital_status", "occupation", "relationship", "race", "sex",
               "native_country", "income"]
TARGET = "income"
SEED = 42
TEST_SIZE = 0.2

PURPLE = "#5e35b1"
TEAL = "#00897b"
CORAL = "#ef5350"
GOLD = "#ffb300"
MODEL_COLORS = {"Real": "#455a64", "GaussianCopula": "#7e57c2", "CTGAN": "#26a69a", "TVAE": "#ffa726", "DP-Marginal": "#ef5350"}

for folder in (RAW, PROCESSED, RESULTS, MODELS):
    folder.mkdir(parents=True, exist_ok=True)
