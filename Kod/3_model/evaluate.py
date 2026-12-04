"""Sintetik ma'lumot sifatini baholash: o'xshashlik (fidelity), foydalilik (utility), maxfiylik (privacy)."""
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from scipy import stats
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.neighbors import NearestNeighbors


def column_similarity(real, synth, numeric, categorical):
    """Sonli ustun: 1 - Kolmogorov-Smirnov statistikasi; toifali: 1 - umumiy variatsiya masofasi (TVD)."""
    out = {}
    for c in numeric:
        out[c] = 1 - stats.ks_2samp(real[c], synth[c]).statistic
    for c in categorical:
        p = real[c].astype(str).value_counts(normalize=True)
        q = synth[c].astype(str).value_counts(normalize=True)
        out[c] = 1 - 0.5 * p.subtract(q, fill_value=0).abs().sum()
    return out


def association_matrix(df, real_ref, numeric, categorical):
    """Barcha ustunlar uchun Spearman korrelyatsiyasi (toifalar haqiqiy ma'lumotdagi chastota tartibi bilan kodlanadi)."""
    enc = pd.DataFrame(index=df.index)
    for c in df.columns:
        if c in categorical:
            order = {v: i for i, v in enumerate(real_ref[c].astype(str).value_counts().index)}
            enc[c] = df[c].astype(str).map(order).fillna(len(order))
        else:
            enc[c] = df[c].astype(float)
    return enc.corr(method="spearman").fillna(0)


def correlation_similarity(real, synth, numeric, categorical):
    a = association_matrix(real, real, numeric, categorical)
    b = association_matrix(synth, real, numeric, categorical)
    diff = (a - b).abs().values[np.triu_indices(len(a), 1)]
    return 1 - diff.mean() / 2, a, b


def one_hot(df, cols, categorical):
    return pd.get_dummies(df.astype({c: str for c in categorical}), columns=categorical).reindex(columns=cols, fill_value=0).astype(float)


def utility(train_df, holdout, target, categorical, positive):
    """TSTR: model sintetik (yoki haqiqiy) ma'lumotda o'qitiladi, haqiqiy holdout'da test qilinadi."""
    feats = [c for c in holdout.columns if c != target]
    cat = [c for c in categorical if c != target]
    cols = pd.get_dummies(holdout[feats].astype({c: str for c in cat}), columns=cat).columns
    Xtr, Xte = one_hot(train_df[feats], cols, cat), one_hot(holdout[feats], cols, cat)
    Xtr.columns = Xte.columns = [f"f{i}" for i in range(Xtr.shape[1])]     # LightGBM maxsus belgili nomlarni qabul qilmaydi
    ytr, yte = (train_df[target].astype(str) == positive).astype(int), (holdout[target].astype(str) == positive).astype(int)
    if ytr.nunique() < 2:
        return {"roc_auc": 0.5, "accuracy": float(1 - yte.mean())}
    m = LGBMClassifier(n_estimators=300, learning_rate=0.05, num_leaves=31, random_state=42, verbose=-1).fit(Xtr, ytr)
    p = m.predict_proba(Xte)[:, 1]
    return {"roc_auc": float(roc_auc_score(yte, p)), "accuracy": float(accuracy_score(yte, p >= 0.5))}


def privacy(train, holdout, synth, numeric, categorical, n=3000, seed=0):
    """DCR (eng yaqin haqiqiy yozuvgacha masofa). Taqqoslash uchun: holdout yozuvlarining train'gacha masofasi -
    bu "hech narsani ko'chirmagan" generator uchun kutilgan masofa. Sintetik DCR undan kichik bo'lsa - xavf."""
    cols = list(train.columns)
    lo, hi = train[numeric].min(), train[numeric].max()

    def enc(df):
        num = ((df[numeric] - lo) / (hi - lo).replace(0, 1)).clip(0, 1).values
        cat = one_hot(df[categorical], pd.get_dummies(train[categorical].astype(str)).columns, categorical).values / np.sqrt(2)
        return np.hstack([num, cat])

    rng = np.random.default_rng(seed)
    tr = enc(train)
    nn_ = NearestNeighbors(n_neighbors=1).fit(tr)
    s = synth.iloc[rng.choice(len(synth), min(n, len(synth)), replace=False)]
    h = holdout.iloc[rng.choice(len(holdout), min(n, len(holdout)), replace=False)]
    d_s = nn_.kneighbors(enc(s[cols]))[0].ravel()
    d_h = nn_.kneighbors(enc(h[cols]))[0].ravel()
    key = lambda df: df[cols].astype(str).agg("|".join, axis=1)
    train_keys = set(key(train))
    exact = float(key(synth).isin(train_keys).mean())
    exact_holdout = float(key(holdout).isin(train_keys).mean())     # tabiiy moslik: bir xil xususiyatli turli odamlar
    # Adult'da ko'p odamlar bir xil xususiyatlarga ega, shuning uchun median ko'pincha 0 - o'rtacha ishlatiladi
    return {"dcr_mean": float(np.mean(d_s)), "dcr_holdout_mean": float(np.mean(d_h)),
            "dcr_ratio": float(np.mean(d_s) / max(np.mean(d_h), 1e-9)),
            "exact_copies": exact, "exact_holdout": exact_holdout,
            "dcr_synth": d_s.tolist(), "dcr_holdout": d_h.tolist()}
