"""Sites found -> screening decision -> category, for ReCircle.

How the sites we found (2,128 candidates in the screening log) correlate with
(a) being approved or rejected and why, and (b) the Primary_Category they
were sorted into. This is about the sites, not about users.

Inputs (all in the repo):
  data/screening/recircle_screening_v0.1.csv   every candidate + decision
  data/v0.2/recircle_dataset_v0.2.csv          the 303 approved records

Run from the repo root:
    python3 -I analysis/match_category/build_sites_category.py
Needs: pandas >= 1.0, matplotlib >= 3.1. No ML model is involved.
On Windows set PYTHONUTF8=1 (the summary printout contains Hebrew names).
"""
import math
import os

import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.dirname(os.path.abspath(__file__))

CATS = ["REPAIR", "NATURE_COMMUNITY", "SECOND_HAND", "SHARING",
        "ECO_ART", "FOOD_RESCUE", "SUSTAINABLE_SHOPPING"]
# inverse of PC2CRIT in data/screening/build_screening.py
CRIT2CAT = {"I1": "SECOND_HAND", "I2": "REPAIR", "I3": "SUSTAINABLE_SHOPPING",
            "I4": "SHARING", "I5": "FOOD_RESCUE", "I6": "ECO_ART",
            "I7": "SUSTAINABLE_SHOPPING", "I8": "NATURE_COMMUNITY"}
XCODES = {"X1": "X1 new goods only", "X2": "X2 regular food retail",
          "X3": "X3 service, no life extension", "X4": "X4 motor vehicles",
          "X5": "X5 mall / inactive", "X6": "X6 not enough info"}
OUTCOMES = CATS + ["REVIEW (R1)"] + list(XCODES.values())

# OSM shop=/craft= tag -> broad business domain (Stage B rows)
DOMAIN = {
    "Second-hand / antiques": ["shop=second_hand", "shop=antiques"],
    "Clothing, shoes, accessories": ["shop=clothes", "shop=shoes", "shop=bag", "shop=fashion_accessories",
                                     "shop=jewelry", "shop=watches", "shop=fabric", "shop=sewing", "shop=curtain"],
    "Repair crafts": ["craft=tailor", "craft=shoemaker", "craft=watchmaker", "craft=clockmaker"],
    "Bicycles": ["shop=bicycle"],
    "Food retail": ["shop=supermarket", "shop=convenience", "shop=bakery", "shop=pastry", "shop=kiosk",
                    "shop=butcher", "shop=greengrocer", "shop=alcohol", "shop=wine", "shop=cheese", "shop=deli",
                    "shop=confectionery", "shop=coffee", "shop=spices", "shop=seafood", "shop=chocolate",
                    "shop=nuts", "shop=tea", "shop=beverages", "shop=health_food", "shop=water",
                    "shop=nutrition_supplements", "shop=farm"],
    "Personal & other services": ["shop=hairdresser", "shop=beauty", "shop=laundry", "shop=dry_cleaning",
                                  "shop=optician", "shop=tattoo", "shop=massage", "shop=copyshop", "shop=chemist",
                                  "shop=photo", "shop=travel_agency", "shop=ticket", "shop=estate_agent",
                                  "shop=outpost", "shop=psychic", "shop=pet_grooming", "shop=hearing_aids",
                                  "shop=rental", "craft=caterer", "craft=photographer", "craft=winery",
                                  "craft=grinding_mill"],
    "Motor vehicles": ["shop=car", "shop=car_parts", "shop=car_repair", "shop=tyres", "shop=motorcycle",
                       "shop=motorcycle_parts", "shop=motorcycle_repair"],
    "Mall / vacant / untyped": ["shop=mall", "shop=vacant", "shop=yes"],
}
TAG2DOM = {t: d for d, ts in DOMAIN.items() for t in ts}
DOM_ORDER = list(DOMAIN)[:7] + ["Other goods (home, electronics, books...)"] + list(DOMAIN)[7:]


def source_group(name):
    n = str(name)
    if "שכבה 395" in n:
        return "Municipal GIS: crafts & repair (layer 395)"
    if "שכבה 961" in n:
        return "Municipal GIS: community gardens (layer 961)"
    if "שכבה 811" in n:
        return "Municipal GIS: consumption reduction (layer 811)"
    if "לוח אירועים" in n or n == "tel-aviv.gov.il":
        return "Municipal events board / site"
    if n.startswith("OpenStreetMap"):
        return "OpenStreetMap"
    return "Web articles & business sites"


def cramers_v(ct):
    ct = ct.loc[ct.sum(axis=1) > 0, ct.sum(axis=0) > 0]
    n = ct.values.sum()
    exp = ct.sum(axis=1).values[:, None] * ct.sum(axis=0).values[None, :] / n
    chi2 = (((ct.values - exp) ** 2) / exp).sum()
    k = min(ct.shape) - 1
    return math.sqrt(chi2 / (n * k)), int(n)


