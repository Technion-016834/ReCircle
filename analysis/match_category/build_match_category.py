"""Match <-> category analysis for ReCircle.

Three views of how "matches" relate to the 7 Primary_Category classes:

  A. Screening matches: which sustainability criterion (I1-I8) each approved
     site matched, cross-tabulated with its Primary_Category.
  B. Recommender matches: the dashboard's rule-based match score (0-100),
     re-implemented here 1:1 from score() in
     data/recommender/recircle_recommender.html, run for the dashboard's
     personas and for a neutral profile, broken down by category.
  C. Old 6-class Category (v0.1) vs new 7-class Primary_Category (v0.2).

No ML model is involved: there are no predictions in the data yet.

Run from the repo root:
    python3 -I analysis/match_category/build_match_category.py
Needs: pandas, matplotlib.
"""
import json
import math
import re
import os
import sys

import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.dirname(os.path.abspath(__file__))
TODAY = "2026-12-08"  # fixed, so event filtering is reproducible

CATS = ["REPAIR", "NATURE_COMMUNITY", "SECOND_HAND", "SHARING",
        "ECO_ART", "FOOD_RESCUE", "SUSTAINABLE_SHOPPING"]
CRIT = {"I1": "I1 reuse / second-hand", "I2": "I2 repair", "I3": "I3 refill / no packaging",
        "I4": "I4 sharing / lending", "I5": "I5 food rescue", "I6": "I6 recycled art",
        "I7": "I7 local / ethical", "I8": "I8 community & nature"}


def cramers_v(ct):
    """Cramer's V (bias-uncorrected) for a contingency table."""
    ct = ct.loc[ct.sum(axis=1) > 0, ct.sum(axis=0) > 0]
    n = ct.values.sum()
    rows = ct.sum(axis=1).values
    cols = ct.sum(axis=0).values
    chi2 = 0.0
    for i, r in enumerate(rows):
        for j, c in enumerate(cols):
            e = r * c / n
            chi2 += (ct.values[i, j] - e) ** 2 / e
    k = min(ct.shape) - 1
    return math.sqrt(chi2 / (n * k)) if k > 0 else float("nan"), chi2, n


def heatmap(ct, title, path, fmt="{:.0f}", cmap="Greens", xlabel="", ylabel=""):
    fig, ax = plt.subplots(figsize=(1.1 * ct.shape[1] + 3, 0.55 * ct.shape[0] + 2))
    im = ax.imshow(ct.values, cmap=cmap, aspect="auto")
    ax.set_xticks(range(ct.shape[1]), ct.columns, rotation=35, ha="right", fontsize=9)
    ax.set_yticks(range(ct.shape[0]), ct.index, fontsize=9)
    vmax = ct.values.max() if ct.values.size else 1
    for i in range(ct.shape[0]):
        for j in range(ct.shape[1]):
            v = ct.values[i, j]
            if pd.isna(v) or v == 0:
                continue
            ax.text(j, i, fmt.format(v), ha="center", va="center", fontsize=8,
                    color="white" if v > 0.6 * vmax else "black")
    ax.set_title(title, fontsize=11)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------- A. screening
def part_a(lines):
    s = pd.read_csv(os.path.join(ROOT, "data/screening/recircle_screening_v0.1.csv"))
    inc = s[s.Decision == "INCLUDE"].copy()
    inc["Primary_Category"] = inc.Primary_Category.fillna("(not in v0.2 yet)")
    ct = pd.crosstab(inc.Criterion_Code.map(CRIT), inc.Primary_Category)
    cols = [c for c in CATS if c in ct.columns] + [c for c in ct.columns if c not in CATS]
    ct = ct[cols]
    ct.to_csv(os.path.join(OUT, "A_screening_criterion_x_category.csv"))
    heatmap(ct, "A. Screening: matched criterion x Primary_Category (approved sites)",
            os.path.join(OUT, "A_screening_criterion_x_category.png"),
            xlabel="Primary_Category", ylabel="Inclusion criterion matched")
    lab = ct.drop(columns=["(not in v0.2 yet)"], errors="ignore")
    n = int(lab.values.sum())
    lines += ["## A. Screening criterion x Primary_Category",
              f"approved sites: {len(inc)}; with a Primary_Category: {n}; "
              f"approved OSM sites not yet in v0.2 (no category): {len(inc) - n}",
              "NOTE: for v0.2 records build_screening.py sets the criterion from the category "
              "(PC2CRIT), so this table is a consistency check of the mapping, not an "
              "independent correlation. No Cramer's V is reported for it on purpose.", ""]
    return ct


