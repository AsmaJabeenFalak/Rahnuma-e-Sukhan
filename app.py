# -*- coding: utf-8 -*-
"""
عظیمؔ رہنماء سخن — Gemini 4 Hydrogen، یکجا تخلیق، عروضی تقطیع اور خودکار استادانہ تنقید و نکھار
"""
import os
import re
import html as _h
import time
import json
import logging
import urllib.parse
from collections import Counter

import requests
import streamlit as st
from google import genai
from google.genai import types

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("azeem")

st.set_page_config(page_title="عظیمؔ رہنماء سخن", page_icon="✒️", layout="centered")

# ==============================================================
#  انداز (نستعلیق اور RTL)
# ==============================================================
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Nastaliq+Urdu:wght@400;600;700&display=swap');
.urdu-rtl, .urdu-rtl p, .urdu-rtl li, .urdu-rtl h1, .urdu-rtl h2, .urdu-rtl h3, .urdu-rtl div,
.urdu-rtl table, .urdu-rtl th, .urdu-rtl td {
    direction: rtl !important; text-align: right !important;
    font-family: 'Jameel Noori Nastaleeq', 'Mehr Nastaliq Web', 'Noto Nastaliq Urdu', serif !important;
    font-size: 21px !important; line-height: 2.8 !important;
}
.sher-block {
    direction: rtl !important; text-align: right !important;
    font-family: 'Jameel Noori Nastaleeq', 'Mehr Nastaliq Web', 'Noto Nastaliq Urdu', serif !important;
    font-size: 23px !important; line-height: 3.0 !important;
    padding: 14px 20px; border-right: 3px solid #d4af37;
    background-color: rgba(255, 255, 255, 0.03); border-radius: 6px; margin-bottom: 14px;
}
.naqqad-box {
    direction: rtl !important; text-align: right !important;
    font-family: 'Jameel Noori Nastaleeq', 'Noto Nastaliq Urdu', serif !important;
    font-size: 19px !important; line-height: 2.7 !important;
    padding: 14px 18px; border-right: 3px solid #2e7d32;
    background-color: rgba(46, 125, 50, 0.08); border-radius: 6px;
    margin-top: 14px; margin-bottom: 14px;
}
textarea[data-testid="stChatInputTextArea"], input[type="text"], textarea {
    direction: rtl !important; text-align: right !important;
    font-family: 'Jameel Noori Nastaleeq', 'Noto Nastaliq Urdu', sans-serif !important;
    font-size: 18px !important; line-height: 2.2 !important;
}
.stCodeBlock code {
    direction: rtl !important; text-align: right !important;
    font-family: 'Jameel Noori Nastaleeq', 'Noto Nastaliq Urdu', serif !important;
    font-size: 18px !important; line-height: 2.6 !important;
}
</style>
""", unsafe_allow_html=True)

st.markdown("<h1 class='urdu-rtl'>✒️ عظیمؔ رہنماء سخن</h1>", unsafe_allow_html=True)
st.markdown("<p class='urdu-rtl' style='color: gray; font-size: 17px;'>Gemini 4 Hydrogen، یکجا تخلیق، عروض ڈاٹ کام سے تقطیع اور سخت گیر تنقید</p>",
            unsafe_allow_html=True)

# ==============================================================
#  ترتیبات
# ==============================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
NAMOONE_FILE = os.path.join(BASE_DIR, "namoone.txt")
BURA_NAMOONE_FILE = os.path.join(BASE_DIR, "bura_namoone.txt")
HISTORY_FILE = os.path.join(BASE_DIR, "chat_history.json")
DIWAN_FILE = os.path.join(BASE_DIR, "diwan.json")
HEADERS = {"User-Agent": "Mozilla/5.0 (Urdu poetry helper)"}
HISTORY_LIMIT = 6

PREFERRED_MODELS = ["gemini-4-hydrogen", "gemini-4-neon", "gemini-2.5-pro", "gemini-2.5-flash"]


def _secret_key():
    try:
        return st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        return os.environ.get("GEMINI_API_KEY", "")


# ==============================================================
#  محفوظ چیٹ اور دیوان
# ==============================================================
def _load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (ValueError, OSError) as e:
            log.warning("%s نہیں کھلی: %s", path, e)
    return default


def _save_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError as e:
        log.warning("%s محفوظ نہیں ہوئی: %s", path, e)


def load_chat_history():
    data = _load_json(HISTORY_FILE, [])
    return data if isinstance(data, list) else []


def save_chat_history(messages):
    _save_json(HISTORY_FILE, messages)


def diwan_add(sher, verdict, reason):
    diwan = _load_json(DIWAN_FILE, [])
    diwan.append({"sher": sher.strip(), "verdict": verdict, "reason": reason.strip(),
                  "time": time.strftime("%Y-%m-%d %H:%M")})
    _save_json(DIWAN_FILE, diwan)


def diwan_examples(k=5):
    diwan = _load_json(DIWAN_FILE, [])
    good = [d for d in diwan if d.get("verdict") == "قبول"][-k:]
    bad = [d for d in diwan if d.get("verdict") == "رد"][-k:]
    out = []
    if good:
        out.append("صارف کے پسند کیے ہوئے اشعار (اس معیار اور لہجے کو سامنے رکھیں):\n" + "\n\n".join(
            f"{d['sher']}\n(وجہ: {d['reason'] or 'درج نہیں'})" for d in good))
    if bad:
        out.append("صارف کے رد کیے ہوئے اشعار (ایسی کمزور زبان ہرگز نہ لکھیں):\n" + "\n\n".join(
            f"{d['sher']}\n(وجہ: {d['reason'] or 'درج نہیں'})" for d in bad))
    return "\n\n".join(out)


# ==============================================================
#  سائیڈ بار
# ==============================================================
form_prompt = ""

with st.sidebar:
    st.header("ترتیبات")
    api_key_input = st.text_input("Gemini API Key (secrets.toml میں ہو تو خالی چھوڑیں):",
                                  value="", type="password")
    api_key = api_key_input.strip() or _secret_key()
    if not api_key:
        st.error("API کلید نہیں ملی۔ بائیں خانے میں کلید لکھیں یا .streamlit/secrets.toml میں GEMINI_API_KEY درج کریں۔")
        st.stop()

    max_islah = st.slider("عروضی و فنی اصلاح کے مراحل", 1, 5, 3)

    if st.button("🗑️ نئی گفتگو شروع کریں"):
        st.session_state.messages = []
        save_chat_history([])
        st.rerun()

    st.markdown("---")
    st.subheader("📝 غزل کی فرمائش")
    with st.form("ghazal_form"):
        f_bahr = st.selectbox("۱۔ بحر اور ارکان:", [
            "ہزج مثمن سالم (مفاعیلن مفاعیلن مفاعیلن مفاعیلن)",
            "رمل مثمن محذوف (فاعلاتن فاعلاتن فاعلاتن فاعلن)",
            "ہزج مسدس محذوف (مفاعیلن مفاعیلن فعولن)",
            "متقارب مثمن سالم (فعولن فعولن فعولن فعولن)",
            "مضارع مثمن اخرب مکفوف محذوف (مفعول فاعلات مفاعیل فاعلن)",
            "خودکار (ماڈل خود طے کرے)",
        ])
        f_tadad = st.selectbox("۲۔ اشعار کی تعداد:", ["5 اشعار", "7 اشعار", "9 اشعار"], index=0)
        f_rang = st.selectbox("۳۔ رنگ:", [
            "فانیؔ بدایونی کا رنگ (سادہ، برجستہ، یاسیت و طنزِ لطیف)",
            "کلاسیکی / عمومی", "عشقیہ", "صوفیانہ", "فلسفیانہ",
        ])
        f_mauzoo = st.text_input("۴۔ موضوع (اختیاری):")
        f_apna = st.text_area("۵۔ اپنا مطلع (اختیاری):", height=72,
                              placeholder="اگر اپنا مطلع دیں تو پوری غزل اسی زمین میں کہی جائے گی")
        if st.form_submit_button("✨ غزل تخلیق کریں"):
            n_val = int(re.search(r"\d+", f_tadad).group())
            parts = [f"تخلص «عظیمؔ» کے ساتھ پورے {n_val} اشعار کی ایک مکمل، رواں، باقافیہ و باردیف غزل کہیں۔",
                     f"رنگ و اسلوب: {f_rang}"]
            if not f_bahr.startswith("خودکار"):
                parts.append(f"مقررہ بحر اور ارکان: {f_bahr}")
            if f_mauzoo.strip():
                parts.append(f"موضوع: {f_mauzoo.strip()}")
            if f_apna.strip():
                parts.append("صارف کا اپنا مطلع (اسے پہلا شعر رکھیں اور پوری غزل اسی کی بحر، قافیہ اور ردیف پر کہیں):\n"
                             + f_apna.strip())
            form_prompt = "\n".join(parts)

    st.markdown("---")
    st.subheader("📚 دیوان میں فیصلہ درج کریں")
    with st.form("diwan_form", clear_on_submit=True):
        d_sher = st.text_area("شعر:", height=80)
        d_verdict = st.radio("فیصلہ:", ["قبول", "رد"], horizontal=True)
        d_reason = st.text_input("وجہ:")
        if st.form_submit_button("محفوظ کریں") and d_sher.strip():
            diwan_add(d_sher, d_verdict, d_reason)
            st.success("دیوان میں درج ہو گیا۔")

    st.markdown("---")
    st.markdown("""
    <div class='urdu-rtl' style='font-size: 15px;'>
    <b>چیٹ کے خاص احکام:</b><br>
    • <code>تقطیع:</code> اشعار کی تقطیع<br>
    • <code>لغت:</code> رومن لفظ، جیسے <code>لغت: motabar</code><br>
    • <code>سرقہ:</code> ریختہ پر مشابہت کی تلاش
    </div>
    """, unsafe_allow_html=True)

client = genai.Client(api_key=api_key)


@st.cache_data(ttl=3600, show_spinner=False)
def _available_models(key_hint):
    try:
        return sorted(m.name.replace("models/", "") for m in client.models.list()
                      if "gemini" in m.name and "exp" not in m.name and "image" not in m.name and "tts" not in m.name)
    except Exception as e:
        log.warning("ماڈلوں کی فہرست نہیں ملی: %s", e)
        return []


def get_models():
    avail = _available_models(api_key[-6:])
    have = set(avail)
    models = [m for m in PREFERRED_MODELS if not have or m in have]
    for m in avail:
        if m not in models and ("hydrogen" in m or "neon" in m or "pro" in m or "flash" in m):
            models.append(m)
    return models or PREFERRED_MODELS


# ==============================================================
#  عروض ڈاٹ کام
# ==============================================================
@st.cache_data(ttl=7 * 24 * 3600, show_spinner=False)
def _aruuz_cached(endpoint, text):
    url = "https://aruuz.com/api/default/" + endpoint + "/" + urllib.parse.quote(text.strip())
    for _ in range(2):
        try:
            r = requests.get(url, headers=HEADERS, timeout=45)
            if r.status_code == 200:
                data = r.json()
                flag = str(data.get("result", data.get("Result", ""))).upper() if isinstance(data, dict) else ""
                if flag == "ERROR":
                    return {"error": data.get("message") or data.get("Message") or "کوئی مانوس بحر نہیں ملی"}
                return data if isinstance(data, list) else [data]
            if r.status_code == 404:
                return {"error": "کوئی مانوس بحر نہیں ملی"}
        except (requests.RequestException, ValueError) as e:
            log.info("عروض ڈاٹ کام: %s", e)
        time.sleep(0.8)
    raise RuntimeError("عروض ڈاٹ کام سے جواب نہیں ملا")


def _aruuz_call(endpoint, text):
    try:
        return _aruuz_cached(endpoint, text)
    except Exception as e:
        return {"error": str(e)}


def _lines(text):
    return [l.strip() for l in text.splitlines() if l.strip()]


def taqti_check(text):
    lines = _lines(text)
    results = []
    for i in range(0, len(lines), 2):
        pair = lines[i:i + 2]
        data = _aruuz_call("getislah", "\n".join(pair))
        if isinstance(data, dict):
            for l in pair:
                results.append({"line": l, "meter": "", "feet": "", "words": [], "codes": [],
                                "bad_words": [], "note": data["error"]})
            continue
        for l, d in zip(pair, data):
            words = d.get("words", [])
            errs = d.get("error", [False] * len(words))
            codes = d.get("islah") or d.get("codes") or [""] * len(words)
            bad = []
            for w, e, c in zip(words, errs, list(codes) + [""] * len(words)):
                if e and "?" not in str(c):
                    bad.append(w)
            results.append({
                "line": l,
                "meter": (d.get("meterName") or "").strip(),
                "feet": (d.get("feet") or "").strip(),
                "words": words,
                "codes": d.get("islah") or d.get("codes", []),
                "bad_words": bad,
                "note": "",
            })
    meters = [r["meter"] for r in results if r["meter"]]
    target = Counter(meters).most_common(1)[0][0] if meters else ""
    for r in results:
        r["ok"] = bool(r["meter"]) and r["meter"] == target and not r["bad_words"] and not r["note"]
    return results, target


def taqti_report(results, target):
    if not results:
        return "کوئی مصرع نہیں ملا۔"
    out = [f"**عروض ڈاٹ کام کے مطابق بحر:** {target or 'معلوم نہیں ہو سکی'}", "",
           "| مصرع | تقطیع | نتیجہ |", "|---|---|---|"]
    for r in results:
        codes = " ".join(r["codes"]) if r["codes"] else "-"
        if r["ok"]:
            res = "درست ✅"
        elif r["note"]:
            res = "❌ " + r["note"]
        elif r["bad_words"]:
            res = "❌ وزن ٹوٹا: " + "، ".join(r["bad_words"])
        else:
            res = "❌ دوسری بحر: " + r["meter"]
        out.append(f"| {r['line']} | {codes} | {res} |")
    return "\n".join(out)


# ==============================================================
#  ریختہ لغت اور نمونے
# ==============================================================
@st.cache_data(ttl=7 * 24 * 3600, show_spinner=False)
def rekhta_lughat(lafz_roman: str) -> str:
    base = lafz_roman.strip().lower()
    slugs = dict.fromkeys([base.replace(" ", "-"),
                           base.replace("'", "").replace(" ", "-"),
                           base.replace("-", "").replace(" ", "")])
    for slug in slugs:
        try:
            url = "https://www.rekhtadictionary.com/meaning-of-" + urllib.parse.quote(slug)
            r = requests.get(url, headers=HEADERS, timeout=40)
        except requests.RequestException:
            continue
        page = re.sub(r"<script.*?</script>|<style.*?</style>", "", r.text, flags=re.S)
        i = page.find('class="rdWordExpContainer"')
        if i < 0:
            continue
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page[i:i + 15000]))
        j = text.find("Meaning of")
        if j < 0:
            continue
        text = text[j:].replace("Meaning of See meaning", "").replace("Upload more images", "")
        return _h.unescape(text[:700]).strip()
    return f"ریختہ لغت میں '{lafz_roman}' نہیں ملا۔ دوسرا رومن املا آزمائیں۔"


DEFAULT_NAMOONE = """ہر مصیبت کا دیا ایک تبسم سے جواب / اس طرح گردشِ دوراں کو رلایا میں نے (فانیؔ)
زندگی جبر ہے اور جبر کے آثار نہیں / ہائے اس قید کو زنجیر بھی درکار نہیں (فانیؔ)
موجوں کی سیاست سے مایوس نہ ہو فانیؔ / گرداب کی ہر تہہ میں ساحل نظر آتا ہے (فانیؔ)
میں سو گیا تو زمانے کی کھل گئیں آنکھیں / میں جاگتا تھا تو سویا ہوا زمانہ تھا (فانیؔ)"""


def load_namoone():
    if os.path.exists(NAMOONE_FILE):
        with open(NAMOONE_FILE, encoding="utf-8") as f:
            txt = f.read().strip()
            if txt:
                return txt
    return DEFAULT_NAMOONE


# ==============================================================
#  شاعر اور سخت گیر ناقد کا دوہرا نظام
# ==============================================================
def build_system():
    return f"""آپ اردو غزل کے صاحبِ فن استاد شاعر اور سخت گیر عروضی و ادبی ناقد ہیں۔ تخلص «عظیمؔ» ہے۔ ہمیشہ خالص اور مستند اردو رسم الخط میں لکھیں۔

