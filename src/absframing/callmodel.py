"""Expected-call model: P(umpire calls a strike) from pitch location and context.

Fit separately for each season, on the umpire's initial call, so a catcher is
measured against the zone that season's umpires actually called.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

FEATURES = ["plate_x", "z_rel", "balls", "strikes", "stand_r", "p_throws_r"]


def _design(df: pd.DataFrame) -> pd.DataFrame:
    X = pd.DataFrame(index=df.index)
    # Mirror horizontal location so the model sees inside/outside the same way
    # for both batter sides.
    X["plate_x"] = np.where(df["stand"].eq("L"), -df["plate_x"], df["plate_x"])
    X["z_rel"] = df["z_rel"]
    X["balls"] = df["balls"]
    X["strikes"] = df["strikes"]
    X["stand_r"] = df["stand"].eq("R").astype(int)
    X["p_throws_r"] = df["p_throws"].eq("R").astype(int)
    return X[FEATURES]


def fit(df: pd.DataFrame, seed: int = 0) -> HistGradientBoostingClassifier:
    model = HistGradientBoostingClassifier(
        max_iter=300, learning_rate=0.08, max_leaf_nodes=31,
        min_samples_leaf=200, l2_regularization=1.0, random_state=seed,
    )
    model.fit(_design(df), df["call_initial"])
    return model


def predict(model, df: pd.DataFrame) -> np.ndarray:
    return model.predict_proba(_design(df))[:, 1]


def add_expected_call(df: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """Add ``p_strike`` using a model fit within each season.

    Two-fold cross-fitting by game keeps a game's own pitches out of the model
    that grades them. The same catcher's other games are still in the training
    half, so a catcher has a small influence on their own expectation.
    """
    out = []
    for _, season in df.groupby("game_year"):
        season = season.copy()
        fold = (season["game_pk"].astype("int64") % 2).to_numpy()
        p = np.empty(len(season))
        for k in (0, 1):
            m = fit(season.loc[fold != k], seed=seed)
            p[fold == k] = predict(m, season.loc[fold == k])
        season["p_strike"] = p
        out.append(season)
    return pd.concat(out).sort_index()
