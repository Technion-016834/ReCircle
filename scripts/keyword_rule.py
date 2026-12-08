"""Keyword-rule baseline for Primary_Category (ReCircle).

A transparent, hand-written rule: no learning. It answers the question
"do we even need ML, or is searching for obvious words enough?"

How it works
1. Text = Name + Description_ML + Services, lower-cased.
2. For every class, count how many of its keywords appear in the text
   (substring match, so "תיקון" also matches "תיקונים").
3. The class with the most hits wins. Ties go to the class listed first in
   PRIORITY (more specific activities before broad ones).
4. No keyword at all -> fall back to the majority class (REPAIR), exactly like
   the majority baseline, so the rule is never worse than "always REPAIR" by design.

The keyword lists were written from domain knowledge (what a person would
type to describe each activity) and fixed before evaluation. They are NOT
tuned on the data: tuning them until the score rises would leak the test set.
"""
import re

KEYWORDS = {
    "FOOD_RESCUE": [
        "הצלת מזון", "מזון", "אוכל", "מקרר", "עודפי", "סוף יום", "מאפייה", "מאפיה",
        "לחם", "ארוחה", "בנק מזון", "פירות", "ירקות", "food", "leket", "spareeat",
    ],
    "SUSTAINABLE_SHOPPING": [
        "ללא אריזה", "בתפזורת", "מילוי חוזר", "refill", "zero waste", "אפס פסולת",
        "אורגני", "שוק איכרים", "חקלאי", "מקומי", "הוגן", "טבעוני", "רב פעמי",
    ],
    "ECO_ART": [
        "אמנות", "אמן", "אמנית", "סדנה", "סדנת", "יצירה", "תערוכה", "עיצוב", "מעצב",
        "חומרים ממוחזרים", "אפסייקלינג", "upcycl", "פסל",
    ],
    "SHARING": [
        "החלפה", "החלפות", "השאלה", "השאלת", "ספריית", "ספריה", "ארון", "שיתוף",
        "שיתופי", "נתינה", "ללא עלות", "בחינם", "חינם", "swap", "free",
    ],
    "SECOND_HAND": [
        "יד שנייה", "יד שניה", "וינטג", "vintage", "משומש", "בגדים", "פשפשים",
        "יריד", "אנטיק", "עתיקות", "קונסיגנציה", "thrift", "second hand",
    ],
    "REPAIR": [
        "תיקון", "מתקן", "תיקונים", "סנדלר", "מתפרה", "חייט", "תופרת", "רפד", "שען",
        "בעל מלאכה", "מעבדה", "שיפוץ", "repair", "fix",
    ],
    "NATURE_COMMUNITY": [
        "גינה", "גינת", "גינון", "קהילתי", "קהילה", "טבע", "עצים", "שתילה", "קומפוסט",
        "סביבה", "סביבתי", "מרכז קיימות", "התנדבות", "garden",
    ],
}
PRIORITY = list(KEYWORDS)          # tie-break order (specific -> broad)
FALLBACK = "REPAIR"                # majority class


def text_of(row):
    parts = [row.get("Name"), row.get("Description_ML"), row.get("Services")]
    return " ".join(str(p) for p in parts if isinstance(p, str)).lower()


def hits(text):
    """{class: number of its keywords found in text}"""
    return {c: sum(1 for k in kws if k.lower() in text) for c, kws in KEYWORDS.items()}


def predict_one(text):
    h = hits(text)
    best = max(h.values())
    if best == 0:
        return FALLBACK, False
    for c in PRIORITY:
        if h[c] == best:
            return c, True


def predict(df):
    """Returns (predictions list, matched list: did any keyword fire?)"""
    out = [predict_one(text_of(r)) for r in df.to_dict("records")]
    return [p for p, _ in out], [m for _, m in out]
