# CLAUDE.md

Context for Claude Code agents working in this repo.

## Project
ReCircle: a platform for finding sustainable / circular-economy places in Tel Aviv-Yafo (second-hand, repair, sharing, food rescue, community gardens, eco-art, sustainable shopping). Course project for "From idea to a live algorithmic product" (Technion 160834). Team: Shimi Frish, Alon Fruend. User-facing docs (README) are in Hebrew.

## ML task
- Multi-class text classification. Target `y` = `Primary_Category` (7 classes: REPAIR, NATURE_COMMUNITY, SECOND_HAND, SHARING, ECO_ART, FOOD_RESCUE, SUSTAINABLE_SHOPPING).
- Input: `Name`, `Description_ML` (NOT `Description`: it carries GIS layer labels that reveal the class), `Services`.
- Baseline to beat: 32.0% accuracy (always REPAIR, 97/303); macro-F1 0.07.
- Leakage columns, never use as features: `Subcategory`, `Subcategory_v01`, `Category`, `Activity_Type`, `Source_Name`, `Area`, `Labeling_Note`, `Verification_Status`, `Attribute_Evidence`.
- 167/303 rows share an identical `Description_ML` with another row (GIS/OSM templates). Always split train/test by group (identical text and `Entity_Group`), and report accuracy + macro-F1 separately on `Text_Quality` rich vs thin.

## Layout
- `data/v0.2/recircle_dataset_v0.2.csv`: current dataset (303 rows, UTF-8 with BOM, read with `encoding="utf-8-sig"`). Rebuilt by `data/v0.2/build_v0.2.py`.
- `notebooks/EDA_ReCircle.ipynb`: M2 EDA notebook (4 stages + text signal check). Paths are relative to `notebooks/`.
- `data/screening/`: sustainable / not-sustainable screening log (separate binary task).
- `data/recommender/` + `index.html`: rule-based recommendation dashboard served by GitHub Pages.
- `maps/`: standalone offline maps. `docs/`: spec and presentation.

## Conventions
- Run Python via Anaconda on this machine (`~/anaconda3/python.exe`; pandas 1.0, sklearn 0.22, matplotlib 3.1). Avoid newer-only APIs.
- The notebook must pass Restart & Run All: `jupyter nbconvert --to notebook --execute --inplace notebooks/EDA_ReCircle.ipynb`.
- Plot labels in English (matplotlib renders Hebrew reversed); explanations in Hebrew markdown cells.
- Grading checks `main` by last-commit time. Never invent data values; unknown stays missing.
