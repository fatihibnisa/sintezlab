"""Sintetik jadvalli ma'lumot generatorlari: Gauss kopulasi, CTGAN, TVAE va differensial maxfiy marginal model.
CTGAN va TVAE Xu va boshq. (2019) maqolasidagi g'oyalar asosida PyTorch'da soddalashtirilgan holda yozilgan.
Har bir generatorda: fit(df, numeric, categorical) va sample(n) metodlari bor.
"""
import numpy as np
import pandas as pd
import torch
from scipy import stats
from torch import nn
from torch.nn import functional as F

torch.set_num_threads(max(1, torch.get_num_threads()))


class Transformer:
    """Sonli ustunlar -> standart normal shkala (kvantil o'zgartirish), toifali -> one-hot."""

    def fit(self, df, numeric, categorical):
        self.numeric, self.categorical = numeric, categorical
        self.sorted = {c: np.sort(df[c].values.astype(float)) for c in numeric}
        self.cats = {c: df[c].astype(str).value_counts().index.tolist() for c in categorical}
        self.dim = len(numeric) + sum(len(v) for v in self.cats.values())
        return self

    def to_normal(self, c, x):
        s = self.sorted[c]
        u = (np.searchsorted(s, x, side="left") + np.searchsorted(s, x, side="right")) / (2 * len(s))
        return stats.norm.ppf(np.clip(u, 1e-4, 1 - 1e-4))

    def from_normal(self, c, z):
        s = self.sorted[c]
        return np.quantile(s, np.clip(stats.norm.cdf(z), 0, 1))

    def transform(self, df):
        parts = [self.to_normal(c, df[c].values.astype(float))[:, None] for c in self.numeric]
        for c in self.categorical:
            idx = pd.Categorical(df[c].astype(str), categories=self.cats[c]).codes
            onehot = np.zeros((len(df), len(self.cats[c])))
            onehot[np.arange(len(df)), idx] = 1
            parts.append(onehot)
        return np.hstack(parts).astype(np.float32)

    def inverse(self, x):
        out, k = {}, 0
        for c in self.numeric:
            out[c] = self.from_normal(c, x[:, k]); k += 1
        for c in self.categorical:
            n = len(self.cats[c])
            out[c] = np.array(self.cats[c])[x[:, k:k + n].argmax(1)]; k += n
        return pd.DataFrame(out)

    def round_like(self, synth, real):
        for c in self.numeric:
            if np.all(np.mod(real[c].values, 1) == 0):
                synth[c] = np.round(synth[c]).astype(int)
        return synth


class GaussianCopula:
    """Har bir ustun normal shkalaga o'tkaziladi, ular orasidagi bog'liqlik bitta korrelyatsiya matritsasi bilan modellashtiriladi."""
    name = "GaussianCopula"

    def fit(self, df, numeric, categorical):
        self.cols, self.numeric, self.categorical = list(df.columns), numeric, categorical
        self.sorted = {c: np.sort(df[c].values.astype(float)) for c in numeric}
        self.freq = {c: df[c].astype(str).value_counts(normalize=True) for c in categorical}
        z = np.column_stack([self._encode(c, df[c]) for c in self.cols])
        self.corr = np.corrcoef(z, rowvar=False)
        self.real = df
        return self

    def _encode(self, c, x):
        if c in self.numeric:
            s = self.sorted[c]
            u = (np.searchsorted(s, x.values.astype(float), "left") + np.searchsorted(s, x.values.astype(float), "right")) / (2 * len(s))
        else:                                    # toifa -> [0,1] dagi o'z oralig'ining o'rtasi
            f = self.freq[c]
            upper = f.cumsum()
            mid = dict(zip(f.index, upper - f / 2))
            u = x.astype(str).map(mid).values.astype(float)
        return stats.norm.ppf(np.clip(u, 1e-4, 1 - 1e-4))

    def sample(self, n, seed=0):
        rng = np.random.default_rng(seed)
        z = rng.multivariate_normal(np.zeros(len(self.cols)), self.corr, size=n)
        u = stats.norm.cdf(z)
        out = {}
        for j, c in enumerate(self.cols):
            if c in self.numeric:
                out[c] = np.quantile(self.sorted[c], u[:, j])
                if np.all(np.mod(self.sorted[c], 1) == 0):
                    out[c] = np.round(out[c]).astype(int)
            else:
                f = self.freq[c]
                out[c] = np.array(f.index)[np.searchsorted(f.cumsum().values, u[:, j]).clip(0, len(f) - 1)]
        return pd.DataFrame(out)[self.cols]


