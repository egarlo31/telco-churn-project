"""PyTorch architectures for tabular data. Do not import LightGBM/XGBoost here:
each ships its own libomp, and mixing them with torch can crash on macOS."""

from __future__ import annotations

import copy
import math
from itertools import pairwise

import numpy as np
import torch
from sklearn.preprocessing import OrdinalEncoder, StandardScaler
from torch import nn
from torch.nn import functional as F

from experiments.common import add_features, categorical_columns, numeric_columns

MAX_EPOCHS = 150
PATIENCE = 12


# --------------------------------------------------------------- input layers
class PeriodicEmbedding(nn.Module):
    """PLR numerical embedding: periodic features -> linear -> ReLU."""

    def __init__(self, n_num: int, d: int, sigma: float, n_freq: int = 24):
        super().__init__()
        self.freq = nn.Parameter(torch.randn(n_num, n_freq) * sigma)
        self.weight = nn.Parameter(torch.randn(n_num, 2 * n_freq, d) / math.sqrt(2 * n_freq))
        self.bias = nn.Parameter(torch.zeros(n_num, d))

    def forward(self, x):
        z = 2 * math.pi * self.freq * x[..., None]
        z = torch.cat([z.cos(), z.sin()], -1)
        return F.relu(torch.einsum("bnf,nfd->bnd", z, self.weight) + self.bias)


class FlatInput(nn.Module):
    """Entity embeddings for categoricals + raw or periodic numericals."""

    def __init__(self, n_num, cards, d_cat=8, d_num=0, sigma=0.3):
        super().__init__()
        self.cat = nn.ModuleList(nn.Embedding(c, min(d_cat, c)) for c in cards)
        self.num = PeriodicEmbedding(n_num, d_num, sigma) if d_num else None
        self.d_out = sum(min(d_cat, c) for c in cards) + n_num * (d_num or 1)

    def forward(self, num, cat):
        x = self.num(num).flatten(1) if self.num else num
        return torch.cat([x, *(e(cat[:, i]) for i, e in enumerate(self.cat))], 1)


# -------------------------------------------------------------- architectures
class MLP(nn.Module):
    def __init__(self, n_num, cards, d=128, layers=2, dropout=0.2, d_num=0, sigma=0.3):
        super().__init__()
        self.inp = FlatInput(n_num, cards, d_num=d_num, sigma=sigma)
        blocks, width = [], self.inp.d_out
        for _ in range(layers):
            blocks += [nn.Linear(width, d), nn.ReLU(), nn.Dropout(dropout)]
            width = d
        self.net = nn.Sequential(*blocks, nn.Linear(width, 1))

    def forward(self, num, cat):
        return self.net(self.inp(num, cat))


class ResNet(nn.Module):
    def __init__(self, n_num, cards, d=128, layers=2, dropout=0.2, d_num=0, sigma=0.3):
        super().__init__()
        self.inp = FlatInput(n_num, cards, d_num=d_num, sigma=sigma)
        self.first = nn.Linear(self.inp.d_out, d)
        self.blocks = nn.ModuleList(
            nn.Sequential(nn.BatchNorm1d(d), nn.Linear(d, 2 * d), nn.ReLU(),
                          nn.Dropout(dropout), nn.Linear(2 * d, d), nn.Dropout(dropout / 2))
            for _ in range(layers))
        self.head = nn.Sequential(nn.BatchNorm1d(d), nn.ReLU(), nn.Linear(d, 1))

    def forward(self, num, cat):
        x = self.first(self.inp(num, cat))
        for block in self.blocks:
            x = x + block(x)
        return self.head(x)


class DCNv2(nn.Module):
    """Deep & Cross v2: explicit feature crosses in parallel with an MLP."""

    def __init__(self, n_num, cards, d=128, layers=2, dropout=0.2, d_num=0, sigma=0.3):
        super().__init__()
        self.inp = FlatInput(n_num, cards, d_num=d_num, sigma=sigma)
        w = self.inp.d_out
        self.cross = nn.ModuleList(nn.Linear(w, w) for _ in range(layers))
        self.deep = nn.Sequential(nn.Linear(w, d), nn.ReLU(), nn.Dropout(dropout),
                                  nn.Linear(d, d), nn.ReLU(), nn.Dropout(dropout))
        self.head = nn.Linear(w + d, 1)

    def forward(self, num, cat):
        x0 = self.inp(num, cat)
        x = x0
        for layer in self.cross:
            x = x0 * layer(x) + x
        return self.head(torch.cat([x, self.deep(x0)], 1))


class FTTransformer(nn.Module):
    """Every feature is a token; self-attention models their interactions."""

    def __init__(self, n_num, cards, d=32, layers=2, dropout=0.2, heads=4):
        super().__init__()
        self.w = nn.Parameter(torch.randn(n_num, d) / math.sqrt(d))
        self.b = nn.Parameter(torch.randn(n_num, d) / math.sqrt(d))
        # One table for all columns: a single GPU lookup instead of one per column.
        self.cat = nn.Embedding(sum(cards), d)
        self.register_buffer("offsets", torch.tensor([0, *cards[:-1]]).cumsum(0))
        self.cls = nn.Parameter(torch.randn(1, 1, d) / math.sqrt(d))
        layer = nn.TransformerEncoderLayer(d, heads, 2 * d, dropout, "gelu",
                                           batch_first=True, norm_first=True)
        self.encoder = nn.TransformerEncoder(layer, layers, enable_nested_tensor=False)
        self.head = nn.Sequential(nn.LayerNorm(d), nn.ReLU(), nn.Linear(d, 1))

    def forward(self, num, cat):
        tokens = [self.cls.expand(len(num), -1, -1), num[..., None] * self.w + self.b,
                  self.cat(cat + self.offsets)]
        return self.head(self.encoder(torch.cat(tokens, 1))[:, 0])


