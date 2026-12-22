"""Puts the real M3 models inside docs/methods_demo.html.

Trains the same three models as notebooks/M3_models.ipynb on the same train rows,
and rewrites the /*DATA*/.../*END*/ block of the page: vocabulary, weights, trees,
keyword lists and the 102 test places with each method's Python answer. The page
then runs every method in the browser, with no server.

Usage: python scripts/build_methods_demo.py
"""
import json
import os
import re
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB

import keyword_rule as kr
from m3_split import train_test_mask

warnings.filterwarnings("ignore")
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PAGE = os.path.join(ROOT, "docs", "methods_demo.html")
Y = "Primary_Category"


def ints(a, scale):
    return np.round(np.asarray(a) * scale).astype(int).tolist()


def export_tree(tree):
    """[feature, threshold, left, right, class shares of each leaf]"""
    leaf = tree.children_left == -1
    share = tree.value[:, 0, :]
    share = share / share.sum(axis=1, keepdims=True)
    return [np.where(leaf, -1, tree.feature).tolist(),
            [0 if l else round(float(t), 7) for t, l in zip(tree.threshold, leaf)],
            tree.children_left.tolist(), tree.children_right.tolist(),
            [[round(float(v), 4) for v in s] if l else 0 for s, l in zip(share, leaf)]]


def main():
    df = pd.read_csv(os.path.join(ROOT, "data", "v0.2", "recircle_dataset_v0.2.csv"), encoding="utf-8-sig")
    parts = [df[c].fillna("") for c in ("Name", "Description_ML", "Services")]
    df["text"] = parts[0] + " | " + parts[1] + " | " + parts[2]
    is_train, is_test = train_test_mask(df)
    train, test = df[is_train], df[is_test]

    tfidf = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=2)
    A, B = tfidf.fit_transform(train["text"]), tfidf.transform(test["text"])
    lr = LogisticRegression(max_iter=2000, C=5, class_weight="balanced").fit(A, train[Y])
    nb = ComplementNB().fit(A, train[Y])
    rf = RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=0).fit(A, train[Y])
    classes = lr.classes_.tolist()
    assert classes == nb.classes_.tolist() == rf.classes_.tolist()

    majority = train[Y].value_counts().index[0]
    answers = {"base": [majority] * len(test), "rule": kr.predict(test)[0],
               "lr": lr.predict(B), "nb": nb.predict(B), "rf": rf.predict(B)}
    code = {c: i for i, c in enumerate(classes)}
    places = []
    for i, (rid, name, text, y) in enumerate(zip(test["Record_ID"], test["Name"], test["text"], test[Y])):
        places.append({"id": rid, "name": name, "text": re.sub(r"[\s|]+$", "", text), "y": code[y],
                       "py": [code[answers[m][i]] for m in ("base", "rule", "lr", "nb", "rf")]})
    data = {
        "classes": classes, "train": [int((train[Y] == c).sum()) for c in classes],
        "keywords": kr.KEYWORDS, "priority": kr.PRIORITY, "fallback": kr.FALLBACK,
        "vocab": sorted(tfidf.vocabulary_, key=tfidf.vocabulary_.get), "idf": ints(tfidf.idf_, 1e6),
        "lr": [ints(w, 1e4) for w in lr.coef_], "lr0": ints(lr.intercept_, 1e4),
        "nb": [ints(w, 1e4) for w in nb.feature_log_prob_],
        "rf": [export_tree(t.tree_) for t in rf.estimators_], "places": places,
    }
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    with open(PAGE, encoding="utf-8") as f:
        html = f.read()
    html, n = re.subn(r"/\*DATA\*/.*?/\*END\*/", lambda m: "/*DATA*/" + blob + "/*END*/", html, flags=re.S)
    assert n == 1, "DATA block not found"
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    print("correct on test:", {m: int((np.asarray(p) == test[Y].values).sum()) for m, p in answers.items()},
          "| page size: %d KB" % (os.path.getsize(PAGE) // 1024))


if __name__ == "__main__":
    main()
