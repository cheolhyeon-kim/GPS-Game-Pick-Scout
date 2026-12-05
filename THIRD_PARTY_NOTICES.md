# Third-party notices

Everything this project uses that was made by someone else, and under what terms.
No source code from other projects was copied into this repository; the recommendation
algorithms were implemented from the papers listed in the README.

## Libraries

| Library | License | Used for |
|---|---|---|
| [Streamlit](https://github.com/streamlit/streamlit) | Apache-2.0 | web app |
| [NumPy](https://github.com/numpy/numpy) | BSD-3-Clause | recommendation math |
| [pandas](https://github.com/pandas-dev/pandas) | BSD-3-Clause | data handling |
| [SciPy](https://github.com/scipy/scipy) | BSD-3-Clause | sparse matrices; connected components in `tools/cut_sheet.py` |
| [PyArrow](https://github.com/apache/arrow) | Apache-2.0 | parquet files |
| [Requests](https://github.com/psf/requests) | Apache-2.0 | Steam API calls |
| [implicit](https://github.com/benfred/implicit) | MIT | ALS training (training scripts only) |
| [pytest](https://github.com/pytest-dev/pytest) | MIT | tests (development) |
| [Pillow](https://github.com/python-pillow/Pillow) | MIT-CMU | cutting the character sheet, animated WebP (`tools/cut_sheet.py`, development) |
| [Playwright](https://github.com/microsoft/playwright-python) | Apache-2.0 | screenshots, demo recordings, 3D rendering (development) |
| [three.js](https://github.com/mrdoob/three.js) | MIT | earlier 3D characters (`tools/render3d`, development, reference only) |
| [PyTorch](https://github.com/pytorch/pytorch) | BSD-3-Clause | deep-learning comparison (`scripts/compare_sources.py`, optional) |

## Data

| Source | Rights / terms | How it is used |
|---|---|---|
| [Steam Video Game and Bundle Data](https://cseweb.ucsd.edu/~jmcauley/datasets.html#steam_data) (McAuley Lab, UC San Diego) | No explicit license on the dataset page; the authors ask users to cite their papers (below) | Model training. Not included in this repository |
| [Steam Store Games (Clean dataset)](https://www.kaggle.com/datasets/nikdavis/steam-store-games) (Nik Davis) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) — attribution | Filling in genres for games missing from the UCSD metadata; names, genres and release dates of the games in the extension demo |
| Steam Web API (owned games, playtime) | Valve; [Steam Web API Terms of Use](https://steamcommunity.com/dev/apiterms) | Optional Steam profile import in the app |

### About the UCSD Steam data

- **Provider**: McAuley Lab (Prof. Julian McAuley), UC San Diego — https://cseweb.ucsd.edu/~jmcauley/datasets.html#steam_data
- **License**: the dataset page states no license, copyright notice or usage restriction; it only asks users to cite the relevant papers. We cite all three.
- **Underlying rights**: the review texts belong to their authors, and the game and play records were collected from Steam (Valve). The lab collected and released them for research; it did not acquire those rights.
- **What this project does**
  - Neither the raw files nor the processed dataset (`data/processed/`) are committed (`.gitignore`). `scripts/download_dataset.py` downloads them and checks SHA-256.
  - The files are downloaded from public GitHub repositories that host identical copies (pinned commits):
    [Kipros21/PI01-MLOPS-STEAMGAMES](https://github.com/Kipros21/PI01-MLOPS-STEAMGAMES) (UCSD files) and
    [jsngn/steam-machine-learning](https://github.com/jsngn/steam-machine-learning) (`steam.csv`).
    They are download mirrors only; the citation stays with the original providers.
  - Review text is never stored or shown; only 0/1 "mentions this aspect" flags are counted.
  - User IDs are replaced with salted hashes.
  - The repository contains only what this project derived: trained model weights (`artifacts/model_*.npz`), the candidate game list (names, genres, prices; `artifacts/games.parquet`) and eight example profiles that are **made up by hand** (`playstyle/examples.py` → `artifacts/sample_users.json`), so no user records from the dataset are shipped.
- Commercial use would require checking the terms of McAuley Lab and Valve separately. This project is a non-commercial course project.

Citations requested by the dataset provider:

- Wang-Cheng Kang, Julian McAuley. Self-attentive sequential recommendation. ICDM 2018. https://cseweb.ucsd.edu/~jmcauley/pdfs/icdm18.pdf
- Mengting Wan, Julian McAuley. Item recommendation on monotonic behavior chains. RecSys 2018. https://cseweb.ucsd.edu/~jmcauley/pdfs/recsys18b.pdf
- Apurva Pathak, Kshitiz Gupta, Julian McAuley. Generating and personalizing bundle recommendations on Steam. SIGIR 2017. https://cseweb.ucsd.edu/~jmcauley/pdfs/sigir17.pdf

## Extension demo data

- The extension demo shown in the README (`docs/demo_update.gif`) was recorded with a model retrained by `extensions/demo_update.py` on **simulated reviews and playtime**. It is not real Steam user data, and the demo model (`artifacts_demo/`) is not included in this repository. Only the game names, genres and release dates come from Steam Store Games (CC BY 4.0).
- No data collected from Steam is included in this repository. `extensions/collect_reviews.py` lets users collect it themselves with their own API key; keep such data private.

## Character images

- The images in `static/characters/` were cut from a **character sheet generated with OpenAI ChatGPT image generation**, with backgrounds removed and idle/gesture animation added by `tools/cut_sheet.py`. They are not hand-drawn.
- Under the [OpenAI Terms of Use](https://openai.com/policies/terms-of-use/), rights in generated output are assigned to the user who created it. Because copyright protection of AI-generated images is unsettled, these images are **excluded from the MIT license** of this repository; their use follows the OpenAI Terms of Use.
- The 2D fallback drawings (`playstyle/avatars.py`) and the earlier 3D models (`tools/render3d/`) were made for this project and are MIT-licensed.

## Not used

- **Existing game characters**: none.
- **Store header images**: off by default (`config.SHOW_STORE_IMAGES = False`); they belong to each publisher. A colour card with the game's title is shown instead.
- **Steam / Valve logos**: not used. The app shows an unofficial-project notice and a trademark notice.
- **Review text**: never stored or displayed.
