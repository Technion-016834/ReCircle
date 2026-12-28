# CLAUDE.md

Context for Claude Code agents working in this repo.

## Project
ReCircle: a platform for finding sustainable / circular-economy places in Tel Aviv-Yafo (second-hand, repair, sharing, food rescue, community gardens, eco-art, sustainable shopping). Course project for "From idea to a live algorithmic product" (Technion 160834). Team: Shimi Frish, Alon Fruend. User-facing docs (README) are in Hebrew.

## ML task
- Multi-class text classification. Target `y` = `Primary_Category` (7 classes: REPAIR, NATURE_COMMUNITY, SECOND_HAND, SHARING, ECO_ART, FOOD_RESCUE, SUSTAINABLE_SHOPPING).
- Input: `Name`, `Description_ML` (NOT `Description`: it carries GIS layer labels that reveal the class), `Services`.
- Baseline to beat: 32.0% accuracy (always REPAIR, 97/303); macro-F1 0.07.
- Stricter baseline (the one M3 works against): `scripts/keyword_rule.py`, hand-written keyword lists per class, most hits wins, ties by PRIORITY order, no hit -> REPAIR. 87.5% acc / macro-F1 0.81 overall, 73.4% / 0.69 on rich text. The lists are fixed: do not tune them on the data (that would leak the test set); if they change, rerun the notebook and `data_summary.py` and update the README tables. Report accuracy, macro-F1, balanced accuracy and Cohen's kappa, overall and on rich text.
- Leakage columns, never use as features: `Subcategory`, `Subcategory_v01`, `Category`, `Activity_Type`, `Source_Name`, `Area`, `Labeling_Note`, `Verification_Status`, `Attribute_Evidence`.
- 167/303 rows share an identical `Description_ML` with another row (GIS/OSM templates). Always split train/test by group (identical text and `Entity_Group`), and report accuracy + macro-F1 separately on `Text_Quality` rich vs thin.

## Layout
- `data/v0.2/recircle_dataset_v0.2.csv`: current dataset (303 rows, UTF-8 with BOM, read with `encoding="utf-8-sig"`). Rebuilt by `data/v0.2/build_v0.2.py`.
- `notebooks/EDA_ReCircle.ipynb`: M2 EDA notebook (cleaning log, 4 stages each ending in a "בשורה אחת" conclusion, text signal check, Baseline, insight). Paths are relative to `notebooks/`. Written conclusions quote real cell outputs: if the data changes, re-execute and update the conclusions and the README numbers together.
- `notebooks/M3_models.ipynb`: M3 comparison (baseline, keyword rule, three models) on one held-out test set. The split comes from `scripts/m3_split.py` (fixed seed; do not change it). Choose models and columns by CV on train only. Writes `reports/m3/`; if it changes, update the README results section. It also has an "error cost for the customer" section: the main measure is a uniform cost (every error = 1, decided by the team on 2026-12-22); `error_cost()` holds the additional check with cost levels (1 near, 2 regular, 3 severe: FOOD_RESCUE involved or a wrong REPAIR guess). These are a product assumption, not data; change them only with the product owner. The confidence-threshold table was looked at on test, so the app's threshold is the one chosen on train CV by `scripts/train_pipeline.py`. Committed outputs are from the team machine (sklearn 0.22), where Random Forest gets 83/102 (88 on sklearn 1.10).
- `streamlit_app.py` (M3 app, for Streamlit Cloud): loads `model/pipeline.joblib` and `model/model_info.json`, never trains. Both come from `scripts/train_pipeline.py`: same split and settings as the M3 notebook, fitted on train only (90/102 on test), with the confidence threshold (0.3) chosen by CV on train. Rerun it after a change to the data, split or settings, or to the scikit-learn pin in `requirements.txt` (the app uses 1.7.2, not the 0.22 of the notebooks).
- Deployed (public, no login): https://recircle.streamlit.app, built by Streamlit Cloud from `main` of Technion-016834/ReCircle. The README links it at the very top; keep that link there (graded).
- `docs/methods_demo.html`: interactive demo of the five M3 methods; the models run in the browser from the embedded `/*DATA*/` block. Rebuild with `python scripts/build_methods_demo.py` if the data, split, rule or models change.
- `scripts/data_summary.py`: single source for the data-check numbers. Uses the same cleaning, leakage list and signal check as the notebook. Writes `reports/data_summary.json` and rewrites the `/*DATA*/.../*END*/` block inside `docs/data_check.html`. Rerun it after any data change, then republish the artifact.
- `docs/data_check.html`: the M2 data-check page (four questions, cleaning, y distribution, leakage, signal). Published as the claude.ai artifact https://claude.ai/artifact/4u1WB5UoWhU29pJRbh5VLP and served by GitHub Pages at `/docs/data_check.html`. Page text is Hebrew RTL; numbers come only from the embedded data block.
- `data/ground_truth/`: human labels for all 303 rows (`True_Category`, 7 classes + NOT_SUSTAINABLE), completed 2026-12-27. Never "correct" them, and do not run `build_labeling_sheet.py` over the filled workbook. `Primary_Category` is still the training target. `scripts/eval_ground_truth.py` scores the saved model and the rule against the human labels on test (76 and 72 of 102), and, out of fold, on the 103 rows labeled last (model 71 to 77 over 5 seeds, rule 64; answers the M2 lecturer feedback); rerun it if the model or labels change. Evaluation only: do not tune on the test rows.
- `data/screening/`: sustainable / not-sustainable screening log (separate binary task).
- `data/recommender/` + `index.html`: rule-based recommendation dashboard served by GitHub Pages.
- `maps/`: standalone offline maps. `docs/`: spec and presentation.

## Conventions
- Run Python via Anaconda on this machine (`~/anaconda3/python.exe`; pandas 1.0, sklearn 0.22, matplotlib 3.1). Avoid newer-only APIs.
- The notebook must pass Restart & Run All: `jupyter nbconvert --to notebook --execute --inplace notebooks/EDA_ReCircle.ipynb`.
- Plot labels in English (matplotlib renders Hebrew reversed); explanations in Hebrew markdown cells.
- Grading checks `main` by last-commit time. Never invent data values; unknown stays missing.
- Keep the README's section order (problem / team table / links / how it works / features / dataset with four questions / EDA / screening / limitations / results / structure / install) and its HTML RTL team table. Planned features stay marked `מתוכנן`; unfilled sections use `TODO: למלא אחרי המימוש`.
- On Windows set `PYTHONUTF8=1` when a script prints Hebrew.