فانیؔ بدایونی کے اسلوبیاتی نمونے (صرف لب و لہجہ، سادگی، یاسیت اور تضادِ خیال سمجھنے کے لیے—ہر شعر سو فیصد طبع زاد ہو):
{load_namoone()}

{diwan_examples()}

غزل کہنے اور پرکھنے کے لازمی فنی اصول:
۱۔ **قافیہ اور ردیف:** ایک سادہ ردیف (مثلاً: *اب بھی، نہیں، کیا ہے، ہو گیا*) اور ہم وزن، خالص اردو قوافی مقرر کریں۔ کوئی قافیہ دہرایا نہ جائے، ایطائے جلی و خفی سے پرہیز کریں۔
۲۔ **مطلع (پہلا شعر):** مطلع کے **دونوں مصرعوں** میں قافیہ اور **بعینہ ایک ہی ردیف** آنا لازمی ہے (مثلاً اگر ردیف «میں ہے» ہے تو دونوں مصرعے «... میں ہے» پر ختم ہوں، پہلے مصرعے میں ردیف کا کوئی لفظ چھوٹنے نہ پائے)۔
۳۔ **پہلے مصرعِ ثانی سوچیں:** ہر شعر کا دوسرا مصرع (قافیہ + ردیف والا) پہلے پختہ اور رواں بنائیں، پھر پہلا مصرع اٹھائیں۔ غیر مطلع شعر کا پہلا مصرع ردیف کے کسی لفظ پر ختم نہ ہو۔
۴۔ **زبان، حشو اور محاورے کی سخت جانچ:**
   - تذکیر و تانیث اور نحوی ساخت بالکل درست ہو (مثلاً ایک ہی مصرعے میں دو بار «میں» یا غیر ضروری «تو، بھی، ہی، اب، اک، سا، سی» ہرگز نہ آئیں)۔
   - ایک ہی شعر میں ایک لفظ دو بار دہرایا نہ جائے۔ گھڑے ہوئے الفاظ ہرگز نہیں۔
   - ہر شعر الگ مضمون کا ہو، ٹھوس پیکر ہو اور دوسرا مصرع چونکائے یا موڑ دے۔
