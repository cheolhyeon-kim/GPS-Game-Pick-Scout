"""Compare training data: review-based vs play-based (+ deep-learning Mult-VAE when PyTorch is installed).

Evaluation matches protocol A of compare_models.py: give 80% of a new (never-reviewed) user's play history
and recover the hidden 20%. The play-based models train on everyone except the evaluation users.
Both sides share the same 874 candidate games (defined by reviews).

Usage
        python scripts/compare_sources.py          # writes reports/play_vs_review.md (about 5 min with Mult-VAE)
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_models import library_cases  # noqa: E402
from playstyle import config  # noqa: E402
from playstyle.dataset import build_trainset  # noqa: E402
from playstyle.evaluate import evaluate  # noqa: E402
from playstyle.model import ALS, EASE, Popularity  # noqa: E402


def mult_vae(users, items, n_users, n_items, val, epochs=60, seed=0):
    """Mult-VAE (Liang et al., WWW 2018). None if PyTorch is missing."""
    try:
        import torch
    except ImportError:
        return None
    import scipy.sparse as sp

    torch.manual_seed(seed)

    class Net(torch.nn.Module):
        def __init__(self, n, hid=600, lat=200):
            super().__init__()
            self.enc, self.mu, self.lv = torch.nn.Linear(n, hid), torch.nn.Linear(hid, lat), torch.nn.Linear(hid, lat)
            self.dec1, self.dec2, self.drop = torch.nn.Linear(lat, hid), torch.nn.Linear(hid, n), torch.nn.Dropout(0.5)

        def forward(self, x):
            h = torch.tanh(self.enc(self.drop(torch.nn.functional.normalize(x, dim=1))))
            mu, lv = self.mu(h), self.lv(h)
            z = mu + torch.randn_like(mu) * torch.exp(0.5 * lv) if self.training else mu
            return self.dec2(torch.tanh(self.dec1(z))), mu, lv

    class Wrap:
        def __init__(self, net):
            self.net = net

        def scores(self, its, hours):
            x = torch.zeros(1, n_items)
            x[0, torch.as_tensor(its)] = 1.0
            self.net.eval()
            with torch.no_grad():
                return self.net(x)[0][0].numpy()

    X = sp.csr_matrix((np.ones(len(users), np.float32), (users, items)), shape=(n_users, n_items))
    X.data[:] = 1
    Xt = torch.tensor(X.toarray())
    net = Net(n_items)
    opt = torch.optim.Adam(net.parameters(), lr=1e-3)
    step, best = 0, (-1.0, None)
    for ep in range(epochs):
        net.train()
        perm = torch.randperm(n_users)
        for s in range(0, n_users, 500):
            xb = Xt[perm[s:s + 500]]
            logits, mu, lv = net(xb)
            nll = -(torch.log_softmax(logits, 1) * xb).sum(1).mean()
            kl = (-0.5 * (1 + lv - mu ** 2 - lv.exp()).sum(1)).mean()
            loss = nll + min(0.2, step / 20000) * kl
            opt.zero_grad()
            loss.backward()
            opt.step()
            step += 1
        if ep % 10 == 9:
            v = evaluate(Wrap(net), val, ks=(20,))["ndcg@20"]
            if v > best[0]:
                best = (v, {k: t.clone() for k, t in net.state_dict().items()})
    net.load_state_dict(best[1])
    return Wrap(net)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=config.PROCESSED_DIR)
    ap.add_argument("--out", type=Path, default=config.ROOT / "reports")
    ap.add_argument("--no-dl", action="store_true", help="skip Mult-VAE (deep learning)")
    args = ap.parse_args()
    rng = np.random.default_rng(0)

    inter = pd.read_parquet(args.data / "interactions.parquet")
    lib = pd.read_parquet(args.data / "libraries.parquet")
    inter = inter[inter.appid.isin(set(pd.read_parquet(args.data / "games.parquet", columns=["appid"]).appid))]
    tr = build_trainset(inter)
    reviewers = set(inter.user.unique())
    pool = np.sort(np.array([u for u in lib.user.unique() if u not in reviewers]))
    eval_users = rng.choice(pool, 12000, replace=False)
    cases = library_cases(lib, tr.appids, eval_users, rng)
    rng.shuffle(cases)
    val, test = cases[:2000], cases[2000:5000]
    rest = set(pool) - set(eval_users)
    d = lib[lib.user.isin(rest) & (lib.playtime_forever >= 60) & lib.appid.isin(set(tr.appids))]
    u, _ = pd.factorize(d.user)
    i = np.searchsorted(tr.appids, d.appid.to_numpy())
    h = d.playtime_forever.to_numpy() / 60.0
    nu = int(u.max()) + 1
    print(f"Reviews: {tr.n_users:,} authors, {len(tr.users):,} rows / Play: {nu:,} users, {len(d):,} rows / test {len(test):,} users")

    rows = []

    def run(source, name, model, seconds, params=""):
        e = evaluate(model, test, ks=(10, 20))
        rows.append((source, name, params, e, seconds))
        print(f"{source:6s} {name:10s} NDCG@20 {e['ndcg@20']:.3f} ± {e['ci95_ndcg@20']:.3f}  Recall@20 {e['recall@20']:.3f}  "
              f"cov {e['coverage@20']:.0%}  ({seconds:.0f}s)", flush=True)

    t = time.time(); m = Popularity().fit(*tr.fit_args()); run("Reviews", "Popularity", m, time.time() - t)
    p = config.RECOMMENDERS["review"]["params"]
    t = time.time(); m = ALS(**p).fit(*tr.fit_args()); run("Reviews", "ALS", m, time.time() - t, str(p))
    t = time.time(); m = EASE(lam=50.0).fit(*tr.fit_args()); run("Reviews", "EASE", m, time.time() - t, "{'lam': 50}")
    t = time.time(); m = ALS(factors=128, reg=300.0, alpha=5.0).fit(u, i, h, nu, tr.n_items)
    run("Play", "ALS", m, time.time() - t, "{'factors': 128, 'reg': 300, 'alpha': 5}")
    p = config.RECOMMENDERS["play"]["params"]
    t = time.time(); m = EASE(**p).fit(u, i, h, nu, tr.n_items); run("Play", "EASE", m, time.time() - t, str(p))
    if not args.no_dl:
        t = time.time(); m = mult_vae(u, i, nu, tr.n_items, val)
        if m is None:
            print("PyTorch not installed, skipping Mult-VAE (pip install torch)")
        else:
            run("Play", "Mult-VAE", m, time.time() - t, "600-200-600, β≤0.2, 60 epochs")

    lines = ["# Training data: review-based vs play-based", "",
                      f"- Evaluation: give 80% of the play history of {len(test):,} new users who never reviewed, recover the hidden 20% (± 95% CI)",
                      f"- Review training: {tr.n_users:,} authors, {len(tr.users):,} positive reviews",
                      f"- Play training: {nu:,} users (evaluation users excluded), {len(d):,} records played for 1 h or more",
                      f"- Both sides use the same {tr.n_items} candidate games", "",
                      "| Training data | Model | NDCG@20 | Recall@20 | Hit@10 | Coverage@20 | Training time | Setting |", "|---|---|---|---|---|---|---|---|"]
    for source, name, params, e, sec in rows:
        lines.append(f"| {source} | {name} | {e['ndcg@20']:.3f} ± {e['ci95_ndcg@20']:.3f} | {e['recall@20']:.3f} | "
                                  f"{e['hit@10']:.3f} | {e['coverage@20']:.0%} | {sec:.0f} s | `{params}` |")
    lines += ["", "The targets are play history too, which slightly favours play-based training. But the app's input (a profile) is play history, so this is close to real use.", ""]
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "play_vs_review.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"→ {args.out}/play_vs_review.md")


if __name__ == "__main__":
    main()
