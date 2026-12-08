# -*- coding: utf-8 -*-
"""Read the filled ground-truth workbook back and evaluate the current labels.

Works with pandas 1.0 / scikit-learn 0.22 (Anaconda on the team PC).

Outputs (next to this script):
  ground_truth_v0.2.csv  Record_ID, True_Category, Labeler_Note  (only labeled rows)
  ground_truth_osm.csv   Screen_ID, True_Category, True_Is_Sustainable, Labeler_Note

Prints, for the rows labeled so far:
  v0.2: how well the current Primary_Category matches the truth (accuracy, macro-F1, confusion
        matrix, per-class report) - i.e. how good our labeling was before the model.
  OSM:  how well the screening decision (INCLUDE/EXCLUDE) matches the true sustainable / not.

Usage:  python data/ground_truth/read_ground_truth.py [filled.xlsx]
In a notebook:  from read_ground_truth import load_truth; v, o = load_truth(path)
"""
import os
import sys

import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DATASET = os.path.join(ROOT, 'data', 'v0.2', 'recircle_dataset_v0.2.csv')
SCREENING = os.path.join(ROOT, 'data', 'screening', 'recircle_screening_v0.1.csv')
DEFAULT_XLSX = os.path.join(HERE, 'recircle_ground_truth.xlsx')

CLASSES = ['SECOND_HAND', 'REPAIR', 'SHARING', 'FOOD_RESCUE', 'NATURE_COMMUNITY',
           'ECO_ART', 'SUSTAINABLE_SHOPPING']
EXTRA = ['NOT_SUSTAINABLE', 'UNSURE']
TRUTH_COL = 'True_Category (את/ה קובע/ת)'
NOTE_COL = 'הערה'


def to_code(v):
    """'REPAIR · תיקון ומחדוש' -> 'REPAIR'. Empty -> None."""
    if v is None or (isinstance(v, float) and pd.isnull(v)):
        return None
    code = str(v).split('·')[0].strip().upper()
    if code not in CLASSES + EXTRA:
        raise ValueError('unknown label %r' % v)
    return code


def _read(path, sheet, id_col):
    df = pd.read_excel(path, sheet_name=sheet, engine='openpyxl')
    out = pd.DataFrame({id_col: df[id_col],
                        'True_Category': df[TRUTH_COL].map(to_code),
                        'Labeler_Note': df[NOTE_COL]})
    return out[out['True_Category'].notnull()].reset_index(drop=True)


def load_truth(path=DEFAULT_XLSX):
    v = _read(path, 'v0.2', 'Record_ID')
    o = _read(path, 'OSM', 'Screen_ID')
    sust = {c: 1 for c in CLASSES}
    sust['NOT_SUSTAINABLE'] = 0
    o['True_Is_Sustainable'] = o['True_Category'].map(sust)  # UNSURE -> NaN
    return v, o


def report(name, y_true, y_pred, labels):
    print('\n== %s: %d labeled rows ==' % (name, len(y_true)))
    if len(y_true) == 0:
        return
    present = [l for l in labels if l in set(y_true) | set(y_pred)]
    print('accuracy  %.3f' % accuracy_score(y_true, y_pred))
    print('macro-F1  %.3f' % f1_score(y_true, y_pred, labels=present, average='macro'))
    cm = confusion_matrix(y_true, y_pred, labels=present)
    print('confusion matrix (rows = truth, cols = current label):')
    print(pd.DataFrame(cm, index=present, columns=present).to_string())
    print(classification_report(y_true, y_pred, labels=present, zero_division=0))


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_XLSX
    v, o = load_truth(path)
    v.to_csv(os.path.join(HERE, 'ground_truth_v0.2.csv'), index=False, encoding='utf-8-sig')
    o.to_csv(os.path.join(HERE, 'ground_truth_osm.csv'), index=False, encoding='utf-8-sig')

    d = pd.read_csv(DATASET, encoding='utf-8-sig')
    m = d[['Record_ID', 'Primary_Category', 'Text_Quality']].merge(v, on='Record_ID', how='inner')
    print('v0.2 labeled: %d / %d  (UNSURE %d, NOT_SUSTAINABLE %d)' % (
        len(m), len(d), (m['True_Category'] == 'UNSURE').sum(),
        (m['True_Category'] == 'NOT_SUSTAINABLE').sum()))
    print('True_Category counts:')
    print(m['True_Category'].value_counts().to_string())
    e = m[m['True_Category'] != 'UNSURE']
    report('v0.2 current Primary_Category vs truth', e['True_Category'], e['Primary_Category'],
           CLASSES + ['NOT_SUSTAINABLE'])
    changed = e[e['True_Category'] != e['Primary_Category']]
    if len(changed):
        print('rows where the truth differs from the current label:')
        print(changed[['Record_ID', 'Primary_Category', 'True_Category']].to_string(index=False))

    s = pd.read_csv(SCREENING, encoding='utf-8-sig')
    mo = s[['Screen_ID', 'Decision']].merge(o, on='Screen_ID', how='inner')
    mo = mo[mo['True_Is_Sustainable'].notnull() & mo['Decision'].isin(['INCLUDE', 'EXCLUDE'])]
    report('OSM screening decision vs truth (1 = sustainable)',
           mo['True_Is_Sustainable'].astype(int), (mo['Decision'] == 'INCLUDE').astype(int), [0, 1])


if __name__ == '__main__':
    main()
