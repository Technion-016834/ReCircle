# -*- coding: utf-8 -*-
"""Build the ground-truth labeling workbook (Excel with dropdowns).

Sheets:
  הוראות       - how to label + category definitions
  v0.2         - the 303 records of the ML dataset (main task, 7 classes)
  OSM          - in-city OSM businesses from the screening log that are NOT already in v0.2
  סיכום         - live progress / agreement counters (formulas)
  Lists        - hidden dropdown source

True_Category is left empty on purpose: it is the human's judgment.
Proposed_Category shows what the data currently says, in the same format, so
Excel can colour agreement (green) / disagreement (orange).

Usage:  python data/ground_truth/build_labeling_sheet.py [out.xlsx]
"""
import os
import sys

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DATASET = os.path.join(ROOT, 'data', 'v0.2', 'recircle_dataset_v0.2.csv')
SCREENING = os.path.join(ROOT, 'data', 'screening', 'recircle_screening_v0.1.csv')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'recircle_ground_truth.xlsx')

SEP = ' · '
CATS = [  # code, Hebrew label (same as build_v0.2.py), short definition
    ('SECOND_HAND', "יד שנייה ווינטג'", 'קנייה/מכירה של פריטים משומשים: חנויות יד שנייה, וינטג\', יריד, עתיקות.'),
    ('REPAIR', 'תיקון ומחדוש', 'מאריך חיים למוצר קיים: תופרת, סנדלר, תיקון אופניים/מחשבים/רהיטים, ריפוד.'),
    ('SHARING', 'שיתוף, השאלה והחלפה', 'שימוש בלי בעלות: ספריית חפצים, ארון החלפה, השאלה, מקרר שיתופי.'),
    ('FOOD_RESCUE', 'הצלת מזון', 'מזון עודף שהיה נזרק: הצלת ירקות, אפליקציות סוף יום, מקררים קהילתיים למזון.'),
    ('NATURE_COMMUNITY', 'טבע, גינות וקהילה', 'גינה קהילתית, קומפוסט, ניקיון חופים, פעילות סביבתית קהילתית.'),
    ('ECO_ART', 'אמנות, עיצוב ותרבות', 'אמנות/עיצוב מחומרים ממוחזרים, סדנאות אפסייקלינג, תרבות סביבתית.'),
    ('SUSTAINABLE_SHOPPING', 'קנייה מקיימת', 'מוצרים חדשים אבל מקיימים: בתפזורת, ללא אריזה, מוצרים ממוחזרים.'),
    ('NOT_SUSTAINABLE', 'לא מקיים', 'העסק לא שייך ל-ReCircle (למשל סופר רגיל, מספרה). ישמש גם לבדיקת הסינון.'),
    ('UNSURE', 'לא בטוח', 'אין מספיק מידע להחליט. כדאי לכתוב בהערה למה.'),
]
OPTIONS = [c + SEP + h for c, h, _ in CATS]
CODE2OPT = {c: c + SEP + h for c, h, _ in CATS}

HEAD_FILL = PatternFill('solid', fgColor='1F6F50')
HEAD_FONT = Font(bold=True, color='FFFFFF')
TRUTH_FILL = PatternFill('solid', fgColor='FFF7D6')
GREEN = PatternFill('solid', fgColor='C6EFCE')
ORANGE = PatternFill('solid', fgColor='FFC78E')
WRAP = Alignment(wrap_text=True, vertical='top')


def s(v):
    """Cell text; missing stays empty (never invent values)."""
    if v is None or (isinstance(v, float) and pd.isnull(v)):
        return ''
    return str(v)


