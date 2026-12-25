"""Non-neural families, plus the currently served recipe as reference."""

from __future__ import annotations

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, SplineTransformer, StandardScaler

from experiments.common import add_features, categorical_columns, numeric_columns

FAMILIES = ["logreg_spline", "extra_trees", "lightgbm", "xgboost", "catboost"]


def served_model():
    """Same recipe as notebook 10: tuned LightGBM + sigmoid calibration."""
    import joblib
    from lightgbm import LGBMClassifier
    from sklearn.base import clone
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.pipeline import Pipeline

    from experiments.common import ROOT

    raw = joblib.load(ROOT / "artifacts" / "selected_lightgbm_pipeline.joblib")
    params = {**raw.named_steps["model"].get_params(), "random_state": 42,
              "deterministic": True, "force_col_wise": True, "n_jobs": 1, "verbose": -1}
    return Pipeline([
        ("preprocessor", clone(raw.named_steps["preprocessor"])),
        ("classifier", CalibratedClassifierCV(LGBMClassifier(**params), method="sigmoid", cv=3)),
    ])


def sample_config(family: str, rng: np.random.Generator) -> dict:
    pick = lambda options: options[rng.integers(len(options))]
    config = {"engineered": bool(pick([0, 1]))}
    if family == "logreg_spline":
        config.update(C=pick([0.01, 0.03, 0.1, 0.3, 1.0]), n_knots=pick([4, 6, 10]))
    elif family == "extra_trees":
        config.update(min_samples_leaf=pick([3, 5, 10, 20]), max_features=pick([0.2, 0.4, 0.7]))
    else:
        config.update(lr=pick([0.02, 0.04, 0.08]), depth=pick([2, 3, 4, 6]),
                      subsample=pick([0.6, 0.8, 1.0]), colsample=pick([0.3, 0.5, 0.8]),
                      l2=pick([1.0, 5.0, 20.0]))
    return config


def fit_predict(family, config, X_fit, y_fit, X_val, y_val, X_out, seed):
    frames = [add_features(X, config["engineered"]) for X in (X_fit, X_val, X_out)]
    num, cat = numeric_columns(config["engineered"]), categorical_columns(frames[0])

    if family == "catboost":
        from catboost import CatBoostClassifier
        frames = [f.astype({c: str for c in cat}) for f in frames]
        model = CatBoostClassifier(
            iterations=2000, learning_rate=config["lr"], depth=config["depth"],
            l2_leaf_reg=config["l2"], subsample=config["subsample"], rsm=config["colsample"],
            bootstrap_type="Bernoulli", cat_features=cat, random_seed=seed, thread_count=1,
            verbose=False, allow_writing_files=False, early_stopping_rounds=60)
        model.fit(frames[0], y_fit, eval_set=(frames[1], y_val))
        return tuple(model.predict_proba(f)[:, 1] for f in frames[1:])

    numeric = (make_pipeline(StandardScaler(),
                             SplineTransformer(n_knots=config["n_knots"], knots="quantile"))
               if family == "logreg_spline" else "passthrough")
    encoder = ColumnTransformer([
        ("num", numeric, num),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat)])
    fit, val, out = encoder.fit_transform(frames[0]), *map(encoder.transform, frames[1:])

    if family == "logreg_spline":
        model = LogisticRegression(C=config["C"], max_iter=5000).fit(fit, y_fit)
    elif family == "extra_trees":
        from sklearn.ensemble import ExtraTreesClassifier
        model = ExtraTreesClassifier(
            400, min_samples_leaf=config["min_samples_leaf"],
            max_features=config["max_features"], random_state=seed, n_jobs=1).fit(fit, y_fit)
    elif family == "lightgbm":
        from lightgbm import LGBMClassifier, early_stopping
        model = LGBMClassifier(
            n_estimators=2000, learning_rate=config["lr"], max_depth=config["depth"],
            num_leaves=2 ** config["depth"], subsample=config["subsample"], subsample_freq=1,
            colsample_bytree=config["colsample"], reg_lambda=config["l2"], random_state=seed,
            deterministic=True, force_col_wise=True, n_jobs=1, verbose=-1)
        model.fit(fit, y_fit, eval_X=(val,), eval_y=(y_val,), eval_metric="binary_logloss",
                  callbacks=[early_stopping(60, verbose=False)])
    elif family == "xgboost":
        from xgboost import XGBClassifier
        model = XGBClassifier(
            n_estimators=2000, learning_rate=config["lr"], max_depth=config["depth"],
            subsample=config["subsample"], colsample_bytree=config["colsample"],
            reg_lambda=config["l2"], random_state=seed, n_jobs=1, early_stopping_rounds=60,
            eval_metric="logloss")
        model.fit(fit, y_fit, eval_set=[(val, y_val)], verbose=False)
    else:
        raise ValueError(family)
    return model.predict_proba(val)[:, 1], model.predict_proba(out)[:, 1]
