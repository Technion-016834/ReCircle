"""Summarize the ReCircle v0.2 dataset for the README and the data-check artifact.

Answers the four questions we ask about any data source, plus the EDA headline numbers:
  1. Is there a target column?   -> Primary_Category (7 classes, hand-labelled)
  2. How many rows / columns?    -> one row = one place / initiative / event
  3. How is the target spread?   -> records per class, majority-class baseline
  4. How much is missing?        -> missing share per column (UNKNOWN counted as missing)
It also reports duplicates, association with y (Cramer's V / eta, leakage flagged) and a
grouped-split text signal check, using the same rules as notebooks/EDA_ReCircle.ipynb.

Usage (from the repo root):
    python scripts/data_summary.py
Writes reports/data_summary.json and refreshes the data block inside docs/data_check.html.
Needs pandas, numpy, scipy, scikit-learn. Uses scripts/keyword_rule.py for the keyword baseline.
"""
import json
import os
import re

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "v0.2", "recircle_dataset_v0.2.csv")
OUT_JSON = os.path.join(ROOT, "reports", "data_summary.json")
PAGE = os.path.join(ROOT, "docs", "data_check.html")

Y = "Primary_Category"
UNKNOWN_COLS = ["Audience", "Audience_Status", "Department", "Department_Status",
                "Price_Level", "Price_Level_Status", "Location_Mode"]
LEAK = ["Subcategory", "Subcategory_v01", "Category", "Activity_Type", "Source_Name", "Area",
        "Labeling_Note", "Verification_Status", "Attribute_Evidence"]


def cramers_v(x, y):
    t = pd.crosstab(x.fillna("<missing>"), y)
    if t.shape[0] < 2:
        return float("nan")
    chi2 = chi2_contingency(t, correction=False)[0]
    return float(np.sqrt(chi2 / (t.values.sum() * (min(t.shape) - 1))))


def eta(num, cat):
    d = pd.DataFrame({"x": num, "g": cat}).dropna()
    m = d["x"].mean()
    between = sum(len(g) * (g["x"].mean() - m) ** 2 for _, g in d.groupby("g"))
    return float(np.sqrt(between / ((d["x"] - m) ** 2).sum()))


