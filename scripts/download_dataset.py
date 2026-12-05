"""Download the public datasets -> data/raw/ucsd/

1) UCSD Steam Video Game and Bundle Data (McAuley Lab)
      59,305 reviews · 5,153,209 library rows · 88,310 users (Australian users, up to 2016-09)
      Original: https://cseweb.ucsd.edu/~jmcauley/datasets.html#steam_data
      Cite: Kang & McAuley (ICDM 2018), Wan & McAuley (RecSys 2018), Pathak et al. (SIGIR 2017)
2) steam.csv from Steam Store Games (Nik Davis, Kaggle, CC BY 4.0)
      Used only to fill genres for games missing from 1) (Dota 2, Skyrim, ...).

Files are fetched from public GitHub repositories that host the same files (pinned commits) and verified with SHA-256.

Usage
    python scripts/download_dataset.py
"""
from __future__ import annotations

import argparse
import hashlib
import urllib.request
from pathlib import Path

UCSD = "https://raw.githubusercontent.com/Kipros21/PI01-MLOPS-STEAMGAMES/d3a5b08a250f8cd89f2497bd116abdef84bb005e/Dataset"
STORE = "https://raw.githubusercontent.com/jsngn/steam-machine-learning/217a3316624c035ad0c5b0e6eef279a09ec382ed"
FILES = {
    "user_reviews.json.gz": (f"{UCSD}/user_reviews.json.gz",
                             "5b2add001792abf44e172485987e934e4ad719887b74dbe2ca30422390bf6dfc"),
    "users_items.json.gz": (f"{UCSD}/users_items.json.gz",
                            "44e0569ebb312ee73ad400a83ca478678aea0e5668cdd77b1c5ba8a74fd5667b"),
    "steam_games.json.gz": (f"{UCSD}/steam_games.json.gz",
                            "db86f97d3fe534e1de108fcf79e7e36f378cc64af903c6ad9c478ef668f74241"),
    "steam.csv": (f"{STORE}/steam.csv",
                  "783087562c9bab27faf7c4c1c8040269489ab2fc2054549971be01eb6c007f99"),
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=Path("data/raw/ucsd"))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in FILES.items():
        path = args.out / name
        if not (path.exists() and sha256(path) == digest):
            print(f"Downloading: {name}")
            urllib.request.urlretrieve(url, path)
        if sha256(path) != digest:
            raise SystemExit(f"Checksum mismatch: {name} — the file changed or the download was cut off.")
        print(f"Verified: {name} ({path.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
