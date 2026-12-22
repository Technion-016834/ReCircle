"""ReCircle: suggests one of 7 categories for a place, from its text.

Loads model/pipeline.joblib (saved by scripts/train_pipeline.py) and never trains.
Run locally: streamlit run streamlit_app.py
"""
import json
from html import escape
from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

ROOT = Path(__file__).parent
CLASSES = {  # code: (Hebrew name, what belongs in it)
    "REPAIR": ("תיקון", "סנדלרים, מתפרות, רפדים ומעבדות תיקון"),
    "NATURE_COMMUNITY": ("טבע וקהילה", "גינות קהילתיות, קומפוסט ופעילות סביבתית"),
    "SECOND_HAND": ("יד שנייה", "חנויות יד שנייה, וינטג׳ ושווקי פשפשים"),
    "SHARING": ("שיתוף", "ארונות החלפה, השאלת ציוד ומסירה בחינם"),
    "ECO_ART": ("אמנות אקולוגית", "יצירה ועיצוב מחומרים ממוחזרים"),
    "FOOD_RESCUE": ("הצלת מזון", "מקררים קהילתיים ומכירת עודפי מזון"),
    "SUSTAINABLE_SHOPPING": ("קנייה מקיימת", "קנייה ללא אריזה, שווקי איכרים ומוצרים מקיימים"),
}
METHODS = {
    "Baseline: always REPAIR": "Baseline: תמיד תיקון", "Keyword rule": "כלל מילות מפתח",
    "Logistic Regression": "Logistic Regression (נבחר)", "Decision Tree": "עץ החלטה",
    "Random Forest": "Random Forest",
}
FIELDS = ("name", "description", "services")
MIN_KNOWN = 0.5  # share of familiar letter sequences; every train place had at least 0.51 in cross-validation

