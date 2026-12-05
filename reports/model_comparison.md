# Model comparison

- Training: 10,025 reviewers × 874 games, 33,987 positive reviews
- Evaluation A — library input (new users who never reviewed): 3,000 test users, median 21 input games
- Evaluation B — hand-picked input (reviewers held out of training, 5-fold): 5,514 test users
- Evaluation B' — B without the 20 most popular games in candidates and targets: 3,521 test users
- Hyperparameters chosen by A val NDCG@20. ± is the 95% confidence interval.
- Popularity concentration = share of top-10 slots taken by the 20 most popular games (A test).

| Model | A Recall@20 | A NDCG@20 | A Hit@10 | A Coverage@20 | A Popularity conc. | B Hit@10 | B' Hit@10 | Setting |
|---|---|---|---|---|---|---|---|---|
| Popularity (baseline) | 0.302 ± 0.011 | 0.177 ± 0.006 | 0.599 ± 0.018 | 7% | 99% | 0.283 ± 0.012 | 0.089 ± 0.009 | `{}` |
| ItemKNN | 0.379 ± 0.011 | 0.235 ± 0.007 | 0.673 ± 0.017 | 56% | 79% | 0.261 ± 0.012 | 0.115 ± 0.011 | `{"k": 100, "shrink": 20.0, "input_mode": "binary"}` |
| EASE | 0.367 ± 0.011 | 0.230 ± 0.007 | 0.667 ± 0.017 | 39% | 78% | 0.278 ± 0.012 | 0.123 ± 0.011 | `{"lam": 50.0, "input_mode": "binary"}` |
| **ALS + fold-in** | 0.369 ± 0.011 | 0.289 ± 0.009 | 0.684 ± 0.017 | 18% | 61% | 0.220 ± 0.011 | 0.122 ± 0.011 | `{"factors": 128, "reg": 100.0, "alpha": 5.0}` |
| Reference: EASE trained on play history | 0.485 ± 0.011 | 0.381 ± 0.009 | 0.783 ± 0.015 | 48% | 45% | – | – | `{"model": "EASE", "lam": 300.0, "train": "play history of 20,000 users"}` |

A NDCG@20 difference (als - itemknn, paired on the same users): +0.0548 ± 0.0047
A NDCG@20 std over 3 ALS seeds: 0.00019

## Popularity weight (beta) — adding beta × popularity to ALS + fold-in scores

| beta | A NDCG@20 | A Popularity conc. | B Hit@10 | B' Hit@10 |
|---|---|---|---|---|
| -0.2 | 0.278 | 52% | 0.167 ± 0.010 | 0.116 ± 0.011 |
| -0.1 | 0.288 | 57% | 0.194 ± 0.010 | 0.118 ± 0.011 |
| +0.0 | 0.289 | 61% | 0.220 ± 0.011 | 0.122 ± 0.011 |
| +0.1 | 0.287 | 68% | 0.276 ± 0.012 | 0.120 ± 0.011 |
| +0.2 | 0.282 | 73% | 0.284 ± 0.012 | 0.123 ± 0.011 |