def heatmap(ct, title, path, cmap="Greens", xlabel="", ylabel="", w=None):
    fig, ax = plt.subplots(figsize=(w or 0.9 * ct.shape[1] + 4, 0.5 * ct.shape[0] + 2.2))
    im = ax.imshow(ct.values, cmap=cmap, aspect="auto")
    # set_xticks(pos) + set_xticklabels(...) works on matplotlib 3.1 (Alon's Anaconda) and newer
    ax.set_xticks(range(ct.shape[1]))
    ax.set_xticklabels(list(ct.columns), rotation=40, ha="right", fontsize=8.5)
    ax.set_yticks(range(ct.shape[0]))
    ax.set_yticklabels(list(ct.index), fontsize=9)
    vmax = ct.values.max()
    for i in range(ct.shape[0]):
        for j in range(ct.shape[1]):
            v = ct.values[i, j]
            if v:
                ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=8,
                        color="white" if v > 0.55 * vmax else "black")
    ax.set_title(title, fontsize=11)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    s = pd.read_csv(os.path.join(ROOT, "data/screening/recircle_screening_v0.1.csv"), encoding="utf-8-sig")
    v2 = pd.read_csv(os.path.join(ROOT, "data/v0.2/recircle_dataset_v0.2.csv"), encoding="utf-8-sig")
    pc = dict(zip(v2.Record_ID, v2.Primary_Category))
    lines = ["ReCircle: sites found -> screening decision -> category "
             "(generated by build_sites_category.py)", ""]

    s["Stage_short"] = s.Stage.map({"A_thematic_sources": "A thematic sources",
                                    "B_osm_general_pool": "B OSM general pool"})
    # category of every approved site: own label (A) or the v0.2 record it duplicates, else via criterion
    s["Category"] = s.Primary_Category
    dup = s.Category.isna() & s.In_ReCircle_v0_2.notna()
    s.loc[dup, "Category"] = s.loc[dup, "In_ReCircle_v0_2"].map(pc)
    new = s.Category.isna() & (s.Decision == "INCLUDE")
    s.loc[new, "Category"] = s.loc[new, "Criterion_Code"].map(CRIT2CAT)
    s["Outcome"] = s.Category.where(s.Decision == "INCLUDE")
    s.loc[s.Decision == "REVIEW", "Outcome"] = "REVIEW (R1)"
    s.loc[s.Decision == "EXCLUDE", "Outcome"] = s.Criterion_Code.map(XCODES)
    s.loc[s.Decision == "OUT_OF_SCOPE", "Outcome"] = "OUT_OF_SCOPE (G1)"
    s["OSM_dup_of_v02"] = s.Stage.str.startswith("B") & s.In_ReCircle_v0_2.notna()

    # 1. funnel ------------------------------------------------------------
    f = pd.crosstab(s.Stage_short, s.Decision, margins=True, margins_name="Total")
    f = f[["INCLUDE", "REVIEW", "EXCLUDE", "OUT_OF_SCOPE", "Total"]]
    f.to_csv(os.path.join(OUT, "1_funnel_source_x_decision.csv"))
    fig, ax = plt.subplots(figsize=(9, 3.2))
    left = [0, 0]
    colors = {"INCLUDE": "#2e7d32", "REVIEW": "#f9a825", "EXCLUDE": "#c62828", "OUT_OF_SCOPE": "#9e9e9e"}
    rows = ["A thematic sources", "B OSM general pool"]
    for dcol, c in colors.items():
        vals = [f.loc[r, dcol] for r in rows]
        ax.barh(rows, vals, left=left, color=c, label=dcol)
        for i, v in enumerate(vals):
            if v > 40:
                ax.text(left[i] + v / 2, i, str(v), ha="center", va="center", color="white", fontsize=9)
        left = [a + b for a, b in zip(left, vals)]
    ax.invert_yaxis()
    ax.set_xlabel("sites")
    ax.set_title("1. 2,128 sites found: screening decision by source pool", fontsize=11)
    ax.legend(ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.32), frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "1_funnel_source_x_decision.png"), dpi=150)
    plt.close(fig)
    lines += ["## 1. Funnel", f.to_string(), ""]

    # 2. approved sites: source x category -----------------------------------
    ap = s[(s.Decision == "INCLUDE") & ~s.OSM_dup_of_v02].copy()
    ap["Source_Group"] = ap.Source_Name.map(source_group)
    ap.loc[ap.Stage.str.startswith("B"), "Source_Group"] = "OSM screening (new, not yet in v0.2)"
    ct2 = pd.crosstab(ap.Source_Group, ap.Category).reindex(columns=CATS, fill_value=0)
    ct2.to_csv(os.path.join(OUT, "2_approved_source_x_category.csv"))
    heatmap(ct2, "2. Approved sites: where they were found x Primary_Category",
            os.path.join(OUT, "2_approved_source_x_category.png"),
            xlabel="Primary_Category", ylabel="Source", w=11)
    v2c, n2 = cramers_v(ct2)
    dom_share = (ct2.max(axis=0) / ct2.sum(axis=0)).round(2)
    lines += ["## 2. Approved sites: source x category",
              f"approved unique sites: {n2} (OSM rows that duplicate a v0.2 record are counted once)",
              f"Cramer's V(source, category) = {v2c:.3f}",
              "share of each category coming from its single largest source:",
              dom_share.to_string(), ""]

    # 3. OSM pool inside the city: business domain x outcome ------------------
    b = s[s.Stage.str.startswith("B") & (s.Decision != "OUT_OF_SCOPE")].copy()
    b["Domain"] = b.Business_Type.map(TAG2DOM).fillna(DOM_ORDER[7])
    ct3 = pd.crosstab(b.Domain, b.Outcome).reindex(index=DOM_ORDER, columns=OUTCOMES, fill_value=0)
    ct3 = ct3.loc[:, ct3.sum() > 0]
    ct3["Total"] = ct3.sum(axis=1)
    ct3.to_csv(os.path.join(OUT, "3_osm_domain_x_outcome.csv"))
    heatmap(ct3.drop(columns="Total"), "3. OSM sites inside Tel Aviv-Yafo: business domain x outcome",
            os.path.join(OUT, "3_osm_domain_x_outcome.png"), cmap="Oranges",
            xlabel="Outcome: approved category / review / rejection reason", ylabel="Business domain", w=12)
    v3, n3 = cramers_v(ct3.drop(columns="Total"))
    appr = b.Decision.eq("INCLUDE").groupby(b.Domain).agg(["sum", "size"]).reindex(DOM_ORDER)
    appr["approval_rate"] = (appr["sum"] / appr["size"]).round(3)
    lines += ["## 3. OSM in-city: domain x outcome",
              f"sites: {n3}; Cramer's V(domain, outcome) = {v3:.3f}",
              "approval rate by domain:", appr.to_string(), ""]

    # 4. per category: how the approvals were made, and where the tag rule fails
    miss = s[(s.Rule_Only_Decision.notna()) & (s.Rule_Only_Decision != s.Decision)
             & (s.Decision != "REVIEW")]
    miss[["Screen_ID", "Name", "Business_Type", "Rule_Only_Decision", "Decision",
          "Category", "In_ReCircle_v0_2", "Label_Method", "Evidence"]].to_csv(
        os.path.join(OUT, "4_tag_rule_misses.csv"), index=False)
    allapp = s[s.Decision == "INCLUDE"]
    osm_seen = allapp[allapp.Stage.str.startswith("B")]
    summ = pd.DataFrame({
        "approved_v02_records": s[s.Stage.str.startswith("A") & (s.Decision == "INCLUDE")].Category.value_counts(),
        "new_from_osm_screening": ap[ap.Stage.str.startswith("B")].Category.value_counts(),
        "v02_records_also_found_in_osm": osm_seen[osm_seen.OSM_dup_of_v02]
        .drop_duplicates("In_ReCircle_v0_2").Category.value_counts(),
        "tag_rule_alone_would_reject_(businesses)": miss.drop_duplicates("In_ReCircle_v0_2").Category.value_counts(),
    }).reindex(CATS).fillna(0).astype(int)
    summ.loc["Total"] = summ.sum()
    summ.to_csv(os.path.join(OUT, "4_category_summary.csv"))
    lines += ["## 4. Per category", summ.to_string(), "",
              "tag-rule misses:", miss[["Name", "Business_Type", "Category"]].to_string(), ""]

    # 5. old 6-class Category vs new 7-class Primary_Category ------------------
    v2["Category"] = v2.Category.fillna("(new in v0.2)")
    ct5 = pd.crosstab(v2.Category, v2.Primary_Category).reindex(columns=CATS, fill_value=0)
    ct5.to_csv(os.path.join(OUT, "5_old_category_x_primary_category.csv"))
    heatmap(ct5, "5. v0.1 Category (6) x v0.2 Primary_Category (7)",
            os.path.join(OUT, "5_old_vs_new_category.png"), cmap="Purples",
            xlabel="Primary_Category (v0.2)", ylabel="Category (v0.1)")
    v5, n5 = cramers_v(ct5.drop(index="(new in v0.2)"))
    lines += ["## 5. v0.1 Category x v0.2 Primary_Category",
              f"records with both labels: {n5}; Cramer's V = {v5:.3f}", ""]

    with open(os.path.join(OUT, "summary.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