class BatchEnsembleLinear(nn.Module):
    """One shared weight matrix, k cheap rank-1 members."""

    def __init__(self, d_in, d_out, k, random_sign):
        super().__init__()
        self.linear = nn.Linear(d_in, d_out, bias=False)
        r = torch.randint(0, 2, (k, d_in)).float() * 2 - 1 if random_sign else torch.ones(k, d_in)
        self.r = nn.Parameter(r)
        self.s = nn.Parameter(torch.ones(k, d_out))
        self.bias = nn.Parameter(torch.zeros(k, d_out))

    def forward(self, x):  # (batch, k, d_in)
        return self.linear(x * self.r) * self.s + self.bias


class TabM(nn.Module):
    """TabM: k implicit MLPs trained jointly; predictions are averaged."""

    def __init__(self, n_num, cards, d=128, layers=2, dropout=0.2, d_num=8, sigma=0.3, k=16):
        super().__init__()
        self.k = k
        self.inp = FlatInput(n_num, cards, d_num=d_num, sigma=sigma)
        widths = [self.inp.d_out] + [d] * layers
        self.layers = nn.ModuleList(
            BatchEnsembleLinear(a, b, k, i == 0)
            for i, (a, b) in enumerate(pairwise(widths)))
        self.drop = nn.Dropout(dropout)
        self.head_w = nn.Parameter(torch.randn(k, d) / math.sqrt(d))
        self.head_b = nn.Parameter(torch.zeros(k))

    def forward(self, num, cat):  # -> (batch, k) logits
        x = self.inp(num, cat)[:, None].expand(-1, self.k, -1)
        for layer in self.layers:
            x = self.drop(F.relu(layer(x)))
        return (x * self.head_w).sum(-1) + self.head_b


ARCHITECTURES = {
    "mlp": MLP, "mlp_plr": MLP, "resnet": ResNet,
    "dcnv2": DCNv2, "ft_transformer": FTTransformer, "tabm": TabM,
}


def sample_config(family: str, rng: np.random.Generator) -> dict:
    pick = lambda options: options[rng.integers(len(options))]
    arch = {"layers": pick([1, 2, 3]), "dropout": pick([0.1, 0.25, 0.4, 0.5])}
    if family == "ft_transformer":
        arch.update(d=pick([16, 32, 48]), layers=pick([1, 2]), dropout=pick([0.1, 0.2, 0.35]))
    else:
        arch["d"] = pick([32, 64, 128, 256])
    if family in ("mlp_plr", "dcnv2", "tabm"):
        arch.update(d_num=pick([4, 8, 16]), sigma=pick([0.05, 0.1, 0.3]))
    return {
        "arch": arch,
        "lr": pick([3e-4, 1e-3, 2e-3]),
        "weight_decay": pick([1e-4, 1e-2, 1e-1]),
        "engineered": bool(pick([0, 1])),
    }


# ------------------------------------------------------------------- training
class Encoder:
    """Fitted on the inner-training rows only."""

    def __init__(self, engineered: bool):
        self.engineered = engineered

    def fit(self, X):
        X = add_features(X, self.engineered)
        self.num, self.cat = numeric_columns(self.engineered), categorical_columns(X)
        self.scaler = StandardScaler().fit(X[self.num])
        self.ordinal = OrdinalEncoder(
            handle_unknown="use_encoded_value", unknown_value=-1).fit(X[self.cat])
        self.cards = [len(c) + 1 for c in self.ordinal.categories_]  # 0 = unknown
        return self

    def transform(self, X, device):
        X = add_features(X, self.engineered)
        num = torch.tensor(self.scaler.transform(X[self.num]), dtype=torch.float32)
        cat = torch.tensor(self.ordinal.transform(X[self.cat]) + 1, dtype=torch.long)
        return num.to(device), cat.to(device)


def fit_predict(family, config, X_fit, y_fit, X_val, y_val, X_out, seed, device="cpu"):
    """Early-stop on (X_val, y_val); return probabilities for val and out."""
    torch.manual_seed(seed)
    encoder = Encoder(config["engineered"]).fit(X_fit)
    fit, val, out = (encoder.transform(X, device) for X in (X_fit, X_val, X_out))
    target = torch.tensor(y_fit, dtype=torch.float32, device=device)
    val_target = torch.tensor(y_val, dtype=torch.float32, device=device)

    model = ARCHITECTURES[family](len(encoder.num), encoder.cards, **config["arch"]).to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=config["lr"], weight_decay=config["weight_decay"], fused=True)

    def predict(data):
        model.eval()
        with torch.no_grad():
            return torch.sigmoid(model(*data)).mean(1)

    best, best_state, stale = math.inf, None, 0
    for _ in range(MAX_EPOCHS):
        model.train()
        for batch in torch.randperm(len(target), device=device).split(256):
            logits = model(fit[0][batch], fit[1][batch])
            loss = F.binary_cross_entropy_with_logits(
                logits, target[batch][:, None].expand_as(logits))
            optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
        score = F.binary_cross_entropy(predict(val).clamp(1e-6, 1 - 1e-6), val_target).item()
        if score < best - 1e-5:
            best, best_state, stale = score, copy.deepcopy(model.state_dict()), 0
        else:
            stale += 1
            if stale >= PATIENCE:
                break
    model.load_state_dict(best_state)
    return predict(val).cpu().numpy(), predict(out).cpu().numpy()
