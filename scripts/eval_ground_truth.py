"""Scores the M3 methods on the test set against the human labels.

The target the models were trained on is Primary_Category. This compares the
same predictions with the labels a person gave each place
(data/ground_truth/ground_truth_v0.2.csv). Nothing is trained or tuned here.
NOT_SUSTAINABLE is a human answer that no method can give, so it counts as an error.

Writes reports/m3/test_vs_human.csv and reports/m3/test_human_disagreements.csv.
Run it with the versions in requirements.txt: python scripts/eval_ground_truth.py
"""
import json
import os

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, cohen_kappa_score, f1_score

import keyword_rule

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "reports", "m3")


def main():
    df = pd.read_csv(os.path.join(ROOT, "data", "v0.2", "recircle_dataset_v0.2.csv"), encoding="utf-8-sig")
    human = pd.read_csv(os.path.join(ROOT, "data", "ground_truth", "ground_truth_v0.2.csv"), encoding="utf-8-sig")
    with open(os.path.join(ROOT, "model", "model_info.json"), encoding="utf-8") as f:
        test_ids = json.load(f)["test_ids"]
    df["text"] = df["Name"].fillna("") + " | " + df["Description_ML"].fillna("") + " | " + df["Services"].fillna("")
    test = df[df["Record_ID"].isin(test_ids)].merge(human, on="Record_ID", how="left", validate="one_to_one")
    test = test.reset_index(drop=True)
    assert test["True_Category"].notnull().all(), "test places without a human label"
    test = test[test["True_Category"] != "UNSURE"].reset_index(drop=True)
    y, rich = test["True_Category"], test["Text_Quality"].str.startswith("rich")

    model = joblib.load(os.path.join(ROOT, "model", "pipeline.joblib"))
    answers = {
        "Primary_Category (label used for training)": test["Primary_Category"],
        "Baseline: always REPAIR": pd.Series("REPAIR", index=test.index),
        "Keyword rule": pd.Series(keyword_rule.predict(test)[0], index=test.index),
        "Logistic Regression": pd.Series(model.predict(test[["text"]]), index=test.index),
    }
    rows = []
    for name, p in answers.items():
        rows.append({
            "method": name, "places": len(y), "correct": int((p == y).sum()),
            "accuracy": accuracy_score(y, p),
            "macro_F1": f1_score(y, p, average="macro", labels=sorted(y.unique()), zero_division=0),
            "kappa": cohen_kappa_score(y, p),
            "accuracy_rich": accuracy_score(y[rich], p[rich]),
            "accuracy_thin": accuracy_score(y[~rich], p[~rich]),
        })
    out = pd.DataFrame(rows).round(3)
    out.to_csv(os.path.join(OUT, "test_vs_human.csv"), index=False, encoding="utf-8-sig")
    print(out.to_string(index=False))

    test["Model"] = answers["Logistic Regression"]
    wrong = test[test["Model"] != y]
    cols = ["Record_ID", "Name", "Text_Quality", "Primary_Category", "Model", "True_Category"]
    wrong[cols].to_csv(os.path.join(OUT, "test_human_disagreements.csv"), index=False, encoding="utf-8-sig")
    print("model differs from the human label on %d places, %d of them where Primary_Category also differs"
          % (len(wrong), (wrong["Primary_Category"] != wrong["True_Category"]).sum()))


if __name__ == "__main__":
    main()