def main():
    raw = pd.read_csv(DATA, encoding="utf-8-sig")
    df = raw.copy()

    # --- cleaning (same as the notebook) ---
    empty_cols = [c for c in df.columns if df[c].isna().all()]
    df = df.drop(columns=empty_cols)
    for c in df.select_dtypes(include="object").columns:
        df[c] = df[c].str.strip()
    n_unknown = int((df[UNKNOWN_COLS] == "UNKNOWN").sum().sum())
    df[UNKNOWN_COLS] = df[UNKNOWN_COLS].replace("UNKNOWN", np.nan)

    # --- four questions ---
    yc = df[Y].value_counts()
    miss = (df.isna().mean() * 100).round(1).sort_values(ascending=False)
    key_cols = ["Name", "Description_ML", Y]

    # --- quality ---
    dup_desc_rows = int(df["Description_ML"].duplicated(keep=False).sum())
    top_templates = (df["Description_ML"].value_counts().head(5)
                     .rename_axis("text").reset_index(name="rows").to_dict("records"))
    in_box = df["Latitude"].between(32.02, 32.15) & df["Longitude"].between(34.73, 34.86)
    pub = pd.to_datetime(df["Source_Published"], errors="coerce")

    # --- association with y ---
    df["has_services"] = df["Services"].notna()
    df["has_coords"] = df["Latitude"].notna()
    df["desc_len"] = df["Description_ML"].str.len()
    assoc = []
    for c in ["Subcategory", "Source_Name", "Category", "has_services", "Verification_Status",
              "has_coords", "Record_Type", "Text_Quality", "Activity_Type", "Source_Type", "Area",
              "Price_Level", "Location_Mode"]:
        assoc.append({"column": c, "measure": "Cramer's V", "value": round(cramers_v(df[c], df[Y]), 2),
                      "leakage": c in LEAK})
    for c in ["desc_len", "Longitude", "Latitude"]:
        assoc.append({"column": c, "measure": "eta", "value": round(eta(df[c], df[Y]), 2), "leakage": False})
    assoc.sort(key=lambda r: -r["value"])

    # --- text signal check (grouped split: identical text never on both sides) ---
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, f1_score
    from sklearn.model_selection import GroupKFold, cross_val_predict
    from sklearn.pipeline import make_pipeline

    X = df["Name"].fillna("") + " | " + df["Description_ML"].fillna("") + " | " + df["Services"].fillna("")
    y = df[Y]
    model = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=2),
                          LogisticRegression(max_iter=2000, C=5, class_weight="balanced"))
    pred = cross_val_predict(model, X, y, groups=df["Description_ML"].factorize()[0], cv=GroupKFold(5))
    rich = df["Text_Quality"].str.startswith("rich").values

    # --- keyword-rule baseline (scripts/keyword_rule.py) + extra metrics ---
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import keyword_rule as kr
    from sklearn.metrics import balanced_accuracy_score, cohen_kappa_score
    kw, kw_hit = kr.predict(df)
    kw, kw_hit = np.array(kw), np.array(kw_hit)
    yv = y.values
    majority = np.array([yc.index[0]] * len(yv))

    def metrics(t, p):
        return {"accuracy_pct": round(accuracy_score(t, p) * 100, 1),
                "macro_f1": round(f1_score(t, p, average="macro"), 2),
                "balanced_acc_pct": round(balanced_accuracy_score(t, p) * 100, 1),
                "kappa": round(cohen_kappa_score(t, p), 2)}

    summary = {
        "dataset": "data/v0.2/recircle_dataset_v0.2.csv",
        "target": Y,
        "rows": int(len(raw)), "cols_raw": int(raw.shape[1]), "cols_clean": int(df.shape[1] - 3),
        "classes": [{"class": k, "n": int(v), "pct": round(v / len(df) * 100, 1)} for k, v in yc.items()],
        "baseline": {"class": yc.index[0], "accuracy_pct": round(yc.iloc[0] / len(df) * 100, 1),
                     "macro_f1": round(f1_score(y, [yc.index[0]] * len(y), average="macro"), 2)},
        "imbalance_ratio": round(yc.iloc[0] / yc.iloc[-1], 1),
        "missing_key_cols": int(df[key_cols].isna().sum().sum()),
        "cols_over_50pct_missing": int((miss > 50).sum()),
        "missing_top": [{"column": k, "pct": float(v)} for k, v in miss.head(12).items()],
        "cleaning": [
            {"step": "Drop fully empty columns", "detail": ", ".join(empty_cols), "effect": f"-{len(empty_cols)} columns"},
            {"step": "UNKNOWN -> missing", "detail": ", ".join(UNKNOWN_COLS), "effect": f"{n_unknown:,} values"},
            {"step": "Strip whitespace", "detail": "all text columns", "effect": "0 rows"},
            {"step": "Rows removed", "detail": "no duplicate rows, every record is a real place", "effect": f"{len(df)} rows kept"},
        ],
        "duplicates": {"full_rows": int(raw.duplicated().sum()), "record_id": int(raw["Record_ID"].duplicated().sum()),
                       "name": int(raw["Name"].duplicated().sum()), "rows_sharing_description": dup_desc_rows,
                       "unique_descriptions": int(df["Description_ML"].nunique()), "top_templates": top_templates},
        "outliers": {"with_coords": int(df["has_coords"].sum()),
                     "outside_tlv": int((df["has_coords"] & ~in_box).sum()),
                     "sources_before_2022": int((pub.dt.year < 2022).sum()),
                     "oldest_source": str(pub.min().date())},
        "association": assoc,
        "leakage_columns": LEAK,
        "baselines": {
            "majority": {"all": metrics(yv, majority), "rich": metrics(yv[rich], majority[rich])},
            "keyword_rule": {"all": metrics(yv, kw), "rich": metrics(yv[rich], kw[rich]),
                             "no_keyword_matched": int((~kw_hit).sum()),
                             "keywords_per_class": {c: len(v) for c, v in kr.KEYWORDS.items()}},
            "text_model": {"all": metrics(yv, pred), "rich": metrics(yv[rich], pred[rich])},
        },
        "signal": {"accuracy_pct": round(accuracy_score(y, pred) * 100, 1),
                   "macro_f1": round(f1_score(y, pred, average="macro"), 2),
                   "rich_n": int(rich.sum()),
                   "rich_accuracy_pct": round(accuracy_score(y[rich], pred[rich]) * 100, 1),
                   "rich_macro_f1": round(f1_score(y[rich], pred[rich], average="macro"), 2),
                   "thin_accuracy_pct": round(accuracy_score(y[~rich], pred[~rich]) * 100, 1)},
    }

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print("wrote", os.path.relpath(OUT_JSON, ROOT))

    if os.path.exists(PAGE):
        html = open(PAGE, encoding="utf-8").read()
        block = "/*DATA*/" + json.dumps(summary, ensure_ascii=False) + "/*END*/"
        html, n = re.subn(r"/\*DATA\*/.*?/\*END\*/", lambda _: block, html, flags=re.S)
        open(PAGE, "w", encoding="utf-8").write(html)
        print("refreshed data in", os.path.relpath(PAGE, ROOT), "" if n else "(marker not found!)")


if __name__ == "__main__":
    main()