# ------------------------------------------------------------ B. recommender
PERSONAS = {  # copied from PERSONAS in recircle_recommender.html
    "student": dict(budget="low", cats=["SECOND_HAND", "SHARING", "FOOD_RESCUE", "REPAIR"], age="18"),
    "young": dict(budget="mid", cats=["SECOND_HAND", "SUSTAINABLE_SHOPPING", "ECO_ART", "REPAIR"], age="26"),
    "family": dict(budget="low", cats=["SHARING", "NATURE_COMMUNITY", "SECOND_HAND", "FOOD_RESCUE"], family="kids"),
    "senior": dict(budget="mid", cats=["REPAIR", "NATURE_COMMUNITY", "SHARING", "FOOD_RESCUE"], age="65"),
}
LOW = {"FREE": 15, "BUDGET": 12, "AFFORDABLE": 8, "MID": 0, "EXPENSIVE": -10, "PREMIUM": -15}
MID = {"FREE": 6, "BUDGET": 5, "AFFORDABLE": 5, "MID": 3, "EXPENSIVE": -3, "PREMIUM": -6}


def score(r, st):
    """Python port of score(r, m) with m = null (no location), no feedback,
    rtype = all, ev = upcoming, gender = any. Returns None when filtered out."""
    s = 0
    if st["cats"]:
        if r["c"] not in st["cats"]:
            return None
        s += 35
    else:
        s += 20
    ed = r.get("ed") or ""
    if r["t"] == "EVENT" and re.fullmatch(r"\d{4}-\d{2}-\d{2}", ed):
        if ed < TODAY:
            return None  # ev = upcoming hides past events
        s += 8
    dp = r.get("dp") or ""
    if dp == "KIDS":
        s += 15 if st.get("family") == "kids" else -10
    if r.get("au") == "FAMILIES_KIDS":
        if st.get("family") == "kids" or st["persona"] == "family":
            s += 15
        elif st["persona"] == "student" or st.get("family") == "single":
            s -= 8
    pl = r.get("pl") or ""
    if pl and pl != "UNKNOWN":
        if st["budget"] == "low":
            s += LOW.get(pl, 0)
        elif st["budget"] == "mid":
            s += MID.get(pl, 0)
    if st.get("age") == "65" and r["c"] in ("REPAIR", "NATURE_COMMUNITY") and r["t"] != "EVENT":
        s += 3
    if (r.get("tq") or "").startswith("rich"):
        s += 5
    if r.get("vs") == "needs_review":
        s -= 3
    return int(round(max(0, min(100, s))))


def eta(df, val, grp):
    """Correlation ratio (eta) between a numeric value and a category."""
    m = df[val].mean()
    ss_t = ((df[val] - m) ** 2).sum()
    ss_b = sum(len(g) * (g[val].mean() - m) ** 2 for _, g in df.groupby(grp))
    return math.sqrt(ss_b / ss_t) if ss_t else float("nan")


