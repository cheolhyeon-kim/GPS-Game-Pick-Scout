# Training data: review-based vs play-based

- Evaluation: give 80% of the play history of 3,000 new users who never reviewed, recover the hidden 20% (± 95% CI)
- Review training: 10,025 authors, 33,987 positive reviews
- Play training: 33,521 users (evaluation users excluded), 702,359 records played for 1 h or more
- Both sides use the same 874 candidate games

| Training data | Model | NDCG@20 | Recall@20 | Hit@10 | Coverage@20 | Training time | Setting |
|---|---|---|---|---|---|---|---|
| Reviews | Popularity | 0.176 ± 0.006 | 0.296 | 0.594 | 6% | 0 s | `` |
| Reviews | ALS | 0.293 ± 0.009 | 0.370 | 0.691 | 18% | 2 s | `{'factors': 128, 'reg': 100.0, 'alpha': 5.0}` |
| Reviews | EASE | 0.231 ± 0.007 | 0.364 | 0.665 | 39% | 0 s | `{'lam': 50}` |
| Play | ALS | 0.356 ± 0.009 | 0.457 | 0.758 | 27% | 10 s | `{'factors': 128, 'reg': 300, 'alpha': 5}` |
| Play | EASE | 0.389 ± 0.009 | 0.492 | 0.789 | 51% | 0 s | `{'lam': 300.0, 'input_mode': 'binary'}` |
| Play | Mult-VAE | 0.376 ± 0.009 | 0.476 | 0.779 | 67% | 172 s | `600-200-600, β≤0.2, 60 epochs` |

The targets are play history too, which slightly favours play-based training. But the app's input (a profile) is play history, so this is close to real use.
