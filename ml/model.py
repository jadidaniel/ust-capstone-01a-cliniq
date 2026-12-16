"""Small neural network giving an ADVISORY 'needs a second look' score. Synthetic data only.

python -m ml.model   -> builds 10,000 synthetic cases, trains on 70%, tests on 30%.
"""
import json
import random

import joblib
from sklearn.metrics import accuracy_score, confusion_matrix, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.config import VAR

FLAGS = ("missing_docs", "side_mismatch", "unknown_provider", "dob_mismatch", "duplicate", "uncovered_dx", "short_therapy")
MODEL = VAR / "risk_model.joblib"
METRICS = VAR / "model_metrics.json"


def features(claim, flags):
    def num(k, default):
        v = claim.get(k, default) if isinstance(claim, dict) else default
        return float(v) if isinstance(v, (int, float)) else float(default)
    typical = 320000 if str(claim.get("cpt")) == "27447" else 18000
    return [float(flags.get(f, 0)) for f in FLAGS] + [
        num("amount", typical) / typical, num("prior_claims_30d", 0), min(num("days_enrolled", 365), 2000) / 365]


def synthetic(n=10000, seed=7):
    rng = random.Random(seed)
    X, y = [], []
    for _ in range(n):
        flags = {f: int(rng.random() < 0.05) for f in FLAGS}
        ratio = rng.lognormvariate(0, 0.3)
        recent = min(int(rng.expovariate(0.9)), 12)
        days = rng.randint(1, 2000)
        # Invented "ground truth": rule problems, or a combination no single rule looks at.
        hidden = (ratio > 1.6) + (recent >= 4) + (days < 45)
        label = int(any(flags.values()) or hidden >= 2)
        if rng.random() < 0.02:
            label = 1 - label  # noise, as real labels are never clean
        X.append([float(flags[f]) for f in FLAGS] + [ratio, float(recent), days / 365])
        y.append(label)
    return X, y


def train():
    X, y = synthetic()
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.30, random_state=7, stratify=y)
    model = make_pipeline(StandardScaler(), MLPClassifier((32, 16), max_iter=300, random_state=7, early_stopping=True))
    model.fit(Xtr, ytr)
    pred = model.predict(Xte)
    tn, fp, fn, tp = (int(v) for v in confusion_matrix(yte, pred).ravel())
    metrics = {"data": "synthetic", "train_cases": len(Xtr), "test_cases": len(Xte),
               "accuracy": round(accuracy_score(yte, pred), 4), "precision": round(precision_score(yte, pred), 4),
               "recall": round(recall_score(yte, pred), 4), "false_alarm_rate": round(fp / (fp + tn), 4),
               "true_ok": tn, "false_alarms": fp, "missed": fn, "caught": tp}
    joblib.dump(model, MODEL)
    METRICS.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def score(claim, flags):
    if not MODEL.exists():
        train()
    return round(float(joblib.load(MODEL).predict_proba([features(claim, flags)])[0][1]), 3)


if __name__ == "__main__":
    print(json.dumps(train(), indent=2))
