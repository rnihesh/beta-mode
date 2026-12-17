"""Train brain/src/beta_brain/data/wording.json on the benchmark's dev split only.

uv run --with scikit-learn python brain/eval/train_wording.py
"""

import json

import numpy as np
from benchmark import load_messages
from beta_brain.text import fold
from beta_brain.wording import PATH, grams, scam_probability
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import SelectKBest, chi2
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import Normalizer

KEEP = 6000
FALSE_ALARMS = 0.015  # allowed on held-back folds of the dev split


def main() -> None:
    rows = load_messages("dev")
    texts = [text for text, _ in rows]
    scam = np.array([label for _, label in rows])
    pipeline = make_pipeline(
        TfidfVectorizer(
            analyzer=lambda t: list(grams(fold(t)).elements()),
            min_df=2,
            sublinear_tf=True,
            norm=None,
        ),
        SelectKBest(chi2, k=KEEP),
        Normalizer(),
        LogisticRegression(C=10, max_iter=3000),
    )
    unseen = cross_val_predict(pipeline, texts, scam, cv=5, method="predict_proba")[:, 1]
    threshold = float(np.quantile(unseen[~scam], 1 - FALSE_ALARMS))
    pipeline.fit(texts, scam)
    words, pick, _, model = (step for _, step in pipeline.steps)
    kept = pick.get_support(indices=True)
    names = words.get_feature_names_out()
    weights = {
        names[i]: [round(float(words.idf_[i]), 4), round(float(w), 4)]
        for i, w in zip(kept, model.coef_[0], strict=True)
    }
    PATH.write_text(
        json.dumps(
            {
                "threshold": round(threshold, 4),
                "bias": round(float(model.intercept_[0]), 4),
                "weights": weights,
            },
            ensure_ascii=False,
        )
        + "\n"
    )
    theirs = pipeline.predict_proba(texts)[:, 1]
    gap = max(abs(scam_probability(t) - p) for t, p in zip(texts, theirs, strict=True))
    print(f"{len(weights)} letter groups, threshold {threshold:.2f}, largest gap {gap:.5f}")


if __name__ == "__main__":
    main()
