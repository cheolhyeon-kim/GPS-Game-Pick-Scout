# GPS: Game Pick Scout

**Turn your play history into a character, and let it scout your next game.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Built with Streamlit](https://img.shields.io/badge/Built%20with-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)

> **"What should I play next?"** — scrolling the store for an hour and still not buying anything.<br>
> Tell GPS what you have played. It works out **your play-style character**,
> and that character picks **the next game that fits you**, explaining why in your own games' terms.

<p align="center">
  <img src="docs/demo_profile.gif" alt="Adding games and creating a character" width="820">
</p>

<p align="center">
  <b>Add your games → ✨ Create my character → "Your character is…" → picks made for you</b>
</p>

**Contents**

- [Features](#features)
- [Quick start](#quick-start)
- [Connect Steam](#connect-steam-yourself)
- [Privacy](#privacy)
- [How it works](#how-it-works)
- [Project structure](#project-structure)
- [References](#references)
- [License](#license)

---

## Features

### 1. What kind of gamer are you? — your play-style character

Add the games you have played (with rough hours) and press **Create my character**.
A silhouette spins for a moment, then your character is revealed. It is decided by the genre
you play **unusually often compared with the average player**, out of eight lines:

| | Line | You are the type who… |
|:-:|---|---|
| ⚔️ | **Charger** | moves hands before brain. A game needs gunfire and impact. |
| 🧭 | **Explorer** | can't stand an unexplored corner of the map. Loves watching levels and lore pile up. |
| 🎒 | **Adventurer** | follows the story wherever it leads. Has to see the ending. |
| ♟️ | **Strategist** | is always one move ahead. "Just one more turn" until sunrise. |
| 🏗️ | **Builder** | has to build it and run it. Finds joy in an efficient layout. |
| ☕ | **Chiller** | plays games to unwind. Switch on, smile, switch off. |
| 🏁 | **Racer** | lives for records and rivals. Runs the same track again to shave off 0.1 s. |
| 👑 | **Guildmaster** | has more fun with more people. Says hi to everyone on login. |

If two lines are almost equally strong you are a **Hybrid**, and if your last two weeks look different
you get a **"Lately in ___ mode"** badge.

### 2. Play longer, level up — Base → 1st class → 2nd class

Your character grows with the hours you put into its genre. The top 50% of players with the same
character reach the 1st class, the top 15% reach the 2nd class. A progress bar shows
**"N hours to your next class"**, which is dangerously motivating.

![8 lines × 3 classes](docs/characters.png)

<details>
<summary><b>All class names</b></summary>

| Line | Base | 1st class | 2nd class |
|---|---|---|---|
| ⚔️ Charger | Recruit | Charger | Warlord |
| 🧭 Explorer | Apprentice Explorer | Explorer | Legendary Pathfinder |
| 🎒 Adventurer | Wanderer | Adventurer | Legendary Hero |
| ♟️ Strategist | Aide | Strategist | Grand Tactician |
| 🏗️ Builder | Apprentice Carpenter | Builder | City Planner |
| ☕ Chiller | Stroller | Chiller | Zen Master |
| 🏁 Racer | Rookie Driver | Racer | Champion |
| 👑 Guildmaster | Guild Member | Guildmaster | Alliance Leader |

</details>

### 3. Characters that react when you touch them

Every character breathes with a gentle idle bounce. **Hover or tap** and it does its own gesture:
the Charger dashes, the Explorer spins, the Chiller sways with hearts, the Guildmaster wobbles like jelly.

<p align="center"><img src="docs/demo_dex.gif" alt="Hovering over characters in the class chart" width="760"></p>

### 4. Picks that tell you *why*

Each recommendation comes with a line from your character, grounded in **your own games**:

> 🧭 You put 90 hours into "The Witcher 3: Wild Hunt"? You'll want to search every corner of this world too.

- **Choose how to recommend**: *Play-based* (games that similar players actually spent time on) or
  *Review-based* (games that similar players marked as Recommended).
- **See through another character's eyes**: "What would the Strategist pick for me?" Choose another line
  and it picks games from that genre that still match your taste.
- **Review highlights**: what reviewers praised most — story, co-op, value for money and more.
- **Filters**: hide owned games, genres, only games rated well recently, number of picks.

Switch **Recommend by** in the sidebar and the picks are recalculated instantly:

<p align="center"><img src="docs/demo_models.gif" alt="Switching between play-based and review-based picks" width="760"></p>

### 5. Tell us what you think

👍 a pick you like, 👎 one you don't. At the bottom, rate the list, tell us whether the character fits you,
and leave a comment.

<p align="center"><img src="docs/feedback_demo.gif" alt="Voting on picks and sending feedback" width="760"></p>

### 6. Several profiles, two ways to fill them

| ✏️ Custom profile | 🎮 Steam profile |
|---|---|
| Search for games you have played and enter rough hours. New here? Use **Fill with an example profile**. | Paste your own Steam Web API key and Steam ID; your games and playtime load automatically. |

Keep several profiles side by side — yours, a friend's, "me lately" — and compare.

---

## Quick start

Python 3.10 or newer (3.12 recommended).

```bash
git clone https://github.com/cheolhyeon-kim/GPS-Game-Pick-Scout.git
cd GPS-Game-Pick-Scout
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
On Windows, if `python` is not found, use `py` instead.

Your browser opens the app. On the left, choose **Fill with an example profile → ✨ Create my character**.

**No dataset is needed to run the app.** The repository does not include the datasets. Instead, `artifacts/` holds a
**sample build** of the trained models so you can try the app right away. It contains only aggregated numbers
(model weights, genre shares, class thresholds) and public game information: no reviews, no user IDs and no user records.
For your own use, download the data and retrain, or collect fresh reviews (see [Connect Steam yourself](#connect-steam-yourself)):

```bash
pip install -r requirements-dev.txt
python scripts/download_dataset.py     # downloads the public datasets into data/raw/ (~90 MB, SHA-256 checked)
python scripts/prepare_ucsd.py         # converts them -> data/processed/
python scripts/train.py                # retrains both models -> artifacts/ (about 10 s)
```

See [Retraining](#retraining) for the optional comparison scripts.

<details>
<summary><b>Windows with uv</b></summary>

```bat
uv venv --python 3.12
.venv\Scripts\activate
uv pip install -r requirements.txt
streamlit run app.py
```

</details>

---

## Connect Steam yourself

This repository ships no data collected from Steam (Steam data belongs to its authors and Valve; see the
[Steam Web API Terms of Use](https://steamcommunity.com/dev/apiterms)). You can connect it yourself with your own key.

**1. Get a Steam Web API key**

Sign in at [steamcommunity.com/dev/apikey](https://steamcommunity.com/dev/apikey), enter `localhost` as the domain and copy the key.
Steam only issues keys to accounts protected by the [Steam Guard Mobile Authenticator](https://help.steampowered.com/en/faqs/view/6891-E071-C9D9-0134)
(Steam mobile app → Steam Guard → Add authenticator), so set that up first.

**2. Load your own games into the app**

1. In the app, press **＋ Steam**.
2. Paste your key and your Steam ID (17 digits or profile URL), then press **Load my games**.
3. Press **✨ Create my character**.

<p align="center"><img src="docs/demo_steam.gif" alt="Loading a Steam library and creating a character" width="760"></p>

> This recording uses a **simulated Steam response** (one of the made-up example libraries), not a real account.

If Steam refuses, check the in-app **Checklist before loading**:

- **Steam ID**: paste your profile URL or 17-digit ID — login names and display names don't work.
- **Privacy**: Steam → Edit Profile → Privacy Settings → set **My profile** and **Game details** to *Public*, and untick
  *Always keep my total playtime private*. Changes can take a few minutes to reach the API.
- **Games**: the account must own games it has played (free games count once played). An empty account has nothing to analyse.

The key stays in memory for that session only and is never saved.
To skip pasting, put `STEAM_API_KEY = "..."` in `.streamlit/secrets.toml` (see `.streamlit/secrets.toml.example`).

**3. Retrain on fresh reviews to get newer games**

```bash
pip install -r requirements-dev.txt
set STEAM_HASH_SALT=any-random-string                 # Windows cmd (export ... on macOS/Linux)
python extensions/collect_reviews.py --max-pages 30   # collect new reviews -> data/processed/
python scripts/train.py                               # retrain -> artifacts/
python -m streamlit run app.py
```

Keep the collected data private (`data/processed/` is git-ignored). After retraining, newer games show up in the picks — as in
this recording, made with simulated data:

<p align="center"><img src="docs/demo_update.gif" alt="Recorded demo: after retraining, newer games appear in the picks" width="760"></p>

---

## Privacy

- **Nothing personal is stored**: API keys, Steam IDs, libraries and profiles never leave the session. Only 👍/👎 and the feedback you send are logged.
- **No review text**: we only count the share of positive reviews praising each aspect.
- **Original characters**: no existing game characters are used. The characters are images generated with ChatGPT (OpenAI).
- This is an unofficial student project, not affiliated with Valve Corporation. Steam and the Steam logo are trademarks of Valve Corporation.

---

## How it works

<p align="center"><img src="docs/pipeline.png" alt="How GPS works: it learns from other players once, then picks games for you instantly" width="900"></p>

### Architecture

```
 Custom profile ─┐                                   ┌─▶ character + class (persona.py)
 (games + hours) │                                   │
                 ├─▶ library [{appid, hours, 2wk}] ──┼─▶ recommender (EASE / ALS fold-in) ─▶ filters ─▶ picks + reasons
 Steam profile ──┘        (same format)              │
 (Steam Web API)                                     └─▶ review highlights (aspect counts)

 Training (offline):  public dataset ─▶ prepare_ucsd.py ─▶ train.py ─▶ artifacts/ ─▶ app.py (Streamlit)
```

Both profile types produce the same library format, so the character rules and the recommenders do
not care where the data came from. The app needs only NumPy and pandas at run time; no model is
retrained when a user arrives (new users are scored on the spot).

### Data

| Dataset | Contents |
|---|---|
| Steam Video Game and Bundle Data (UCSD) | 59,305 reviews by Australian users (2010-10 to 2016-09); libraries of 87,625 users with 5,094,082 playtime rows; metadata for 32,131 games |
| Steam Store Games (Nik Davis, CC BY 4.0) | Genres for 2,065 games missing from the UCSD metadata (Dota 2, Skyrim, …) |

The UCSD data has the same fields as the Steam review API (author ID, recommended or not, playtime, time, text),
with two differences: there is no playtime-at-review (we use the author's total playtime, available for 75.6% of reviews),
and the library table has exactly the shape of the `GetOwnedGames` response, so it serves as the play-based training data and the evaluation set.

Collected data from either source is stored in one schema (`playstyle/store.py`). **Review text and author IDs are never stored**:
each review is reduced to "does it mention story / co-op / …" flags and discarded, and author IDs are replaced with salted hashes.
The datasets themselves are not in this repository; see [Retraining](#retraining).

### Recommenders

Both recommenders share the same 874 candidate games (games with at least five positive reviews) and score a new user instantly.

| | **Play-based (default)** | **Review-based** |
|---|---|---|
| Model | EASE (closed-form linear model, λ = 300) | implicit ALS (128 factors, reg = 100, α = 5) |
| Trained on | 1.84 M records of 67,000 other users playing a game for 1 h or more | 34,000 positive reviews by 10,000 reviewers |
| Learns | "people who played this also played that" | "people who recommended this also recommended that" |
| New user | one product of the input vector and the weight matrix | fold-in: solve the user vector in closed form with item vectors fixed |

**Reasons.** Each score is split into contributions from the user's games; the largest one becomes the line
"You put N hours into X?". For ALS the contribution of game *j* is c_j (y_jᵀ A⁻¹ y_t) — an exact
decomposition of the score, which avoids citing a game played for five minutes just because it is similar.

### Results

Evaluation: 3,000 new users who never wrote a review; give the model 80% of their play history and
check whether it recovers the hidden 20% (± 95% confidence interval).
Full tables: [`reports/play_vs_review.md`](reports/play_vs_review.md) and [`reports/model_comparison.md`](reports/model_comparison.md).

| Training data | Model | NDCG@20 | Recall@20 | Coverage@20 |
|---|---|---|---|---|
| Reviews | Popularity (baseline) | 0.176 ± 0.006 | 0.296 | 6% |
| Reviews | EASE | 0.231 ± 0.007 | 0.364 | 39% |
| Reviews | **ALS (review-based)** | 0.293 ± 0.009 | 0.370 | 18% |
| Play | ALS | 0.356 ± 0.009 | 0.457 | 27% |
| Play | Mult-VAE (deep learning) | 0.376 ± 0.009 | 0.476 | 67% |
| Play | **EASE (play-based)** | **0.389 ± 0.009** | **0.492** | 51% |

1. **Data mattered more than the model.** The same ALS goes from 0.293 to 0.356 when trained on play history (702 K rows) instead of reviews (34 K).
2. **No deep learning in the app.** Mult-VAE was slightly below EASE (0.376 vs 0.389), takes 3 minutes to train and needs PyTorch to serve, though it recommends a wider range of games (67% coverage).
3. **This evaluation slightly favours play-based models**, because the targets are play history too. The app's input is play history as well, so it is close to real use. Review-based picks are kept because "games other people vouch for" is a different, useful signal.
4. **ALS is very sensitive to `reg`.** On reviews, reg = 10 gives NDCG@20 0.106 — worse than popularity — and reg = 100 is best; on play history reg = 300 is better. Retune when the data changes (`extensions/tune_als.py`).
5. **Example profiles are made up.** The eight profiles behind *Fill with an example profile* are fictional gamers written by hand (`playstyle/examples.py`), so the repository ships no real user records.

### Character rules

| Character | Steam genres |
|---|---|
| ⚔️ Charger | Action |
| 🧭 Explorer | RPG |
| 🎒 Adventurer | Adventure |
| ♟️ Strategist | Strategy |
| 🏗️ Builder | Simulation |
| ☕ Chiller | Casual |
| 🏁 Racer | Racing, Sports |
| 👑 Guildmaster | Massively Multiplayer |

1. Compress each game's playtime with log(1 + hours) and split it evenly across the characters of its genres.
2. Turn the per-character sums into shares and **divide by the average user's share** (how many times more than average).
3. Among genres that make up at least 10% of your play, the one with the highest ratio is your character.
4. If the runner-up reaches 85% of the top ratio you are a Hybrid; if the last two weeks (≥ 2 h) point elsewhere you get "Lately in ___ mode".

Step 2 is essential. About half of Steam games are Action, so ranking by raw sums would make **89.1% of the 67,971
users Chargers**. With the rule above the split is Charger 16%, Explorer 17%, Adventurer 16%, Strategist 19%, Builder 15%,
Guildmaster 8%, Chiller 6%, Racer 3%, with 22% Hybrids. Indie, Free to Play and Early Access describe how a game is sold,
not how it is played, so they are ignored.

### Classes

Classes depend on **hours actually played** in the character's genres. Thresholds are the top 50% (1st class) and
top 15% (2nd class) among users with the same character, computed by `train.py` and stored in `artifacts/meta.json`:

| Line | 1st / 2nd class threshold (hours) |
|---|---|
| ⚔️ Charger | 330 / 1,300 |
| 🧭 Explorer | 230 / 620 |
| 🎒 Adventurer | 110 / 300 |
| ♟️ Strategist | 210 / 700 |
| 🏗️ Builder | 130 / 610 |
| ☕ Chiller | 27 / 120 |
| 🏁 Racer | 31 / 160 |
| 👑 Guildmaster | 41 / 200 |

Playtime distributions differ hugely by genre (median 330 h for Action, 27 h for Casual), so each line has its own thresholds.

### Feedback logging

👍/👎 on each card and the form at the bottom are appended to `feedback/feedback.jsonl`
(session ID, profile type, recommender, character, game, rank, comment). Steam IDs and libraries are not logged.
Add `?admin=1` to the URL to view and download the log. Streamlit Community Cloud wipes the disk on restart,
so download the log right after a user test.

### Limitations

- The public data ends in 2016, so newer games are not recommended and "last 30 days" means 2016-08-19 to 09-18 (42 games qualify).
- The review-based model has thin data (median of one positive review per author). Candidates are fixed to the 874 games with five or more positive reviews.
- 66 games without store metadata (delisted titles, videos) count toward your history but are never recommended.
- Review highlights come from a keyword dictionary (`config.ASPECTS`), so strengths outside it are missed; 588 of 808 candidates have highlights.

---

## Project structure

```
app.py                      Streamlit app (the whole UI in one file)
playstyle/
  config.py                 paths, model settings, characters and classes  ← change values here
  model.py                  EASE, ALS (fold-in), ItemKNN, popularity
  engine.py                 recommendations + filters + reasons + character (the app's single entry point)
  persona.py                character and class rules
  avatars.py                character images (animated WebP, 2D SVG fallback)
  steam_api.py              Steam profile import (owned games) and review API
  store.py / textstats.py   storage schema; review text -> aspect flags
  feedback.py               feedback log
  examples.py               hand-written example profiles (made-up gamers)
static/characters/          24 characters × (still PNG, idle WebP, gesture WebP)
artifacts/                  sample build: trained models, game table, example profiles  ← what the app reads
scripts/                    download, prepare, train, compare models
extensions/                 Steam review collection, ALS re-tuning, workflow example
tools/cut_sheet.py          character sheet -> 24 animated characters
tools/render3d/             earlier 3D characters (three.js, reference only)
reports/                    model comparison results
tests/                      54 tests (pytest)
docs/                       screenshots and demo GIFs for this README
```

### Retraining

The app reads only `artifacts/`. To rebuild everything from the public data:

```bash
pip install -r requirements-dev.txt
python scripts/download_dataset.py     # download the public datasets (~90 MB, SHA-256 checked)
python scripts/prepare_ucsd.py         # convert to the common schema -> data/processed/
python scripts/train.py                # train both models + build artifacts/ (about 10 s)
python scripts/compare_models.py       # (optional) model comparison -> reports/model_comparison.md, 3-4 min
python scripts/compare_sources.py      # (optional) play vs review (+ Mult-VAE if torch is installed)
pytest -q                              # (optional) 54 tests
```

### Deploying

Push the repository to GitHub and point [Streamlit Community Cloud](https://share.streamlit.io) at `app.py`.
Custom profiles work right away; Steam profiles work with each user's own key.
`.streamlit/config.toml` enables static file serving for the character images.

---

## References

### Data

| Dataset | Provider | Terms | Link |
|---|---|---|---|
| Steam Video Game and Bundle Data (reviews, libraries, game metadata) | McAuley Lab, UC San Diego | No explicit license; citation of the papers below requested | [dataset page](https://cseweb.ucsd.edu/~jmcauley/datasets.html#steam_data) |
| Steam Store Games (Clean dataset) (genres) | Nik Davis | CC BY 4.0 | [Kaggle](https://www.kaggle.com/datasets/nikdavis/steam-store-games), [license](https://creativecommons.org/licenses/by/4.0/) |

Download mirrors used by `scripts/download_dataset.py` (identical files, pinned commits):
[Kipros21/PI01-MLOPS-STEAMGAMES](https://github.com/Kipros21/PI01-MLOPS-STEAMGAMES) and
[jsngn/steam-machine-learning](https://github.com/jsngn/steam-machine-learning).
The datasets are not included in this repository.

### Papers requested by the dataset provider

1. Wang-Cheng Kang, Julian McAuley. **Self-attentive sequential recommendation.** ICDM 2018. [PDF](https://cseweb.ucsd.edu/~jmcauley/pdfs/icdm18.pdf)
2. Mengting Wan, Julian McAuley. **Item recommendation on monotonic behavior chains.** RecSys 2018. [PDF](https://cseweb.ucsd.edu/~jmcauley/pdfs/recsys18b.pdf)
3. Apurva Pathak, Kshitiz Gupta, Julian McAuley. **Generating and personalizing bundle recommendations on Steam.** SIGIR 2017. [PDF](https://cseweb.ucsd.edu/~jmcauley/pdfs/sigir17.pdf)

### Methods (implemented in this project from the papers)

4. Harald Steck. **Embarrassingly Shallow Autoencoders for Sparse Data.** WWW 2019. [arXiv:1905.03375](https://arxiv.org/abs/1905.03375) — play-based recommender (`playstyle/model.py`, `EASE`)
5. Yifan Hu, Yehuda Koren, Chris Volinsky. **Collaborative Filtering for Implicit Feedback Datasets.** ICDM 2008. [DOI:10.1109/ICDM.2008.22](https://doi.org/10.1109/ICDM.2008.22) — review-based recommender and fold-in (`playstyle/model.py`, `ALS`)
6. Dawen Liang, Rahul G. Krishnan, Matthew D. Hoffman, Tony Jebara. **Variational Autoencoders for Collaborative Filtering.** WWW 2018. [arXiv:1802.05814](https://arxiv.org/abs/1802.05814) — comparison experiment only (`scripts/compare_sources.py`)

<details>
<summary><b>BibTeX</b></summary>

```bibtex
@inproceedings{kang2018sasrec,
  title     = {Self-attentive sequential recommendation},
  author    = {Kang, Wang-Cheng and McAuley, Julian},
  booktitle = {IEEE International Conference on Data Mining (ICDM)},
  year      = {2018}
}
@inproceedings{wan2018monotonic,
  title     = {Item recommendation on monotonic behavior chains},
  author    = {Wan, Mengting and McAuley, Julian},
  booktitle = {ACM Conference on Recommender Systems (RecSys)},
  year      = {2018}
}
@inproceedings{pathak2017bundle,
  title     = {Generating and personalizing bundle recommendations on Steam},
  author    = {Pathak, Apurva and Gupta, Kshitiz and McAuley, Julian},
  booktitle = {ACM SIGIR Conference on Research and Development in Information Retrieval},
  year      = {2017}
}
@inproceedings{steck2019ease,
  title     = {Embarrassingly Shallow Autoencoders for Sparse Data},
  author    = {Steck, Harald},
  booktitle = {The World Wide Web Conference (WWW)},
  year      = {2019},
  doi       = {10.1145/3308558.3313710}
}
@inproceedings{hu2008implicit,
  title     = {Collaborative Filtering for Implicit Feedback Datasets},
  author    = {Hu, Yifan and Koren, Yehuda and Volinsky, Chris},
  booktitle = {IEEE International Conference on Data Mining (ICDM)},
  year      = {2008},
  doi       = {10.1109/ICDM.2008.22}
}
@inproceedings{liang2018vae,
  title     = {Variational Autoencoders for Collaborative Filtering},
  author    = {Liang, Dawen and Krishnan, Rahul G. and Hoffman, Matthew D. and Jebara, Tony},
  booktitle = {The World Wide Web Conference (WWW)},
  year      = {2018}
}
```

</details>

### Open-source libraries

| Library | License | Used for |
|---|---|---|
| [Streamlit](https://github.com/streamlit/streamlit) | Apache-2.0 | web app |
| [NumPy](https://github.com/numpy/numpy) | BSD-3-Clause | recommendation math |
| [pandas](https://github.com/pandas-dev/pandas) | BSD-3-Clause | data handling |
| [SciPy](https://github.com/scipy/scipy) | BSD-3-Clause | sparse matrices |
| [PyArrow](https://github.com/apache/arrow) | Apache-2.0 | parquet files |
| [Requests](https://github.com/psf/requests) | Apache-2.0 | Steam API calls |
| [implicit](https://github.com/benfred/implicit) | MIT | ALS training |

Development tools (pytest, Pillow, Playwright, three.js, PyTorch) are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
No source code from other projects was copied into this repository.

### Other sources and tools

- **Steam integration**: [Steam Web API](https://steamcommunity.com/dev), under the [Steam Web API Terms of Use](https://steamcommunity.com/dev/apiterms).
- **Character images**: generated with ChatGPT (OpenAI) and processed by `tools/cut_sheet.py`; used under the [OpenAI Terms of Use](https://openai.com/policies/terms-of-use/).
- **Trademarks**: Steam and the Steam logo are trademarks of Valve Corporation. This project is not affiliated with Valve.

---

## License

The source code is released under the **[MIT License](LICENSE)**, Copyright (c) 2026 Cheolhyeon Kim.

The character images in `static/characters/` (and the screenshots and GIFs that show them) are AI-generated and
**not covered by the MIT license**; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Datasets keep their own terms (see [References](#references)).