def _mlp(i, o, h=256, n=2):
    layers, d = [], i
    for _ in range(n):
        layers += [nn.Linear(d, h), nn.LeakyReLU(0.2)]
        d = h
    return nn.Sequential(*layers, nn.Linear(d, o))


def _activate(x, tr, tau=0.2, hard=False):
    """Generator chiqishi: sonli qismi o'zgarishsiz, har bir toifali blok uchun Gumbel-softmax."""
    parts, k = [], len(tr.numeric)
    parts.append(x[:, :k])
    for c in tr.categorical:
        n = len(tr.cats[c])
        parts.append(F.gumbel_softmax(x[:, k:k + n], tau=tau, hard=hard)); k += n
    return torch.cat(parts, 1)


class CTGAN:
    """Shartli GAN: generator tasodifiy shovqin va shart vektoridan (bitta toifali ustunning qiymati) yozuv yaratadi,
    diskriminator haqiqiy va sintetik yozuvlarni ajratadi (WGAN-GP). Shart vektori kam uchraydigan toifalarni ham
    o'rganishga yordam beradi (training-by-sampling)."""
    name = "CTGAN"

    def __init__(self, epochs=60, batch=500, z_dim=128, seed=42, log=print):
        self.epochs, self.batch, self.z_dim, self.seed, self.log = epochs, batch, z_dim, seed, log

    def fit(self, df, numeric, categorical):
        torch.manual_seed(self.seed); np.random.seed(self.seed)
        self.tr = Transformer().fit(df, numeric, categorical)
        self.cols, self.real = list(df.columns), df
        X = torch.tensor(self.tr.transform(df))
        # shart vektori uchun: har bir toifali ustunning one-hot bloklari joylashuvi
        self.blocks, k = [], len(numeric)
        for c in categorical:
            n = len(self.tr.cats[c]); self.blocks.append((k, n)); k += n
        self.cond_dim = sum(n for _, n in self.blocks)
        self.G = _mlp(self.z_dim + self.cond_dim, self.tr.dim)
        self.D = _mlp(self.tr.dim + self.cond_dim, 1)
        og = torch.optim.Adam(self.G.parameters(), lr=2e-4, betas=(0.5, 0.9), weight_decay=1e-6)
        od = torch.optim.Adam(self.D.parameters(), lr=2e-4, betas=(0.5, 0.9), weight_decay=1e-6)
        self.history = []
        steps = max(1, len(X) // self.batch)
        for ep in range(self.epochs):
            gl = dl = 0.0
            for _ in range(steps):
                cond, col, opt = self._cond(self.batch)
                idx = self._rows_with(X, col, opt)
                real = X[idx]
                fake = _activate(self.G(torch.cat([torch.randn(self.batch, self.z_dim), cond], 1)), self.tr)
                d_real = self.D(torch.cat([real, cond], 1)); d_fake = self.D(torch.cat([fake.detach(), cond], 1))
                gp = self._penalty(real, fake.detach(), cond)
                loss_d = d_fake.mean() - d_real.mean() + 10 * gp
                od.zero_grad(); loss_d.backward(); od.step()

                cond, col, opt = self._cond(self.batch)
                raw = self.G(torch.cat([torch.randn(self.batch, self.z_dim), cond], 1))
                fake = _activate(raw, self.tr)
                start, n = self.blocks[col]
                ce = F.cross_entropy(raw[:, start:start + n], torch.full((self.batch,), opt, dtype=torch.long))
                loss_g = -self.D(torch.cat([fake, cond], 1)).mean() + ce
                og.zero_grad(); loss_g.backward(); og.step()
                gl += loss_g.item(); dl += loss_d.item()
            self.history.append({"epoch": ep + 1, "G": gl / steps, "D": dl / steps})
            if (ep + 1) % 10 == 0:
                self.log(f"  CTGAN epoxa {ep + 1}/{self.epochs}: G {gl / steps:.3f}  D {dl / steps:.3f}")
        return self

    def _cond(self, b):
        """Bitta tasodifiy toifali ustun va uning qiymati (log-chastota bo'yicha) tanlanadi."""
        col = np.random.randint(len(self.blocks))
        start, n = self.blocks[col]
        c = self.tr.categorical[col]
        freq = self.real[c].astype(str).value_counts().reindex(self.tr.cats[c]).fillna(0).values
        p = np.log1p(freq); p = p / p.sum()
        opt = np.random.choice(n, p=p)
        cond = torch.zeros(b, self.cond_dim)
        offset = sum(m for _, m in self.blocks[:col])
        cond[:, offset + opt] = 1
        return cond, col, opt

    def _rows_with(self, X, col, opt):
        start, _ = self.blocks[col]
        rows = torch.nonzero(X[:, start + opt] == 1).flatten()
        if len(rows) == 0:
            rows = torch.arange(len(X))
        return rows[torch.randint(len(rows), (self.batch,))]

    def _penalty(self, real, fake, cond):
        a = torch.rand(real.size(0), 1)
        mix = (a * real + (1 - a) * fake).requires_grad_(True)
        out = self.D(torch.cat([mix, cond], 1))
        grad = torch.autograd.grad(out.sum(), mix, create_graph=True)[0]
        return ((grad.norm(2, dim=1) - 1) ** 2).mean()

    def sample(self, n, seed=0):
        torch.manual_seed(seed)
        rows = []
        with torch.no_grad():
            for i in range(0, n, self.batch):
                b = min(self.batch, n - i)
                cond = torch.zeros(b, self.cond_dim)            # shart sifatida haqiqiy chastotalar bo'yicha qiymat
                col = np.random.randint(len(self.blocks)); c = self.tr.categorical[col]
                freq = self.real[c].astype(str).value_counts(normalize=True).reindex(self.tr.cats[c]).fillna(0).values
                opts = np.random.choice(len(freq), size=b, p=freq / freq.sum())
                offset = sum(m for _, m in self.blocks[:col])
                cond[np.arange(b), offset + opts] = 1
                rows.append(_activate(self.G(torch.cat([torch.randn(b, self.z_dim), cond], 1)), self.tr, hard=True).numpy())
        out = self.tr.inverse(np.vstack(rows))
        return self.tr.round_like(out, self.real)[self.cols]


class TVAE:
    """Variatsion avtoenkoder: yozuv yashirin fazoga siqiladi va qayta tiklanadi; sintez uchun yashirin fazodan
    standart normal taqsimotdan nuqta olinib, dekoder orqali yozuvga aylantiriladi."""
    name = "TVAE"

    def __init__(self, epochs=80, batch=500, latent=64, seed=42, log=print):
        self.epochs, self.batch, self.latent, self.seed, self.log = epochs, batch, latent, seed, log

    def fit(self, df, numeric, categorical):
        torch.manual_seed(self.seed)
        self.tr = Transformer().fit(df, numeric, categorical)
        self.cols, self.real = list(df.columns), df
        X = torch.tensor(self.tr.transform(df))
        self.enc = _mlp(self.tr.dim, 2 * self.latent, 128)
        self.dec = _mlp(self.latent, self.tr.dim, 128)
        opt = torch.optim.Adam(list(self.enc.parameters()) + list(self.dec.parameters()), lr=1e-3, weight_decay=1e-5)
        self.history = []
        k = len(numeric)
        for ep in range(self.epochs):
            perm, total = torch.randperm(len(X)), 0.0
            for i in range(0, len(X), self.batch):
                x = X[perm[i:i + self.batch]]
                mu, logvar = self.enc(x).chunk(2, dim=1)
                z = mu + torch.randn_like(mu) * torch.exp(0.5 * logvar)
                out = self.dec(z)
                rec = F.mse_loss(out[:, :k], x[:, :k], reduction="sum")
                j = k
                for c in categorical:
                    n = len(self.tr.cats[c])
                    rec = rec + F.cross_entropy(out[:, j:j + n], x[:, j:j + n].argmax(1), reduction="sum"); j += n
                kl = -0.5 * torch.sum(1 + logvar - mu.pow(2) - logvar.exp())
                loss = (rec + kl) / len(x)
                opt.zero_grad(); loss.backward(); opt.step()
                total += loss.item() * len(x)
            self.history.append({"epoch": ep + 1, "loss": total / len(X)})
            if (ep + 1) % 10 == 0:
                self.log(f"  TVAE epoxa {ep + 1}/{self.epochs}: yo'qotish {total / len(X):.3f}")
        return self

    def sample(self, n, seed=0):
        torch.manual_seed(seed)
        with torch.no_grad():
            out = self.dec(torch.randn(n, self.latent)).numpy()
        return self.tr.round_like(self.tr.inverse(out), self.real)[self.cols]


class DPMarginal:
    """Differensial maxfiy model: har bir ustunning gistogrammasiga Laplas shovqini qo'shiladi (epsilon budjeti
    ustunlar orasida teng bo'linadi), ustunlar mustaqil generatsiya qilinadi. Maxfiylik kafolati qat'iy,
    lekin ustunlar orasidagi bog'liqlik yo'qoladi."""
    name = "DP-Marginal"

    def __init__(self, epsilon=1.0, bins=20):
        self.epsilon, self.bins = epsilon, bins

    def fit(self, df, numeric, categorical):
        self.cols, self.numeric = list(df.columns), numeric
        eps = self.epsilon / len(self.cols)
        rng = np.random.default_rng(42)
        self.hist = {}
        for c in self.cols:
            if c in numeric and df[c].nunique() <= 200:
                # turli qiymatlari kam bo'lgan sonli ustun (yosh, ish soatlari, ko'pchiligi 0 bo'lgan kapital daromadi)
                # har bir qiymat bo'yicha sanaladi - aks holda 0 lar interval bo'ylab "yoyilib" ketadi
                vc = df[c].value_counts().sort_index()
                self.hist[c] = ("val", vc.index.values, vc.values, None)
            elif c in numeric:
                # interval chegaralari va toifalar ro'yxati ochiq (maxfiy emas) deb hisoblanadi
                edges = np.unique(np.quantile(df[c], np.linspace(0, 1, self.bins + 1)))
                counts, _ = np.histogram(df[c], bins=edges)
                self.hist[c] = ("num", edges, counts, np.all(np.mod(df[c].values, 1) == 0))
            else:
                vc = df[c].astype(str).value_counts()
                self.hist[c] = ("cat", vc.index.values, vc.values, None)
            kind, a, counts, r = self.hist[c]
            noisy = np.clip(counts + rng.laplace(0, 1 / eps, len(counts)), 0, None)   # sezgirlik = 1
            if noisy.sum() == 0:                 # juda kichik epsilon'da hamma ustunlar 0 bo'lib qolishi mumkin
                noisy = np.ones(len(counts))
            self.hist[c] = (kind, a, noisy / noisy.sum(), r)
        return self

    def sample(self, n, seed=0):
        rng = np.random.default_rng(seed)
        out = {}
        for c in self.cols:
            kind, a, p, is_int = self.hist[c]
            if kind in ("cat", "val"):
                out[c] = rng.choice(a, size=n, p=p)
            else:
                b = rng.choice(len(p), size=n, p=p)
                v = rng.uniform(a[b], a[b + 1])
                out[c] = np.round(v).astype(int) if is_int else v
        return pd.DataFrame(out)[self.cols]
