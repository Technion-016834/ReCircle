"""Trains the model chosen in M3 and saves it for the Streamlit app.

Same split, same Pipeline and same settings as notebooks/M3_models.ipynb:
TF-IDF on 2-4 letter sequences + Logistic Regression, fitted on the train rows only,
so the test results in reports/m3/ describe exactly the saved model.

The confidence threshold is also chosen here, on train only: the lowest one (steps
of 0.05) at which at least 98% of the places above it are classified correctly,
in 5 repeats of grouped 5-fold cross-validation. The test set is only reported.

Writes model/pipeline.joblib and model/model_info.json.
Run it with the versions in requirements.txt: python scripts/train_pipeline.py
"""
import json
import os

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from m3_split import grouped_folds, make_groups, train_test_mask

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
Y = "Primary_Category"
TARGET_PRECISION = 0.98


def make_pipeline():
    tfidf = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=2)
    return Pipeline([("prepare", ColumnTransformer([("text", tfidf, "text")])),
                     ("model", LogisticRegression(max_iter=2000, C=5, class_weight="balanced"))])


def confidence(pipeline, rows):
    """(is the top answer right?, its probability) per row"""
    p = pipeline.predict_proba(rows)
    return pipeline.classes_[p.argmax(axis=1)] == rows[Y].values, p.max(axis=1)


def choose_threshold(train, groups):
    right, sure = [], []
    for seed in range(5):
        fold = grouped_folds(train[Y], groups, 5, seed)
        for k in range(5):
            r, s = confidence(make_pipeline().fit(train[fold != k], train.loc[fold != k, Y]), train[fold == k])
            right.append(r)
            sure.append(s)
    right, sure = np.concatenate(right), np.concatenate(sure)
    for t in np.arange(0.2, 1, 0.05).round(2):
        above = sure >= t
        print("threshold %.2f: %.1f%% of train places above it, %.1f%% of them right"
              % (t, 100 * above.mean(), 100 * right[above].mean()))
        if right[above].mean() >= TARGET_PRECISION:
            return float(t)
    raise ValueError("no threshold reaches the target")


def main():
    df = pd.read_csv(os.path.join(ROOT, "data", "v0.2", "recircle_dataset_v0.2.csv"), encoding="utf-8-sig")
    df["text"] = df["Name"].fillna("") + " | " + df["Description_ML"].fillna("") + " | " + df["Services"].fillna("")
    is_train, is_test = train_test_mask(df)
    train, test = df[is_train].reset_index(drop=True), df[is_test].reset_index(drop=True)

    threshold = choose_threshold(train, make_groups(df)[is_train])
    pipeline = make_pipeline().fit(train[["text"]], train[Y])
    right, sure = confidence(pipeline, test)
    above = sure >= threshold
    info = {
        "sklearn": sklearn.__version__, "train_rows": len(train), "test_rows": len(test),
        "test_correct": int(right.sum()), "threshold": threshold,
        "test_above_threshold": int(above.sum()), "test_wrong_above_threshold": int((above & ~right).sum()),
        "test_ids": test["Record_ID"].tolist(),
    }
    os.makedirs(os.path.join(ROOT, "model"), exist_ok=True)
    joblib.dump(pipeline, os.path.join(ROOT, "model", "pipeline.joblib"), compress=3)
    with open(os.path.join(ROOT, "model", "model_info.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print({k: v for k, v in info.items() if k != "test_ids"})


if __name__ == "__main__":
    main()
