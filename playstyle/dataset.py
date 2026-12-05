"""interactions table -> training coordinates (COO) and the catalog."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import config
from .store import playtime_hours


@dataclass
class TrainSet:
    users: np.ndarray  # user index (0..n_users-1)
    items: np.ndarray  # game index (0..n_items-1)
    hours: np.ndarray  # hours played
    n_users: int
    appids: np.ndarray  # game index -> appid (catalog)

    @property
    def n_items(self) -> int:
        return len(self.appids)

    def fit_args(self):
        return self.users, self.items, self.hours, self.n_users, self.n_items


def build_trainset(inter: pd.DataFrame, min_item_pos: int = config.MIN_ITEM_POS,
                   min_user_pos: int = config.MIN_USER_POS) -> TrainSet:
    """Keep positive reviews and drop games/reviewers with too few reviews, then build coordinates."""
    pos = inter[inter.voted_up]
    while True:  # filtering one side shrinks the other, so repeat until nothing changes
        before = len(pos)
        item_counts = pos.appid.value_counts()
        pos = pos[pos.appid.isin(item_counts[item_counts >= min_item_pos].index)]
        user_counts = pos.user.value_counts()
        pos = pos[pos.user.isin(user_counts[user_counts >= min_user_pos].index)]
        if len(pos) == before:
            break

    appids = np.sort(pos.appid.unique())
    items = np.searchsorted(appids, pos.appid.to_numpy())
    users, uniques = pd.factorize(pos.user)
    return TrainSet(users.astype(np.int32), items.astype(np.int32), playtime_hours(pos),
                    len(uniques), appids.astype(np.int64))