def write_sheet(ws, columns, rows, n_lists):
    """columns: list of (header, width, key). rows: list of dicts."""
    ws.sheet_view.rightToLeft = True
    for j, (h, w, _) in enumerate(columns, 1):
        c = ws.cell(row=1, column=j, value=h)
        c.fill, c.font = HEAD_FILL, HEAD_FONT
        c.alignment = Alignment(wrap_text=True, vertical='center', horizontal='center')
        ws.column_dimensions[c.column_letter].width = w
    keys = [k for _, _, k in columns]
    for i, r in enumerate(rows, 2):
        for j, k in enumerate(keys, 1):
            v = r.get(k, '')
            c = ws.cell(row=i, column=j, value=v if v != '' else None)
            c.alignment = WRAP
            if k in ('Source_URL', 'Website') and v.startswith('http'):
                c.hyperlink = v
                c.font = Font(color='0563C1', underline='single')
    n = len(rows) + 1
    tcol = ws.cell(row=1, column=keys.index('True_Category') + 1).column_letter
    pcol = ws.cell(row=1, column=keys.index('Proposed_Category') + 1).column_letter
    for i in range(2, n + 1):
        ws['%s%d' % (tcol, i)].fill = TRUTH_FILL
    dv = DataValidation(type='list', formula1='=Lists!$A$1:$A$%d' % n_lists, allow_blank=True,
                        showDropDown=False)  # False = show the arrow (openpyxl naming is inverted)
    dv.error = 'בחר/י קטגוריה מהרשימה'
    dv.errorTitle = 'ערך לא חוקי'
    dv.prompt = 'בחר/י את הקטגוריה הנכונה'
    dv.promptTitle = 'קטגוריית אמת'
    dv.showErrorMessage = True
    dv.showInputMessage = True
    ws.add_data_validation(dv)
    dv.add('%s2:%s%d' % (tcol, tcol, n))
    rng = '%s2:%s%d' % (tcol, tcol, n)
    ws.conditional_formatting.add(rng, FormulaRule(
        formula=['AND(%s2<>"",%s2=%s2)' % (tcol, tcol, pcol)], fill=GREEN))
    ws.conditional_formatting.add(rng, FormulaRule(
        formula=['AND(%s2<>"",%s2<>%s2)' % (tcol, tcol, pcol)], fill=ORANGE))
    ws.freeze_panes = 'C2'
    ws.auto_filter.ref = 'A1:%s%d' % (ws.cell(row=1, column=len(columns)).column_letter, n)
    return tcol, pcol, n