def part_b(lines):
    recs = json.load(open(os.path.join(ROOT, "data/recommender/records.json"), encoding="utf-8"))
    profiles = {f"persona:{k}": dict(persona=k, **v) for k, v in PERSONAS.items()}
    for b in ("low", "mid", "any"):
        profiles[f"neutral:budget={b}"] = dict(persona="other", budget=b, cats=[])
    rows = []
    for name, st in profiles.items():
        for r in recs:
            sc = score(r, st)
            rows.append(dict(profile=name, Record_ID=r["id"], Primary_Category=r["c"],
                             Record_Type=r["t"], matched=sc is not None, score=sc))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "B_recommender_scores_long.csv"), index=False)

    m = df[df.matched]
    mean = m.pivot_table(index="profile", columns="Primary_Category", values="score", aggfunc="mean")[CATS]
    cnt = m.pivot_table(index="profile", columns="Primary_Category", values="score", aggfunc="size").reindex(columns=CATS).fillna(0)
    top = (m.sort_values(["profile", "score"], ascending=[True, False], kind="mergesort").groupby("profile").head(20)
           .pivot_table(index="profile", columns="Primary_Category", values="score", aggfunc="size")
           .reindex(columns=CATS).fillna(0))
    order = list(profiles)
    mean, cnt, top = mean.reindex(order), cnt.reindex(order), top.reindex(order)
    mean.round(1).to_csv(os.path.join(OUT, "B_mean_match_score_by_category.csv"))
    cnt.astype(int).to_csv(os.path.join(OUT, "B_matched_records_by_category.csv"))
    top.astype(int).to_csv(os.path.join(OUT, "B_top20_by_category.csv"))
    heatmap(mean, "B1. Mean match score (0-100) by profile x category",
            os.path.join(OUT, "B1_mean_match_score.png"), fmt="{:.0f}", cmap="YlGn",
            xlabel="Primary_Category", ylabel="Profile")
    heatmap(top, "B2. Category mix of the top-20 recommendations per profile",
            os.path.join(OUT, "B2_top20_category_mix.png"), fmt="{:.0f}", cmap="Blues",
            xlabel="Primary_Category", ylabel="Profile")

    lines.append("## B. Recommender match score x Primary_Category")
    lines.append("(no location, no feedback, events after " + TODAY + " only)")
    for p in order:
        sub = m[m.profile == p]
        chosen = profiles[p]["cats"] or CATS
        inside = sub.Primary_Category.isin(chosen).mean()
        e = eta(sub, "score", "Primary_Category") if sub.Primary_Category.nunique() > 1 else float("nan")
        lines.append(f"{p:24s} matched={len(sub):3d}  in chosen categories={inside:.0%}  "
                     f"eta(score|category)={e:.3f}  mean={sub.score.mean():.1f}  sd={sub.score.std():.1f}")
    lines.append("")

    # what drives the score differences between categories (neutral profile)
    r = pd.DataFrame(recs)
    r["upcoming_event"] = (r.t == "EVENT") & r.ed.fillna("").str.fullmatch(r"\d{4}-\d{2}-\d{2}") & (r.ed.fillna("") >= TODAY)
    r["past_or_undated_event_hidden"] = r.id.isin(set(df[(df.profile == "neutral:budget=any") & ~df.matched].Record_ID))  # = past dated events
    drv = r.groupby("c").agg(records=("id", "size"),
                             rich_text=("tq", lambda x: x.fillna("").str.startswith("rich").mean()),
                             needs_review=("vs", lambda x: (x == "needs_review").mean()),
                             price_known=("pl", lambda x: (x.fillna("UNKNOWN") != "UNKNOWN").mean()),
                             free=("pl", lambda x: (x == "FREE").mean()),
                             families_kids=("au", lambda x: (x == "FAMILIES_KIDS").mean()),
                             upcoming_event=("upcoming_event", "mean"),
                             hidden_past_event=("past_or_undated_event_hidden", "mean")).reindex(CATS)
    drv.round(3).to_csv(os.path.join(OUT, "B_score_drivers_by_category.csv"))
    lines += ["score drivers by category (shares):", drv.round(2).to_string(), ""]
    return mean, top


# ------------------------------------------------- C. old vs new category
def part_c(lines):
    d = pd.read_csv(os.path.join(ROOT, "data/v0.2/recircle_dataset_v0.2.csv"))
    d["Category"] = d.Category.fillna("(new in v0.2)")
    ct = pd.crosstab(d.Category, d.Primary_Category)[CATS]
    ct.to_csv(os.path.join(OUT, "C_old_category_x_primary_category.csv"))
    heatmap(ct, "C. v0.1 Category (6) x v0.2 Primary_Category (7)",
            os.path.join(OUT, "C_old_vs_new_category.png"), cmap="Purples",
            xlabel="Primary_Category (v0.2)", ylabel="Category (v0.1)")
    v, chi2, n = cramers_v(ct.drop(index="(new in v0.2)", errors="ignore"))
    lines += ["## C. v0.1 Category x v0.2 Primary_Category",
              f"records with both labels: {int(n)}; Cramer's V = {v:.3f}", ""]
    return ct


if __name__ == "__main__":
    lines = ["ReCircle match <-> category analysis (generated by build_match_category.py)", ""]
    a = part_a(lines)
    b_mean, b_top = part_b(lines)
    c = part_c(lines)
    with open(os.path.join(OUT, "summary.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(a, b_mean.round(1), b_top, c, sep="\n\n", file=sys.stderr)