۵۔ **مقطع (آخری شعر):** تخلص **«عظیمؔ»** صرف اور صرف **آخری شعر (مقطع)** میں فطری طور پر آئے۔
۶۔ **ہیئت اور ٹیگز:**
   - سب سے پہلے صرف ایک سطر میں **بحر کا نام، ارکان، قوافی اور ردیف** لکھیں۔
   - پوری غزل `[اشعار]` اور `[/اشعار]` ٹیگز کے درمیان رکھیں (ہر مصرع الگ سطر میں، ہر شعر کے بعد ایک خالی سطر)۔
   - اشعار کے بعد `[تنقید]` اور `[/تنقید]` کے درمیان ہر شعر کا مختصر، بے لاگ اور استادانہ فنی جائزہ (خوبی، حشو، ردیف/قافیہ یا محاورے کی کیفیت) ضرور لکھیں۔"""


def make_msg(role, text):
    return types.Content(role=role, parts=[types.Part.from_text(text=text)])


def _generate(contents, temperature=0.80):
    last_err = ""
    for m in get_models():
        cfg = types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=build_system(),
            max_output_tokens=8192,
        )
        for attempt in range(2):
            try:
                r = client.models.generate_content(model=m, contents=contents, config=cfg)
                if r.text:
                    return r.text
            except Exception as e:
                last_err = str(e)
                log.warning("%s: %s", m, last_err[:200])
                if "429" in last_err or "RESOURCE_EXHAUSTED" in last_err:
                    time.sleep(3)
                    break
                time.sleep(1.0)
    raise RuntimeError(last_err or "کسی ماڈل سے جواب نہیں ملا")


# ==============================================================
#  سرقے کی تلاش اور اشعار کی فارمیٹنگ
# ==============================================================
def _link_has(url, misre):
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
        text = re.sub(r"\s+", " ", _h.unescape(re.sub(r"<[^>]+>", " ", r.text)))
        return [m for m in misre if len(m) > 8 and m in text]
    except requests.RequestException:
        return None


def sirqa_check(ashaar):
    prompt = ("site:rekhta.org پر ان اشعار سے ملتے جلتے یا ہوبہو مصرعے تلاش کریں۔ "
              "ملیں تو شاعر کا نام اور لنک دیں، ورنہ لکھیں 'کوئی مشابہت نہیں ملی'۔ اردو میں جواب دیں۔\n\n" + ashaar)
    answer = ""
    for m in get_models():
        try:
            cfg = types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())])
            r = client.models.generate_content(model=m, contents=prompt, config=cfg)
            if r.text:
                answer = r.text
                break
        except Exception as e:
            log.warning("سرقہ %s: %s", m, e)
    if not answer:
        return "⚠️ تلاش نہیں ہو سکی۔"
    misre = _lines(ashaar)
    checks = []
    for url in dict.fromkeys(re.findall(r"https?://[^\s)\]>»]+", answer)):
        found = _link_has(url, misre)
        if found is None:
            checks.append(f"- {url}: صفحہ نہیں کھلا")
        elif found:
            checks.append(f"- {url}: ✅ ہوبہو موجود: " + " / ".join(found))
        else:
            checks.append(f"- {url}: صفحے پر یہ مصرع ہوبہو نہیں ملا، مشابہت کا دعویٰ مشکوک ہے")
    return answer + ("\n\n**لنکوں کی تصدیق:**\n" + "\n".join(checks) if checks else "")


def extract_tag(reply, tag):
    m = re.search(rf"\[{tag}\](.*?)\[/{tag}\]", reply, flags=re.S)
    return m.group(1).strip() if m else ""


def poem_html(poem):
    lines = _lines(poem)
    blocks = []
    for i in range(0, len(lines) - 1, 2):
        blocks.append(f"<div class='sher-block'>{_h.escape(lines[i])}<br>{_h.escape(lines[i+1])}</div>")
    return "\n".join(blocks)


def _strip_tags(reply):
    txt = re.sub(r"\[اشعار\].*?\[/اشعار\]", "", reply, flags=re.S)
    txt = re.sub(r"\[تنقید\].*?\[/تنقید\]", "", txt, flags=re.S)
    return txt.strip()


# ==============================================================
#  چیٹ انٹرفیس
# ==============================================================
if "messages" not in st.session_state:
    st.session_state.messages = load_chat_history()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg.get("html") or f"<div class='urdu-rtl'>{msg['content']}</div>", unsafe_allow_html=True)
        if msg["role"] == "assistant":
            with st.expander("📋 صاف متن کاپی کریں"):
                st.code(msg["content"], language=None)

chat_input_val = st.chat_input("یہاں لکھیں... (غزل کی فرمائش، تقطیع: ، لغت: ، سرقہ: یا کسی شعر پر نقد و اصلاح)")
active_prompt = form_prompt if form_prompt else chat_input_val

if active_prompt:
    msg = active_prompt.strip()
    st.session_state.messages.append({"role": "user", "content": msg})
    save_chat_history(st.session_state.messages)
    with st.chat_message("user"):
        st.markdown(f"<div class='urdu-rtl'>{_h.escape(msg)}</div>", unsafe_allow_html=True)

    with st.chat_message("assistant"):
        status = st.status("⏳ تخلیق، عروضی جانچ اور استادانہ تنقید جاری ہے...", expanded=True)
        final_plain, final_html = "", ""
        try:
            if msg.startswith("تقطیع:"):
                status.update(label="⚖️ عروض ڈاٹ کام پر تقطیع ہو رہی ہے...")
                res, target = taqti_check(msg[len("تقطیع:"):])
                final_plain = taqti_report(res, target)

            elif msg.startswith("لغت:"):
                status.update(label="📖 ریختہ لغت دیکھی جا رہی ہے...")
                final_plain = rekhta_lughat(msg[len("لغت:"):].strip())

            elif msg.startswith("سرقہ:"):
                status.update(label="🔍 ریختہ پر تلاش اور لنکوں کی تصدیق...")
                final_plain = sirqa_check(msg[len("سرقہ:"):])

            else:
                recent = st.session_state.messages[-(HISTORY_LIMIT + 1):-1]
                contents = [make_msg("user" if m["role"] == "user" else "model", m["content"]) for m in recent]
                contents.append(make_msg("user", msg))

                status.update(label="✍️ Gemini 4 Hydrogen کے ساتھ غزل کہی جا رہی ہے...")
                reply = _generate(contents, temperature=0.80)
                poem = extract_tag(reply, "اشعار")

                if poem:
                    results, target = [], ""
                    for round_no in range(1, max_islah + 1):
                        status.update(label=f"⚖️ عروض ڈاٹ کام پر تقطیع (مرحلہ {round_no}/{max_islah})...")
                        results, target = taqti_check(poem)
                        bad = [r for r in results if not r["ok"]]

                        if not bad and round_no > 1:
                            break

                        bad_details = "\n".join(
                            f"- {r['line']} | تقطیع: {' '.join(r['codes'])} | خرابی: {r['note'] or ('وزن ٹوٹا: ' + '، '.join(r['bad_words']) if r['bad_words'] else 'دوسری بحر: ' + r['meter'])}"
                            for r in bad
                        ) if bad else "عروضی وزن تمام مصرعوں کا درست ہے، اب صرف فنی و ادبی نکھار کریں۔"

                        islah_prompt = (
                            f"اب ایک سخت گیر استاد اور ناقد کی نظر سے اپنی اس غزل کا جائزہ لیں:\n"
                            f"۱۔ عروضی صورتحال (اصل بحر «{target}»):\n{bad_details}\n\n"
                            f"۲۔ فنی و ادبی جانچ (لازمی درست کریں):\n"
                            f"- چیک کریں کہ مطلع کے دونوں مصرعوں میں قافیہ اور **بعینہ ایک ہی ردیف** موجود ہو (کوئی لفظ چھوٹا نہ ہو)۔\n"
                            f"- جہاں کہیں حشو (بھرتی کے الفاظ جیسے تو، بھی، ہی، اب، اک)، ایک مصرعے میں لفظ کی تکرار، یا محاورے و تذکیر و تانیث کی کمزوری ہو اسے درست کریں۔\n"
                            f"- درست اور عمدہ مصرعوں کو بلاوجہ نہ چھیڑیں، صرف کمزور یا بے وزن مصرعوں کو بحر «{target}» میں نکھار کر لکھیں۔\n"
                            f"پوری نکھری ہوئی غزل [اشعار] اور [/اشعار] میں، اور اپنا بے لاگ تنقیدی جائزہ [تنقید] اور [/تنقید] میں لکھیں۔"
                        )
                        contents.append(make_msg("model", reply))
                        contents.append(make_msg("user", islah_prompt))

                        status.update(label=f"🧐 سخت گیر ناقدانہ جائزہ اور اصلاح (مرحلہ {round_no}/{max_islah})...")
                        reply = _generate(contents, temperature=0.60)
                        poem = extract_tag(reply, "اشعار") or poem

                    results, target = taqti_check(poem)
                    lines = _lines(poem)
                    pairs = [[lines[i], lines[i+1]] for i in range(0, len(lines)-1, 2)]
                    ghazal_plain = "\n\n".join(f"{a}\n{b}" for a, b in pairs)
                    head_notes = _strip_tags(reply)
                    tanqeed_txt = extract_tag(reply, "تنقید")
                    rep_md = taqti_report(results, target)

                    plain_parts = [p for p in [head_notes, ghazal_plain] if p]
                    if tanqeed_txt:
                        plain_parts.append(f"**ناقد کا جائزہ:**\n{tanqeed_txt}")
                    plain_parts.append(rep_md)
                    final_plain = "\n\n---\n".join(plain_parts)

                    tanqeed_html = f"<div class='naqqad-box'><b>🧐 سخت گیر ناقد کا جائزہ:</b><br>{_h.escape(tanqeed_txt).replace(chr(10), '<br>')}</div>" if tanqeed_txt else ""
                    final_html = (
                        (f"<div class='urdu-rtl'>{head_notes}</div>" if head_notes else "")
                        + poem_html(poem)
                        + tanqeed_html
                        + f"<hr>{rep_md}"
                    )
                else:
                    final_plain = reply

            status.update(label="✅ مکمل ہو گیا!", state="complete", expanded=False)
        except Exception as e:
            log.exception("خرابی")
            final_plain = f"⚠️ خرابی: {e}"
            status.update(label="⚠️ خرابی", state="error", expanded=False)

        final_html = final_html or f"<div class='urdu-rtl'>{final_plain}</div>"
        st.markdown(final_html, unsafe_allow_html=True)
        with st.expander("📋 صاف متن کاپی کریں"):
            st.code(final_plain, language=None)

    st.session_state.messages.append({"role": "assistant", "content": final_plain, "html": final_html})
    save_chat_history(st.session_state.messages)