def main():
    d = pd.read_csv(DATASET, encoding='utf-8-sig')
    s_ = pd.read_csv(SCREENING, encoding='utf-8-sig')

    wb = Workbook()
    ins = wb.active
    ins.title = 'הוראות'
    ws_v = wb.create_sheet('v0.2')
    ws_o = wb.create_sheet('OSM')
    summ = wb.create_sheet('סיכום')
    lists = wb.create_sheet('Lists')
    for i, o in enumerate(OPTIONS, 1):
        lists.cell(row=i, column=1, value=o)
    lists.sheet_state = 'hidden'

    # ---- v0.2 ----
    cols_v = [('#', 5, 'n'), ('שם', 26, 'Name'), ('Record_ID', 10, 'Record_ID'),
              ('סוג רשומה', 11, 'Record_Type'), ('תיאור', 60, 'Description'),
              ('שירותים', 30, 'Services'), ('כתובת', 22, 'Address'), ('מקור', 22, 'Source_Name'),
              ('קישור למקור', 28, 'Source_URL'), ('איכות טקסט', 11, 'Text_Quality'),
              ('Proposed_Category (מה שרשום היום)', 24, 'Proposed_Category'),
              ('True_Category (את/ה קובע/ת)', 28, 'True_Category'), ('הערה', 30, 'Note')]
    rows = []
    for k, (_, r) in enumerate(d.iterrows(), 1):
        row = {c: s(r[c]) for _, _, c in cols_v if c in d.columns}
        row['n'] = k
        row['Proposed_Category'] = CODE2OPT.get(s(r['Primary_Category']), '')
        rows.append(row)
    tv, pv, nv = write_sheet(ws_v, cols_v, rows, len(OPTIONS))

    # ---- OSM (in city, not already in v0.2) ----
    o = s_[s_['Stage'].str.startswith('B') & (s_['Decision'] != 'OUT_OF_SCOPE')
           & s_['In_ReCircle_v0_2'].isnull()].copy()
    order = {'REVIEW': 0, 'INCLUDE': 1, 'EXCLUDE': 2}
    o['_o'] = o['Decision'].map(order)
    o['_nn'] = o['Name'].isnull().astype(int)
    o = o.sort_values(['_o', '_nn', 'Business_Type', 'Name'])

    def proposed(r):
        if r['Decision'] == 'EXCLUDE':
            return CODE2OPT['NOT_SUSTAINABLE']
        return CODE2OPT.get(s(r['Primary_Category']), '')

    cols_o = [('#', 5, 'n'), ('שם', 26, 'Name'), ('Screen_ID', 16, 'Screen_ID'),
              ('סוג עסק (OSM)', 20, 'Business_Type'), ('כתובת', 22, 'Address'),
              ('אתר', 24, 'Website'), ('קישור ל-OSM', 24, 'Source_URL'),
              ('החלטת סינון', 11, 'Decision'), ('נימוק הסינון', 50, 'Decision_Reason'),
              ('Proposed_Category (מה שרשום היום)', 24, 'Proposed_Category'),
              ('True_Category (את/ה קובע/ת)', 28, 'True_Category'), ('הערה', 30, 'Note')]
    rows = []
    for k, (_, r) in enumerate(o.iterrows(), 1):
        row = {c: s(r[c]) for _, _, c in cols_o if c in o.columns}
        row['n'] = k
        row['Proposed_Category'] = proposed(r)
        rows.append(row)
    to, po, no = write_sheet(ws_o, cols_o, rows, len(OPTIONS))

    # ---- summary (live formulas) ----
    summ.sheet_view.rightToLeft = True
    hdr = ['גיליון', 'שורות', 'תויגו', 'נשארו', 'מסכים עם המוצע', 'שונה מהמוצע', 'אחוז הסכמה']
    for j, h in enumerate(hdr, 1):
        c = summ.cell(row=1, column=j, value=h)
        c.fill, c.font = HEAD_FILL, HEAD_FONT
        summ.column_dimensions[c.column_letter].width = 16
    for i, (name, t, p, n) in enumerate([('v0.2', tv, pv, nv), ('OSM', to, po, no)], 2):
        T = "'%s'!%s2:%s%d" % (name, t, t, n)
        P = "'%s'!%s2:%s%d" % (name, p, p, n)
        summ.cell(row=i, column=1, value=name)
        summ.cell(row=i, column=2, value=n - 1)
        summ.cell(row=i, column=3, value='=COUNTA(%s)' % T)
        summ.cell(row=i, column=4, value='=B%d-C%d' % (i, i))
        summ.cell(row=i, column=5, value='=SUMPRODUCT((%s<>"")*(%s=%s))' % (T, T, P))
        summ.cell(row=i, column=6, value='=C%d-E%d' % (i, i))
        summ.cell(row=i, column=7, value='=IF(C%d=0,"",E%d/C%d)' % (i, i, i)).number_format = '0.0%'
    summ.cell(row=5, column=1, value='קטגוריה').font = Font(bold=True)
    summ.cell(row=5, column=2, value='v0.2').font = Font(bold=True)
    summ.cell(row=5, column=3, value='OSM').font = Font(bold=True)
    summ.column_dimensions['A'].width = 34
    for i, opt in enumerate(OPTIONS, 6):
        summ.cell(row=i, column=1, value=opt)
        summ.cell(row=i, column=2, value="=COUNTIF('v0.2'!%s2:%s%d,A%d)" % (tv, tv, nv, i))
        summ.cell(row=i, column=3, value="=COUNTIF('OSM'!%s2:%s%d,A%d)" % (to, to, no, i))

    # ---- instructions ----
    ins.sheet_view.rightToLeft = True
    ins.column_dimensions['A'].width = 34
    ins.column_dimensions['B'].width = 90
    lines = [
        ('תיוג אמת (Ground Truth) ל-ReCircle', ''),
        ('', ''),
        ('מה עושים', 'בכל שורה בוחרים בעמודה הצהובה True_Category את הקטגוריה הנכונה מהתפריט הנפתח (חץ בתא).'),
        ('', 'החלטה לפי שיקול הדעת שלך. העמודה Proposed_Category היא רק מה שרשום היום, לא תשובה.'),
        ('צבעים', 'ירוק = בחרת כמו המוצע. כתום = בחרת אחרת (זה בדיוק מה שמעניין למדידה).'),
        ('גיליון v0.2', '%d הרשומות של סט הנתונים למודל. זה העיקר.' % (nv - 1)),
        ('גיליון OSM', '%d עסקים מ-OSM בתוך תל אביב שלא נכנסו ל-v0.2. מסודר: REVIEW, INCLUDE, ואז EXCLUDE. '
                       'אופציונלי, בעיקר לבדיקת הסינון מקיים/לא מקיים. מחוץ לעיר (658) לא נכלל.' % (no - 1)),
        ('סיכום', 'מונה כמה תויגו, כמה נשארו ואחוז ההסכמה, מתעדכן לבד.'),
        ('טיפים', 'אפשר לסנן לפי עמודה (חץ בכותרת). מקור הוא קישור: לחיצה פותחת אותו. לא לשנות שמות גיליונות או עמודות.'),
        ('', 'אם אין מספיק מידע: "לא בטוח" + הערה. שדה ריק = עוד לא תויג.'),
        ('', ''),
        ('קטגוריה', 'הגדרה קצרה'),
    ]
    for i, (a, b) in enumerate(lines, 1):
        ins.cell(row=i, column=1, value=a or None).font = Font(bold=bool(a))
        ins.cell(row=i, column=2, value=b or None).alignment = Alignment(wrap_text=True, vertical='top')
    ins['A1'].font = Font(bold=True, size=14)
    base = len(lines) + 1
    for i, (c, h, dfn) in enumerate(CATS):
        ins.cell(row=base + i, column=1, value=c + SEP + h)
        ins.cell(row=base + i, column=2, value=dfn).alignment = Alignment(wrap_text=True)

    wb.active = 1
    wb.save(OUT)
    print('wrote %s  (v0.2: %d rows, OSM: %d rows)' % (OUT, nv - 1, no - 1))


if __name__ == '__main__':
    main()
