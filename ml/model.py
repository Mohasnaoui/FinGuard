"""Reproducible simulation. No real customer data."""

import numpy as np
from sklearn.metrics import average_precision_score, precision_score, recall_score
from xgboost import XGBClassifier

FIELDS = ("ratio", "velocity", "cases", "device")


def dataset(seed, n):
    rng = np.random.default_rng(seed)
    ratio = np.clip(rng.lognormal(0, 1.7, n), 0, 150)
    velocity = rng.poisson(2, n)
    cases = rng.choice([0, 1, 2, 4, 8], n, p=[0.77, 0.12, 0.06, 0.04, 0.01])
    device = rng.binomial(1, 0.18, n)
    logit = (
        -5
        + 1.35 * (ratio >= 8)
        + 1.9 * device
        + 3.9 * (cases >= 2)
        + 1.8 * (velocity >= 5)
        + 1.5 * (device * (ratio >= 8))
    )
    y = rng.binomial(1, 1 / (1 + np.exp(-logit)))
    return np.column_stack((ratio, velocity, cases, device)), y


def train(seed=42):
    x, y = dataset(seed, 30000)
    model = XGBClassifier(
        n_estimators=70, max_depth=3, learning_rate=0.12, random_state=seed, n_jobs=1
    )
    model.fit(x, y)
    test, labels = dataset(2027, 8000)
    prob = model.predict_proba(test)[:, 1]
    return model, {
        "average_precision": float(average_precision_score(labels, prob)),
        "precision": float(precision_score(labels, prob >= 0.595, zero_division=0)),
        "recall": float(recall_score(labels, prob >= 0.595, zero_division=0)),
        "positives": int(labels.sum()),
        "test_size": len(labels),
    }
