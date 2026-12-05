"""Project-wide settings: paths, hyperparameters and the play-style characters.

Change values here and nowhere else.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
ARTIFACT_DIR = ROOT / "artifacts"
FEEDBACK_DIR = ROOT / "feedback"

# ---------------------------------------------------------------- copyright / display
# Store header images (header.jpg) belong to each game's publisher, so they are off by default.
# When off, a colour card made from the game's name is shown instead.
SHOW_STORE_IMAGES = False

# ---------------------------------------------------------------- data filters
MIN_ITEM_POS = 5        # only games with at least this many positive reviews become candidates (catalog)
MIN_USER_POS = 2        # only reviewers with at least this many positive reviews are used for training
RECENT_DAYS = 30        # length of the "rated well in the last 30 days" window
RECENT_MIN_REVIEWS = 3  # a game needs at least this many reviews in the window to count as "recently rated"
RECENT_MIN_RATIO = 0.8  # positive share required in the recent window

# ---------------------------------------------------------------- models
# Chosen with scripts/compare_models.py (see reports/model_comparison.md).
# Note: the best ALS `reg` depends heavily on data size. If the data changes a lot
# (e.g. public dataset -> data collected through the API), rerun compare_models.py.
# Two recommenders the user can pick in the app
# (comparison: reports/model_comparison.md, reports/play_vs_review.md).
RECOMMENDERS: dict[str, dict] = {
    "play": {   # play-based: trained on other users' libraries (games played for 1 h or more)
        "label": "Play-based", "model": "ease", "params": {"lam": 300.0, "input_mode": "binary"},
        "source": "libraries", "min_minutes": 60,
        "desc": "Learns from what tens of thousands of other players actually played. Most accurate in our tests.",
    },
    "review": {  # review-based: positive reviews only, confidence = 1 + alpha * log1p(playtime)
        "label": "Review-based", "model": "als", "params": {"factors": 128, "reg": 100.0, "alpha": 5.0},
        "source": "reviews",
        "desc": "Learns from games that reviewers marked as Recommended. Favours games people actively vouch for.",
    },
}
DEFAULT_RECOMMENDER = "play"
# Older single-model settings (used by extensions/tune_als.py and others)
MODEL_NAME = RECOMMENDERS["review"]["model"]
MODEL_PARAMS = RECOMMENDERS["review"]["params"]
PRIOR_BETA = 0.0   # popularity weight added to scores. + pushes toward hits, - toward lesser-known games.
                   # In our comparison +0.1 only helped at guessing obvious hits, so it stays at 0.

# Default hours used when a game is picked without a playtime
MANUAL_HOURS = 20.0
MANUAL_HOURS_HEAVY = 150.0

# ---------------------------------------------------------------- characters
# In `reason`, {game} is the user's own game that drove the pick and {played} is a phrase
# such as "put 120 hours into" or "loved".
# Steam store genre -> character. Indie / Free to Play / Early Access describe how a game is
# sold, not how it is played, so they are left out of the character calculation.
PERSONAS: dict[str, dict] = {
    "charger": {
        "name": "Charger", "emoji": "⚔️", "genres": ["Action"], "color": "#FF6B5E",
        "desc": "Hands move before the brain does. A game needs gunfire and impact.",
        "reason": "You {played} “{game}”? Then charge straight into this one!",
        "lens": "I only brought games where you hit hard and hit fast!",
    },
    "explorer": {
        "name": "Explorer", "emoji": "🧭", "genres": ["RPG"], "color": "#B690F0",
        "desc": "Can't stand an unexplored corner of the map. Loves watching levels and lore pile up.",
        "reason": "You {played} “{game}”? You'll want to search every corner of this world too.",
        "lens": "I picked worlds you can sink hundreds of hours into.",
    },
    "adventurer": {
        "name": "Adventurer", "emoji": "🎒", "genres": ["Adventure"], "color": "#FF9F45",
        "desc": "Follows the story wherever it leads. Has to see the ending.",
        "reason": "You {played} “{game}”? You'll see this journey through to the end, too.",
        "lens": "I packed games with a story and a journey.",
    },
    "strategist": {
        "name": "Strategist", "emoji": "♟️", "genres": ["Strategy"], "color": "#7AA7FF",
        "desc": "Always one move ahead. 'Just one more turn' until sunrise.",
        "reason": "You {played} “{game}”? This board is worth calculating, too.",
        "lens": "Only games you win with your head made the cut.",
    },
    "builder": {
        "name": "Builder", "emoji": "🏗️", "genres": ["Simulation"], "color": "#D9B27C",
        "desc": "Has to build it and run it. Finds joy in an efficient layout.",
        "reason": "You {played} “{game}”? You'll love stacking things up here, too.",
        "lens": "I brought games where you build, run and manage.",
    },
    "chiller": {
        "name": "Chiller", "emoji": "☕", "genres": ["Casual"], "color": "#6FD3A0",
        "desc": "Plays games to unwind. Switch on, smile, switch off.",
        "reason": "You {played} “{game}”? This one's just as easy to relax with~",
        "lens": "I gathered games you can pick up with zero pressure~",
    },
    "racer": {
        "name": "Racer", "emoji": "🏁", "genres": ["Racing", "Sports"], "color": "#5CC8F5",
        "desc": "Lives for records and rivals. Runs the same track again to shave off 0.1 seconds.",
        "reason": "You {played} “{game}”? Then it's full throttle on this one!",
        "lens": "Only games with speed and a scoreboard made the starting grid!",
    },
    "guildmaster": {
        "name": "Guildmaster", "emoji": "👑", "genres": ["Massively Multiplayer"], "color": "#F5C84B",
        "desc": "More people, more fun. Says hi to everyone on login.",
        "reason": "You {played} “{game}”? You'll be rallying a crew here, too.",
        "lens": "These games shine brightest with a crowd.",
    },
}

# ---------------------------------------------------------------- class changes (growth tiers)
# Each character goes Base -> 1st class -> 2nd class, based on hours actually played in its genre.
TIER_LABELS = ["Base", "1st class", "2nd class"]
TIER_NAMES: dict[str, list[str]] = {
    "charger": ["Recruit", "Charger", "Warlord"],
    "explorer": ["Apprentice Explorer", "Explorer", "Legendary Pathfinder"],
    "adventurer": ["Wanderer", "Adventurer", "Legendary Hero"],
    "strategist": ["Aide", "Strategist", "Grand Tactician"],
    "builder": ["Apprentice Carpenter", "Builder", "City Planner"],
    "chiller": ["Stroller", "Chiller", "Zen Master"],
    "racer": ["Rookie Driver", "Racer", "Champion"],
    "guildmaster": ["Guild Member", "Guildmaster", "Alliance Leader"],
}
# Thresholds = top 50% / top 15% of playtime among users with the same character.
# train.py recomputes them from the library table and stores them in meta.json. The values below
# are the fallback when that table is missing (computed from 67,971 users in the public data).
TIER_QUANTILES = (0.50, 0.85)
DEFAULT_TIER_HOURS: dict[str, list[float]] = {
    "charger": [330, 1300], "explorer": [230, 620], "adventurer": [110, 300], "strategist": [210, 700],
    "builder": [130, 610], "chiller": [27, 120], "racer": [31, 160], "guildmaster": [41, 200],
}

GENRE_TO_PERSONA: dict[str, str] = {
    g: key for key, p in PERSONAS.items() for g in p["genres"]
}

MIXED_RATIO = 0.85          # hybrid if the runner-up scores at least this share of the top character
RECENT_MODE_MIN_HOURS = 2.0  # "lately in ___ mode" needs at least this many hours in the last 2 weeks
PERSONA_MIN_GAMES = 1        # minimum number of played games to assign a character

# ---------------------------------------------------------------- review highlights (aspect dictionary)
# Review text is never stored or shown; we only count how many reviews mention each aspect.
ASPECTS: dict[str, list[str]] = {
    "Story": ["story", "plot", "narrative", "storyline", "writing", "lore"],
    "Graphics": ["graphics", "visuals", "beautiful", "gorgeous", "art style", "stunning"],
    "Music & sound": ["soundtrack", "music", "ost", "sound design", "voice acting"],
    "Co-op & multiplayer": ["co-op", "coop", "multiplayer", "with friends", "friends", "pvp"],
    "Combat": ["combat", "gunplay", "shooting", "fighting", "boss", "bosses"],
    "Puzzles": ["puzzle", "puzzles"],
    "Strategy": ["strategy", "strategic", "tactics", "tactical", "management"],
    "Exploration & open world": ["open world", "exploration", "explore", "exploring", "sandbox"],
    "Building & crafting": ["build", "building", "crafting", "craft", "construction"],
    "Humour": ["funny", "hilarious", "humor", "humour", "comedy"],
    "Atmosphere": ["atmosphere", "atmospheric", "immersive", "immersion", "scary", "creepy"],
    "Challenge": ["difficult", "challenging", "challenge", "hardcore", "punishing"],
    "Value for money": ["worth", "cheap", "price", "sale", "bargain"],
    "Replayability": ["replay", "replayability", "replayable", "addictive", "addicting", "content"],
    "Mods & customisation": ["mods", "mod", "workshop", "modding", "customization"],
    "Relaxing": ["relaxing", "relax", "chill", "cute", "casual"],
}
SUMMARY_MIN_REVIEWS = 8   # build a summary only when at least this many positive reviews have text
SUMMARY_MIN_SHARE = 0.08  # minimum share of reviews mentioning an aspect