st.set_page_config(page_title="ReCircle: לאיזו קטגוריה שייך המקום?", page_icon="♻️", layout="centered")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Assistant:wght@400;600;700&family=Rubik:wght@700&display=swap');
.stApp, .stApp p, .stApp label, .stApp input, .stApp textarea, .stApp button {font-family: Assistant, "Segoe UI", Arial, sans-serif}
.stMain, .stMain input, .stMain textarea {direction: rtl; text-align: right}
.stMain .stMarkdown, .stMain .stMarkdown * {text-align: right}
.stMain h1, .stMain h2, .stMain h3 {font-family: Rubik, Arial, sans-serif; text-align: right}
.stMain [data-testid="InputInstructions"] {display: none}
.answer {font: 700 2.6rem/1.15 Rubik, Arial, sans-serif; color: #0a7a45; margin: .2rem 0}
.bar {display: grid; grid-template-columns: 8em minmax(0, 1fr) 3em; gap: .7em; align-items: center; margin: .4em 0}
.bar i {display: block; height: 16px; border-radius: 3px; background: #a9cdb9}
.bar.top {font-weight: 700} .bar.top i {background: #0a7a45}
.bar span:last-child {font-variant-numeric: tabular-nums}
.rtl {width: 100%; border-collapse: collapse; margin-bottom: 1rem}
.rtl th, .rtl td {text-align: right; padding: .5em .4em; border: 0; border-bottom: 1px solid #d5e0d9}
.rtl .pick {background: #eef5f0; font-weight: 700}
</style>""", unsafe_allow_html=True)


@st.cache_resource
def load_model():
    info = json.loads((ROOT / "model" / "model_info.json").read_text(encoding="utf-8"))
    return joblib.load(ROOT / "model" / "pipeline.joblib"), info


@st.cache_data
def load_test_places():
    df = pd.read_csv(ROOT / "data" / "v0.2" / "recircle_dataset_v0.2.csv", encoding="utf-8-sig")
    return df[df["Record_ID"].isin(load_model()[1]["test_ids"])].fillna("")


def predict(name, description, services):
    """Classes from most to least likely, or None when most of the text is unfamiliar to the model."""
    pipeline, _ = load_model()
    tfidf = pipeline.named_steps["prepare"].named_transformers_["text"]
    grams = [g for g in tfidf.build_analyzer()(f"{name} {description} {services}") if len(g.strip()) > 1]
    if sum(g in tfidf.vocabulary_ for g in grams) < MIN_KNOWN * max(len(grams), 1):
        return None
    row = pd.DataFrame({"text": [f"{name} | {description} | {services}"]})
    return sorted(zip(pipeline.predict_proba(row)[0], pipeline.classes_), reverse=True)


def main_words(text, label, limit=4):
    """The words that pushed the model most towards label: tf-idf x weight, summed over each word's letters."""
    pipeline, _ = load_model()
    tfidf = pipeline.named_steps["prepare"].named_transformers_["text"]
    weights = pipeline.named_steps["model"].coef_[list(pipeline.classes_).index(label)]
    push = {}
    for word in text.split():
        clean = word.strip(".,:;!?()\"'|-")
        if len(clean) > 1:
            ids = [tfidf.vocabulary_[g] for g in tfidf.build_analyzer()(word) if g in tfidf.vocabulary_]
            push[clean] = push.get(clean, 0) + sum(tfidf.idf_[i] * weights[i] for i in ids)
    return [w for w in sorted(push, key=push.get, reverse=True) if push[w] > 0][:limit]


def fill_random_place():
    place = load_test_places().sample(1).iloc[0]
    for field, column in zip(FIELDS, ("Name", "Description_ML", "Services")):
        st.session_state[field] = place[column]
    st.session_state.asked = tuple(st.session_state[f] for f in FIELDS)
    st.session_state.recorded = place["Primary_Category"]


def ask():
    asked = tuple(st.session_state[f].strip() for f in FIELDS)
    if asked != tuple(v.strip() for v in st.session_state.get("asked", ())):
        st.session_state.recorded = None
    st.session_state.asked = asked


def show_answer(asked):
    if not any(v.strip() for v in asked):
        st.warning("כתבו שם או תיאור של מקום, ואז לחצו על הכפתור.")
        return
    ranked = predict(*asked)
    if ranked is None:
        st.warning("רוב הטקסט לא מוכר למודל, ולכן אין לו תשובה. נסו לתאר בעברית, במשפט, מה עושים במקום.")
        return
    (top_p, top), (_, second) = ranked[:2]
    st.markdown(f'<div class="answer">{CLASSES[top][0]}, {top_p:.0%}</div>{CLASSES[top][1]}', unsafe_allow_html=True)

    recorded = st.session_state.get("recorded")
    if recorded:
        if recorded == top:
            st.success("המודל צדק: זו גם הקטגוריה הרשומה במאגר.")
        else:
            st.error(f"המודל טעה: במאגר רשום {CLASSES[recorded][0]}.")
    if top_p >= load_model()[1]["threshold"]:
        st.write(f"מעל סף הביטחון ({load_model()[1]['threshold']:.0%}), ולכן אפשר להציע את הקטגוריה הזו.")
    else:
        st.warning(f"המודל לא בטוח. כדאי שאדם יבדוק. האפשרות השנייה: {CLASSES[second][0]}.")

    st.markdown("".join(
        f'<div class="bar{" top" if c == top else ""}"><span>{CLASSES[c][0]}</span>'
        f'<span><i style="width:{100 * p:.1f}%"></i></span><span>{p:.0%}</span></div>' for p, c in ranked),
        unsafe_allow_html=True)
    words = main_words(" | ".join(asked), top)
    if words:
        st.markdown(f"<p>המילים שהשפיעו הכי הרבה: <b>{escape(', '.join(words))}</b></p>", unsafe_allow_html=True)


st.title("לאיזו קטגוריה שייך המקום?")
st.write("ReCircle ממפה מקומות של צריכה מקיימת בתל אביב-יפו. מתארים מקום, והמודל מציע לו אחת מ-7 קטגוריות.")
try_it, about = st.tabs(["סיווג מקום", "על המודל"])

with try_it:
    st.button("מלאו לי מקום אמיתי שהמודל לא ראה באימון", on_click=fill_random_place)
    with st.form("place"):
        st.text_input("שם המקום", key="name", placeholder="למשל: הסנדלרייה של דוד", max_chars=200)
        st.text_area("מה עושים שם?", key="description", placeholder="למשל: תיקון נעליים ותיקים, החלפת סוליות",
                     max_chars=3000)
        st.text_input("שירותים (לא חובה)", key="services", max_chars=500)
        st.form_submit_button("לאיזו קטגוריה?", type="primary", on_click=ask)
    if "asked" in st.session_state:
        show_answer(st.session_state.asked)

with about:
    _, info = load_model()
    n = info["test_rows"]
    results = pd.read_csv(ROOT / "reports" / "m3" / "test_results.csv", encoding="utf-8-sig", index_col="method")
    st.subheader(f"המודל צדק ב-{info['test_correct']} מתוך {n} מקומות שלא ראה")
    st.write(f"הוא אומן על {info['train_rows']} מקומות אחרים. מחיר הטעות אחיד: כל טעות עולה 1, "
             "כי בכל טעות שלחנו משתמש למקום הלא נכון.")
    st.markdown('<table class="rtl"><tr><th>שיטה</th><th>צדק</th><th>מחיר (טעויות)</th><th>Macro-F1</th></tr>' + "".join(
        f'<tr{" class=pick" if m == "Logistic Regression" else ""}><td>{he}</td><td>{results.correct[m]}</td>'
        f'<td>{n - results.correct[m]}</td><td>{results.macro_F1[m]:.2f}</td></tr>' for m, he in METHODS.items())
        + "</table>", unsafe_allow_html=True)
    st.subheader("איך הוא מחליט")
    st.write("הטקסט מפורק לרצפים של 2 עד 4 אותיות (TF-IDF), ולכל רצף יש משקל בכל קטגוריה (Logistic Regression). "
             "הקטגוריה עם הסכום הגבוה ביותר היא התשובה.")
    st.subheader("מתי לבדוק אותו")
    st.write(f"מתחת ל-{info['threshold']:.0%} ביטחון האפליקציה מבקשת בדיקה של אדם. הסף נקבע על מקומות האימון בלבד. "
             f"מתוך {n} מקומות הבדיקה, {info['test_above_threshold']} עברו אותו, ו-{info['test_wrong_above_threshold']} מהם היו טעות.")
    st.write("המודל טועה בעיקר באירועים ובמקומות שמשלבים שתי קטגוריות. הוא מכיר רק את תל אביב-יפו, "
             "ולא בודק אם המקום באמת מקיים.")
    st.link_button("הקוד והנתונים ב-GitHub", "https://github.com/Technion-016834/ReCircle")
