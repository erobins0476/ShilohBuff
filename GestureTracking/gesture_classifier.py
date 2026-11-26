"""
Tiny learned classifier for gesture_recognition.py (needs only numpy, which MediaPipe already installs).

It learns from examples YOU record on your own desk, so it sorts out confusable gestures
(Pinch vs Ten, Heart vs Fingertips Touching...) from data instead of hand-tuned thresholds.

How it works: k-nearest-neighbours on standardised landmark features, with REJECTION.
If a hand looks unlike anything you recorded for the winning gesture, the classifier says
"don't know" (None) and the rule-based detector decides instead. Record a label called
"None" (relaxed hands, in-between poses) to teach it what should NOT count.

There is no training step: adding or deleting samples takes effect immediately.
Samples live in a plain JSON file (default: gesture_samples.json).
"""

import json
import os

import numpy as np

STD_FLOOR = 0.15        # features that barely vary are not allowed to dominate the distance
EXCLUDE_NEIGHBOURS = 10 # when measuring a class's spread, ignore samples this close in recording
                        # order (neighbouring video frames are near-duplicates)


class GestureClassifier:
    K = 5
    MIN_CONFIDENCE = 0.6    # share of the (distance-weighted) vote the winner must get
    REJECT_FACTOR = 1.3     # a sample may be this much further than 95% of its own class

    def __init__(self, path="gesture_samples.json"):
        self.path = path
        self.samples = {"hand": {}, "pair": {}}   # kind -> label -> [feature vectors]
        self._models = {}
        self.load()

    # ---------- storage ----------
    def load(self):
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for kind in ("hand", "pair"):
                self.samples[kind] = {k: list(v) for k, v in data.get(kind, {}).items()}
            self._models.clear()
        except (OSError, ValueError) as e:
            print(f"[classifier] could not read {self.path}: {e}")

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.samples, f)
        except OSError as e:
            print(f"[classifier] could not save {self.path}: {e}")

    # ---------- editing ----------
    def add(self, kind, label, vec):
        self.samples[kind].setdefault(label, []).append([round(float(v), 4) for v in vec])
        self._models.pop(kind, None)

    def pop(self, kind, label, n):
        items = self.samples[kind].get(label, [])
        del items[max(0, len(items) - n):]
        self._models.pop(kind, None)

    def delete_label(self, label):
        for kind in ("hand", "pair"):
            self.samples[kind].pop(label, None)
            self._models.pop(kind, None)

    # ---------- info ----------
    def count(self, kind, label):
        return len(self.samples[kind].get(label, []))

    def total(self, label):
        return self.count("hand", label) + self.count("pair", label)

    def has_data(self, kind):
        return any(self.samples[kind].values())

    # ---------- model ----------
    def _fit(self, kind):
        data = {c: v for c, v in self.samples[kind].items() if v}
        if not data:
            return None
        classes = list(data)
        X = np.array([v for c in classes for v in data[c]], dtype=float)
        y = np.array([c for c in classes for _ in data[c]], dtype=object)
        mean = X.mean(axis=0)
        std = np.maximum(X.std(axis=0), STD_FLOOR)
        Xs = (X - mean) / std

        # how spread out is each class? (distance from a sample to its nearest NON-adjacent sample)
        thr = {}
        start = 0
        for c in classes:
            n = len(data[c])
            Xc = Xs[start:start + n]
            start += n
            nearest = []
            for i in range(n):
                d = np.linalg.norm(Xc - Xc[i], axis=1)
                d[max(0, i - EXCLUDE_NEIGHBOURS):i + EXCLUDE_NEIGHBOURS + 1] = np.inf
                if np.isfinite(d.min()):
                    nearest.append(d.min())
            if len(nearest) >= 5:
                thr[c] = float(np.percentile(nearest, 95)) * self.REJECT_FACTOR
            else:
                thr[c] = np.inf     # too few samples to judge: never reject
        return {"mean": mean, "std": std, "Xs": Xs, "y": y, "thr": thr}

    def predict(self, kind, vec):
        """Returns (label, confidence). label is None when unsure or unlike anything recorded."""
        model = self._models.get(kind)
        if model is None:
            model = self._fit(kind)
            if model is None:
                return None, 0.0
            self._models[kind] = model
        x = np.asarray(vec, dtype=float)
        if x.shape[0] != model["mean"].shape[0]:
            return None, 0.0                      # samples recorded with an older feature layout
        x = (x - model["mean"]) / model["std"]
        d = np.linalg.norm(model["Xs"] - x, axis=1)
        k = min(self.K, len(d))
        nearest = np.argpartition(d, k - 1)[:k]
        votes = {}
        for j in nearest:
            votes[model["y"][j]] = votes.get(model["y"][j], 0.0) + 1.0 / (d[j] + 1e-6)
        best = max(votes, key=votes.get)
        confidence = votes[best] / sum(votes.values())
        best_distance = d[model["y"] == best].min()
        if best_distance > model["thr"][best] or confidence < self.MIN_CONFIDENCE:
            return None, float(confidence)
        return str(best), float(confidence)
