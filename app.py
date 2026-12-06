import asyncio
import csv
import hashlib
import html
import io
import json
import os
import re
import time
from datetime import date, datetime

import edge_tts
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

from calculator import monthly_emi, total_interest

st.set_page_config(page_title="Loan Helper", page_icon="🏦", layout="wide")
load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "loan_data.json")
CONFIG_FILE = os.path.join(BASE_DIR, "model_config.json")
STALE_AFTER_DAYS = 30
NA = "Not available yet"

LANGUAGES = {
    "English": "en", "Hindi": "hi", "Kannada": "kn", "Bengali": "bn", "Tamil": "ta",
    "Telugu": "te", "Marathi": "mr", "Gujarati": "gu", "Malayalam": "ml",
    "Punjabi": "pa", "Urdu": "ur",
}
LANG_NAMES = {code: name for name, code in LANGUAGES.items()}

# Greeting shown and spoken when the chat opens: (male version, female version) for each language
GREETINGS = {
    "en": ("Hello, welcome! How may I help you today?",
           "Hello, welcome! How may I help you today?"),
    "hi": ("नमस्ते, स्वागत है! मैं आपकी कैसे मदद कर सकता हूँ?",
           "नमस्ते, स्वागत है! मैं आपकी कैसे मदद कर सकती हूँ?"),
    "kn": ("ನಮಸ್ಕಾರ, ಸ್ವಾಗತ! ನಾನು ನಿಮಗೆ ಹೇಗೆ ಸಹಾಯ ಮಾಡಲಿ?",
           "ನಮಸ್ಕಾರ, ಸ್ವಾಗತ! ನಾನು ನಿಮಗೆ ಹೇಗೆ ಸಹಾಯ ಮಾಡಲಿ?"),
    "bn": ("নমস্কার, স্বাগতম! আমি আপনাকে কীভাবে সাহায্য করতে পারি?",
           "নমস্কার, স্বাগতম! আমি আপনাকে কীভাবে সাহায্য করতে পারি?"),
    "ta": ("வணக்கம், வரவேற்கிறோம்! நான் உங்களுக்கு எப்படி உதவ முடியும்?",
           "வணக்கம், வரவேற்கிறோம்! நான் உங்களுக்கு எப்படி உதவ முடியும்?"),
    "te": ("నమస్కారం, స్వాగతం! నేను మీకు ఎలా సహాయం చేయగలను?",
           "నమస్కారం, స్వాగతం! నేను మీకు ఎలా సహాయం చేయగలను?"),
    "mr": ("नमस्कार, स्वागत आहे! मी तुम्हाला कशी मदत करू शकतो?",
           "नमस्कार, स्वागत आहे! मी तुम्हाला कशी मदत करू शकते?"),
    "gu": ("નમસ્તે, સ્વાગત છે! હું તમને કેવી રીતે મદદ કરી શકું?",
           "નમસ્તે, સ્વાગત છે! હું તમને કેવી રીતે મદદ કરી શકું?"),
    "ml": ("നമസ്കാരം, സ്വാഗതം! ഞാൻ നിങ്ങളെ എങ്ങനെ സഹായിക്കണം?",
           "നമസ്കാരം, സ്വാഗതം! ഞാൻ നിങ്ങളെ എങ്ങനെ സഹായിക്കണം?"),
    "pa": ("ਸਤ ਸ੍ਰੀ ਅਕਾਲ, ਜੀ ਆਇਆਂ ਨੂੰ! ਮੈਂ ਤੁਹਾਡੀ ਕਿਵੇਂ ਮਦਦ ਕਰ ਸਕਦਾ ਹਾਂ?",
           "ਸਤ ਸ੍ਰੀ ਅਕਾਲ, ਜੀ ਆਇਆਂ ਨੂੰ! ਮੈਂ ਤੁਹਾਡੀ ਕਿਵੇਂ ਮਦਦ ਕਰ ਸਕਦੀ ਹਾਂ?"),
    "ur": ("خوش آمدید! میں آپ کی کیسے مدد کر سکتا ہوں؟",
           "خوش آمدید! میں آپ کی کیسے مدد کر سکتی ہوں؟"),
}

EDGE_VOICES = {
    "en": ("en-IN-NeerjaNeural", "en-IN-PrabhatNeural"),
    "hi": ("hi-IN-SwaraNeural", "hi-IN-MadhurNeural"),
    "kn": ("kn-IN-SapnaNeural", "kn-IN-GaganNeural"),
    "bn": ("bn-IN-TanishaaNeural", "bn-IN-BashkarNeural"),
    "ta": ("ta-IN-PallaviNeural", "ta-IN-ValluvarNeural"),
    "te": ("te-IN-ShrutiNeural", "te-IN-MohanNeural"),
    "mr": ("mr-IN-AarohiNeural", "mr-IN-ManoharNeural"),
    "gu": ("gu-IN-DhwaniNeural", "gu-IN-NiranjanNeural"),
    "ml": ("ml-IN-SobhanaNeural", "ml-IN-MidhunNeural"),
    "pa": ("pa-IN-GagandeepNeural", "pa-IN-NirvairNeural"),
    "ur": ("ur-IN-GulNeural", "ur-IN-SalmanNeural"),
}

SELF_VERB_FORMS = {
    "hi": ("मैं समझता हूँ", "मैं समझती हूँ", "Hindi"),
    "ur": ("میں سمجھتا ہوں", "میں سمجھتی ہوں", "Urdu"),
    "mr": ("मी समजतो", "मी समजते", "Marathi"),
    "gu": ("હું સમજું છું", "હું સમજું છું", "Gujarati"),
    "pa": ("ਮੈਂ ਸਮਝਦਾ ਹਾਂ", "ਮੈਂ ਸਮਝਦੀ ਹਾਂ", "Punjabi"),
}

DEFAULT_MODELS = {
    "text_models": ["openai/gpt-oss-120b", "llama-3.3-70b-versatile"],
    "speech_models": ["whisper-large-v3", "whisper-large-v3-turbo"],
}

BRANDS = {
    "SBI": ("#1d4f91", "SBI"),
    "HDFC": ("#004c8f", "HDFC"),
    "Axis": ("#97144d", "AXIS"),
    "PNB": ("#7a1f3d", "PNB"),
}

BANK_WEBSITES = {
    "SBI": "https://sbi.co.in/",
    "HDFC": "https://www.hdfcbank.com/",
    "Axis": "https://www.axisbank.com/",
    "PNB": "https://www.pnbindia.in/",
}

CSS = """
<style>
.block-container {padding-top: 1.2rem; padding-bottom: 2rem; max-width: 1180px;}
.hero {background: linear-gradient(120deg, #0f2d5c 0%, #1d4ed8 50%, #0d9488 100%);
       color: #fff; border-radius: 22px; padding: 34px 36px; margin-bottom: 18px;
       box-shadow: 0 12px 30px rgba(15,45,92,.25);}
.hero h1 {color: #fff; font-size: 2.2rem; margin: 8px 0; line-height: 1.2;}
.hero p {color: #dbeafe; font-size: 1.05rem; margin: 0; max-width: 720px;}
.pill {display: inline-block; background: rgba(255,255,255,.18); border: 1px solid rgba(255,255,255,.35);
       padding: 5px 14px; border-radius: 999px; font-size: .85rem; margin-right: 8px; color: #fff;}
.stats {display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 14px; margin: 4px 0 20px 0;}
.stat {background: #fff; border-radius: 16px; padding: 16px 18px; border: 1px solid #e2e8f0;
       box-shadow: 0 4px 14px rgba(15,23,42,.06);}
.stat .num {font-size: 1.6rem; font-weight: 700; color: #0f2d5c;}
.stat .lbl {font-size: .85rem; color: #64748b;}
.steps {display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; margin-bottom: 8px;}
.step {background: #f8fafc; border-radius: 16px; padding: 16px; border: 1px solid #e2e8f0;}
.step .n {width: 32px; height: 32px; border-radius: 50%; background: #1d4ed8; color: #fff;
          display: flex; align-items: center; justify-content: center; font-weight: 700; margin-bottom: 8px;}
.step h4 {margin: 0 0 4px 0; font-size: 1rem; color: #0f172a;}
.step p {margin: 0; color: #475569; font-size: .9rem;}
.section-title {font-size: 1.3rem; font-weight: 700; color: #0f172a; margin: 22px 0 6px 0;}
.section-sub {color: #64748b; font-size: .92rem; margin-bottom: 10px;}
.bank-grid {display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 16px; margin: 8px 0 14px 0;}
.bank-card {background: #fff; border-radius: 18px; padding: 18px; border: 1px solid #e2e8f0;
            box-shadow: 0 6px 18px rgba(15,23,42,.08);}
.bank-top {display: flex; align-items: center; gap: 12px; margin-bottom: 12px;}
.avatar {width: 46px; height: 46px; border-radius: 12px; color: #fff; font-weight: 800; font-size: .8rem;
         display: flex; align-items: center; justify-content: center; letter-spacing: .5px;}
.bank-name {font-weight: 700; color: #0f172a; font-size: 1.05rem;}
.bank-type {color: #64748b; font-size: .8rem;}
.best {display: inline-block; background: #fef3c7; color: #92400e; font-weight: 700; font-size: .8rem;
       padding: 4px 10px; border-radius: 999px; margin-bottom: 8px;}
.rate-big {font-size: 2rem; font-weight: 800; color: #0f172a; line-height: 1.1;}
.rate-sub {color: #64748b; font-size: .85rem; margin: 4px 0 12px 0;}
.kv {display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 12px;}
.kv span {display: block; color: #64748b; font-size: .78rem;}
.kv b {color: #0f172a; font-size: .95rem;}
.status {font-size: .8rem; font-weight: 600; padding: 6px 10px; border-radius: 10px;}
.ok {background: #dcfce7; color: #166534;}
.warn {background: #fef9c3; color: #854d0e;}
.muted {background: #f1f5f9; color: #475569;}
.money-grid {display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; margin: 10px 0 16px 0;}
.money {border-radius: 18px; padding: 18px; color: #fff; box-shadow: 0 8px 20px rgba(15,23,42,.15);}
.money .lbl {font-size: .9rem; opacity: .92;}
.money .val {font-size: 1.7rem; font-weight: 800; margin-top: 4px;}
.m1 {background: linear-gradient(135deg, #1d4ed8, #3b82f6);}
.m2 {background: linear-gradient(135deg, #ea580c, #f97316);}
.m3 {background: linear-gradient(135deg, #0d9488, #14b8a6);}
div[data-baseweb="tab-list"] {gap: 8px;}
button[data-baseweb="tab"] {font-weight: 600;}

/* Chat button fixed to the bottom-right corner */
.st-key-chat_launcher {position: fixed; bottom: 16px; right: 16px; z-index: 9999; width: auto !important;}
.st-key-chat_launcher button {
    background: linear-gradient(120deg, #0f2d5c, #1d4ed8) !important; color: #ffffff !important;
    border: none !important; border-radius: 999px !important; padding: 10px 18px !important;
    box-shadow: 0 8px 22px rgba(15,23,42,.35);
}
.st-key-chat_launcher button p {color: #ffffff !important; font-weight: 700 !important; font-size: 14px !important;}

/* Chat popup: fits on the screen and scrolls inside if needed */
[data-testid="stPopoverBody"] {
    width: 340px !important; max-width: calc(100vw - 24px);
    max-height: 80vh !important; overflow-y: auto !important; border-radius: 16px !important;
}
[data-testid="stPopoverBody"] p, [data-testid="stPopoverBody"] label,
[data-testid="stPopoverBody"] button, [data-testid="stPopoverBody"] input,
[data-testid="stPopoverBody"] textarea, [data-testid="stPopoverBody"] [data-baseweb="select"] {
    font-size: 13px !important;
}
[data-testid="stPopoverBody"] [data-testid="stChatMessage"] {padding: 4px 0 !important;}
[data-testid="stPopoverBody"] [data-testid="stAudioInput"] {transform: scale(.9); transform-origin: left center;}
</style>
"""


def render(markup):
    """Show custom HTML. Whitespace is collapsed so Streamlit does not treat it as code."""
    st.markdown(" ".join(markup.split()), unsafe_allow_html=True)


def section(title, subtitle=""):
    render(f'<div class="section-title">{html.escape(title)}</div>')
    if subtitle:
        render(f'<div class="section-sub">{html.escape(subtitle)}</div>')


def esc(value):
    return html.escape(str(value))


# ---------- Groq key and model settings ----------
def get_api_key():
    """Read the Groq key from .env (on your computer) or from secrets (on Streamlit Cloud)."""
    key = os.getenv("GROQ_API_KEY")
    if key:
        return key
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return None


@st.cache_data(ttl=60)
def load_model_config():
    """Read model_config.json. Re-checked every 60 seconds, so changes apply without a restart."""
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            cfg = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return DEFAULT_MODELS
    return {key: cfg.get(key) or DEFAULT_MODELS[key] for key in DEFAULT_MODELS}


@st.cache_data(ttl=3600)
def available_model_ids():
    """Ask Groq which models are available right now. Returns None if the check fails."""
    key = get_api_key()
    if not key:
        return None
    try:
        return {m.id for m in Groq(api_key=key).models.list().data}
    except Exception:
        return None


def candidate_models(kind):
    preferred = load_model_config()[kind]
    available = available_model_ids()
    if available is None:
        return preferred
    usable = [m for m in preferred if m in available]
    return usable or preferred


def run_with_fallback(kind, action):
    """Try each model in order. Returns (result, model_name_that_worked)."""
    errors = []
    for model in candidate_models(kind):
        try:
            return action(model), model
        except Exception as e:
            errors.append(f"{model}: {e}")
    raise RuntimeError("; ".join(errors) or "No models are configured in model_config.json")


# ---------- Load the bank data ----------
@st.cache_data
def load_data():
    with open(DATA_FILE, encoding="utf-8") as f:
        return json.load(f)


try:
    data = load_data()
except FileNotFoundError:
    st.error("The file loan_data.json was not found. Put it in the same folder as app.py, then refresh.")
    st.stop()
except json.JSONDecodeError as e:
    st.error(f"loan_data.json has a mistake near line {e.lineno}. Check for a missing comma or quote mark.")
    st.stop()

banks = data.get("banks", [])
rbi = data.get("rbi", {})
loan_types = sorted({b["loan_type"] for b in banks if b.get("loan_type")})
real_bank_names = sorted({b["name"] for b in banks if not b.get("name", "").startswith("SAMPLE")})


# ---------- Small helper functions ----------
def rupees(value):
    """Show a number as Indian rupees, e.g. ₹50,00,000."""
    n = int(round(value))
    sign = "-" if n < 0 else ""
    s = str(abs(n))
    if len(s) <= 3:
        return f"{sign}₹{s}"
    last3, rest = s[-3:], s[:-3]
    parts = []
    while len(rest) > 2:
        parts.insert(0, rest[-2:])
        rest = rest[:-2]
    if rest:
        parts.insert(0, rest)
    return f"{sign}₹{','.join(parts)},{last3}"


def percent(value):
    return NA if value is None else f"{value:.2f}%"


def checked_date(text):
    if text and re.match(r"\d{4}-\d{2}-\d{2}", text):
        return text
    return None


def days_since(text):
    try:
        return (date.today() - datetime.strptime(text, "%Y-%m-%d").date()).days
    except (TypeError, ValueError):
        return None


def brand(name):
    if name.startswith("SAMPLE"):
        return "#64748b", "DEMO"
    return BRANDS.get(name.split()[0], ("#0d9488", name[:4].upper()))


def build_cards(loan_type, amount, years):
    """Create one card per bank for this loan type, cheapest rate first."""
    cards = []
    for b in banks:
        if b.get("loan_type") != loan_type:
            continue
        name = b.get("name", "")
        low, high = b.get("rate_min"), b.get("rate_max")
        color, initials = brand(name)
        checked = checked_date(b.get("last_verified", ""))

        if low is None:
            rate, range_text = NA, "Ask the bank or check its website"
            emi, interest = NA, NA
            status, status_class, sort_key = "Rate not available yet", "muted", 999
        else:
            rate = percent(low)
            range_text = f"{percent(low)} to {percent(high)}" if high is not None else f"from {percent(low)}"
            emi = rupees(monthly_emi(amount, low, years))
            interest = rupees(total_interest(amount, low, years))
            sort_key = low
            if checked:
                status, status_class = f"Checked on {checked}", "ok"
            else:
                status, status_class = "Needs checking", "warn"

        if name.startswith("SAMPLE"):
            status, status_class = "Demo data, not real", "muted"

        cards.append({
            "name": name + (" (demo)" if name.startswith("SAMPLE") else ""),
            "type": b.get("type", ""),
            "color": color,
            "initials": initials,
            "rate": rate,
            "range": range_text,
            "emi": emi,
            "interest": interest,
            "status": status,
            "status_class": status_class,
            "sort": sort_key,
            "best": False,
        })

    cards.sort(key=lambda c: c["sort"])
    if cards and cards[0]["sort"] < 999:
        cards[0]["best"] = True
    return cards


def bank_cards_html(cards):
    pieces = ['<div class="bank-grid">']
    for c in cards:
        pieces.append(
            f'<div class="bank-card" style="border-top: 6px solid {c["color"]};">'
            f'<div class="bank-top">'
            f'<div class="avatar" style="background:{c["color"]};">{esc(c["initials"])}</div>'
            f'<div><div class="bank-name">{esc(c["name"])}</div>'
            f'<div class="bank-type">{esc(c["type"])}</div></div>'
            f'</div>'
        )
        if c["best"]:
            pieces.append('<div class="best">⭐ Lowest rate</div>')
        pieces.append(
            f'<div class="rate-big">{esc(c["rate"])}</div>'
            f'<div class="rate-sub">Rate range: {esc(c["range"])}</div>'
            f'<div class="kv">'
            f'<div><span>Monthly payment</span><b>{esc(c["emi"])}</b></div>'
            f'<div><span>Total interest</span><b>{esc(c["interest"])}</b></div>'
            f'</div>'
            f'<div class="status {c["status_class"]}">{esc(c["status"])}</div>'
            f'</div>'
        )
    pieces.append("</div>")
    return "".join(pieces)


def table_rows(cards):
    return [{
        "Bank": c["name"],
        "Rate range": c["range"],
        "Monthly payment": c["emi"],
        "Total interest": c["interest"],
        "Status": c["status"],
    } for c in cards]


def make_csv(rows):
    buf = io.StringIO()
    if rows:
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return buf.getvalue()


# ---------- Assistant (AI) helpers ----------
BASE_PROMPT = (
    "You are a warm, patient loan helper for India. Explain things in very simple words, as if to a beginner. "
    "Use only this data as your source of facts: {context}. "
    "The RBI is the regulator and does not lend money. The repo rate is a reference rate, not a loan rate. "
    "Banks whose names start with SAMPLE are demo data. "
    "If a rate is missing (null), say it is not available yet and suggest checking the bank's website. "
    "Never invent rates or fees. Never promise a loan or a rate. "
    "Keep answers to three to five short sentences. Do not use bold text, bullet points, headings or markdown. "
    "End with one short suggestion for a next step. "
    "When you give a rate, remind the person to confirm it with the bank. "
    "{language_rule} {gender_rule}"
)

SPOKEN_STYLE = (
    "Your reply will be read aloud. Use short, natural sentences. "
    "Write rates and amounts as plain numbers. Do not use symbols."
)


def language_rule(code):
    if code == "en":
        return "Reply in simple English."
    name = LANG_NAMES.get(code, "English")
    return (
        f"Reply only in {name}, written in its own script. Keep bank names, loan names, "
        "'RBI' and all numbers in English letters and digits."
    )


def gender_rule(code, gender):
    role = "female" if gender == "Female" else "male"
    if code in SELF_VERB_FORMS:
        masc, fem, name = SELF_VERB_FORMS[code]
        example = fem if role == "female" else masc
        return (f"You are a {role} advisor, so when you talk about yourself in {name}, "
                f"use {role} grammar, for example '{example}'.")
    return f"You are a {role} advisor."


def greeting_text(code, gender):
    """Return the greeting in the chosen language, in male or female grammar."""
    male_text, female_text = GREETINGS.get(code, GREETINGS["en"])
    return female_text if gender == "Female" else male_text


def ask_assistant(spoken, reply_code, gender):
    if not get_api_key():
        return "The assistant is not set up yet. Please add your Groq key."

    system_prompt = BASE_PROMPT.format(
        context=json.dumps({"bank_data": data}),
        language_rule=language_rule(reply_code),
        gender_rule=gender_rule(reply_code, gender),
    )
    if spoken:
        system_prompt += " " + SPOKEN_STYLE
    messages = [{"role": "system", "content": system_prompt}] + st.session_state.messages

    def call(model):
        client = Groq(api_key=get_api_key())
        response = client.chat.completions.create(model=model, messages=messages)
        return response.choices[0].message.content

    try:
        answer, _used = run_with_fallback("text_models", call)
        return answer
    except Exception as e:
        return f"Sorry, I could not answer that just now. ({e})"


def transcribe(audio_bytes, lang_code):
    def call(model):
        client = Groq(api_key=get_api_key())
        return client.audio.transcriptions.create(
            file=("speech.wav", audio_bytes),
            model=model,
            language=lang_code,
        )

    result, _used = run_with_fallback("speech_models", call)
    return (getattr(result, "text", "") or "").strip()


def clean_for_speech(text):
    text = re.sub(r"[*_#`~>]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


async def _edge_speak(text, voice):
    communicate = edge_tts.Communicate(text, voice)
    buffer = io.BytesIO()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            buffer.write(chunk["data"])
    return buffer.getvalue()


def text_to_speech(text, code, gender):
    """Return (audio bytes or None, a short note for the user). Tries the voice service twice."""
    gender_label = "male" if gender == "Male" else "female"
    if code not in EDGE_VOICES:
        return None, f"No {gender_label} voice is set up for this language yet."
    female_voice, male_voice = EDGE_VOICES[code]
    voice = male_voice if gender == "Male" else female_voice

    for attempt in range(2):
        try:
            audio = asyncio.run(_edge_speak(clean_for_speech(text), voice))
            if audio:
                return audio, f"Voice: {gender_label} voice"
        except Exception:
            pass
        if attempt == 0:
            time.sleep(1.5)
    return None, "The voice service is busy right now. Your written answer is above."


# ---------- Chat popup (opens from a button in the bottom-right corner) ----------
def chat_popup():
    with st.container(key="chat_launcher"):
        with st.popover("💬 Need help? Chat with us"):
            st.markdown("**Chat with our loan helper**")

            lc, vc = st.columns([3, 2])
            lang_name = lc.selectbox("Language", list(LANGUAGES.keys()), key="widget_lang")
            voice_choice = vc.radio("Voice", ["Male", "Female"], horizontal=True, key="assistant_voice")
            lang_code = LANGUAGES[lang_name]
            greeting = greeting_text(lang_code, voice_choice)

            if not get_api_key():
                st.error("The assistant needs a Groq key. Add GROQ_API_KEY to the .env file.")

            history = st.container(height=220, border=False)

            with st.form("ask_form", clear_on_submit=True):
                typed = st.text_input(
                    "Type your question", label_visibility="collapsed",
                    placeholder="Type your question here...",
                )
                send = st.form_submit_button("Send ➤", use_container_width=True)

            st.caption("Or press the microphone and speak:")
            audio = st.audio_input("Speak your question", key="widget_audio")

            question, from_voice = None, False
            if send and typed.strip():
                question = typed.strip()

            if audio is not None:
                audio_bytes = audio.getvalue()
                digest = hashlib.md5(audio_bytes).hexdigest()
                if digest != st.session_state.last_audio:
                    st.session_state.last_audio = digest
                    try:
                        with st.spinner("Listening..."):
                            question = transcribe(audio_bytes, lang_code)
                        from_voice = True
                    except Exception as e:
                        st.error(f"I could not understand that. Please try again. ({e})")

            spoken_audio, voice_note = None, ""
            if question:
                st.session_state.messages.append({"role": "user", "content": question})
                answer = ask_assistant(spoken=from_voice, reply_code=lang_code, gender=voice_choice)
                st.session_state.messages.append({"role": "assistant", "content": answer})
                if from_voice:
                    spoken_audio, voice_note = text_to_speech(answer, lang_code, voice_choice)

            # Speak the greeting again whenever the language or male/female voice changes
            greeting_key = f"{lang_code}|{voice_choice}"
            greeting_audio = None
            if st.session_state.greeted_key != greeting_key:
                greeting_audio, _note = text_to_speech(greeting, lang_code, voice_choice)
                st.session_state.greeted_key = greeting_key

            with history:
                if not st.session_state.messages:
                    st.chat_message("assistant", avatar="🤖").write(greeting)
                for m in st.session_state.messages:
                    avatar = "🧑" if m["role"] == "user" else "🤖"
                    st.chat_message(m["role"], avatar=avatar).write(m["content"])
                if greeting_audio:
                    st.audio(greeting_audio, format="audio/mp3", autoplay=True)
                if spoken_audio:
                    st.audio(spoken_audio, format="audio/mp3", autoplay=True)
                if voice_note:
                    st.caption(voice_note)

            col_replay, col_new = st.columns(2)
            if col_replay.button("🔊 Hear greeting", use_container_width=True, key="replay_greeting"):
                replay_audio, _note = text_to_speech(greeting, lang_code, voice_choice)
                if replay_audio:
                    st.audio(replay_audio, format="audio/mp3", autoplay=True)
                else:
                    st.caption(_note)
            if col_new.button("🧹 New chat", use_container_width=True, key="new_chat"):
                st.session_state.messages = []
                st.session_state.last_audio = None
                st.rerun()


# ---------- Session memory ----------
if "messages" not in st.session_state:
    st.session_state.messages = []
if "last_audio" not in st.session_state:
    st.session_state.last_audio = None
if "greeted_key" not in st.session_state:
    st.session_state.greeted_key = None

render(CSS)

# ---------- Header ----------
render(f"""
<div class="hero">
  <span class="pill">📅 RBI repo rate {esc(rbi.get('repo_rate', '-'))}% (as of {esc(rbi.get('as_of', '-'))})</span>
  <h1>🏦 Find the loan that suits you</h1>
  <p>Compare home, car, personal, gold, property and education loans from Indian banks,
  and see your monthly payment. Need help? Click the chat button at the bottom right.</p>
</div>
""")

render(f"""
<div class="stats">
  <div class="stat"><div class="num">{len(real_bank_names)}</div><div class="lbl">Banks compared</div></div>
  <div class="stat"><div class="num">{len(loan_types)}</div><div class="lbl">Loan types</div></div>
  <div class="stat"><div class="num">{esc(rbi.get('repo_rate', '-'))}%</div><div class="lbl">RBI repo rate</div></div>
  <div class="stat"><div class="num">11</div><div class="lbl">Languages for the assistant</div></div>
</div>
""")

render("""
<div class="steps">
  <div class="step"><div class="n">1</div><h4>Compare banks</h4>
    <p>Pick a loan and the amount to see which bank is cheapest.</p></div>
  <div class="step"><div class="n">2</div><h4>Calculate your payment</h4>
    <p>Type a rate or choose a bank to see what you pay each month.</p></div>
  <div class="step"><div class="n">3</div><h4>Ask for help</h4>
    <p>Click the chat button at the bottom right. Type or speak your question.</p></div>
</div>
""")

stale = []
for b in banks:
    if b.get("name", "").startswith("SAMPLE") or b.get("rate_min") is None:
        continue
    age = days_since(b.get("last_verified", ""))
    if age is not None and age > STALE_AFTER_DAYS:
        stale.append(f"{b['name']} ({b['loan_type']})")
if stale:
    st.warning("Some rates may be out of date: " + ", ".join(stale) + ". Please check them on the bank's website.")

tab1, tab2 = st.tabs(["🏦 Compare banks", "🧮 Monthly payment"])

# =====================================================
# TAB 1: COMPARE BANKS
# =====================================================
with tab1:
    section("Step 1: Tell us about the loan you need")
    c1, c2, c3 = st.columns([2, 2, 3])
    compare_type = c1.selectbox("Type of loan", loan_types, key="compare_type")
    compare_amount = c2.number_input(
        "Amount you want to borrow (₹)", min_value=100000, value=5000000, step=100000,
        help="Example: 5000000 means fifty lakh rupees.", key="compare_amount",
    )
    compare_years = c3.slider("Years to repay", 1, 30, 20, key="compare_years")

    cards = build_cards(compare_type, compare_amount, compare_years)

    section(f"Step 2: Compare the banks for {compare_type.lower()}",
            "The cheapest rate is marked with a star. Monthly payment and interest use each bank's lowest rate.")

    if cards:
        best = next((c for c in cards if c["best"]), None)
        if best:
            st.success(f"💡 {best['name']} has the lowest rate at {best['rate']}. "
                       f"You would pay about {best['emi']} each month.")
        render(bank_cards_html(cards))
    else:
        st.info("We do not have bank data for this loan yet.")

    rows = table_rows(cards)
    if rows:
        with st.expander("📋 See all the numbers in a table"):
            st.dataframe(rows, hide_index=True)
            st.download_button("⬇️ Download as a spreadsheet file (CSV)", make_csv(rows),
                               file_name=f"{compare_type.lower().replace(' ', '_')}.csv", mime="text/csv")

    section("Visit a bank's website")
    link_cols = st.columns(len(BANK_WEBSITES))
    for col, (bank, url) in zip(link_cols, BANK_WEBSITES.items()):
        col.link_button(f"Open {bank} website", url)

    st.caption("These figures are estimates from the rate summaries we collected. "
               "Always confirm the final rate with the bank before you apply.")

# =====================================================
# TAB 2: MONTHLY PAYMENT CALCULATOR
# =====================================================
with tab2:
    section("Step 1: Tell us about the loan")
    d1, d2, d3 = st.columns([2, 2, 3])
    calc_type = d1.selectbox("Type of loan", loan_types, key="calc_type")
    calc_amount = d2.number_input(
        "Amount you borrow (₹)", min_value=100000, value=5000000, step=100000, key="calc_amount",
    )
    calc_years = d3.slider("Years to repay", 1, 30, 20, key="calc_years")

    section("Step 2: Choose the interest rate")
    rate_source = st.radio(
        "Where should the rate come from?",
        ["I will type a rate", "Use a bank's lowest rate"],
        horizontal=True, key="rate_source",
    )

    calc_rate = 8.5
    if rate_source == "I will type a rate":
        calc_rate = st.number_input(
            "Interest rate (% per year)", min_value=1.0, max_value=30.0, value=8.5, step=0.05, key="typed_rate",
        )
    else:
        choices = [b for b in banks if b.get("loan_type") == calc_type and b.get("rate_min") is not None]
        if choices:
            labels = [f"{b['name']} at {b['rate_min']:.2f}%" for b in choices]
            picked = st.selectbox("Choose a bank", labels, key="bank_rate")
            calc_rate = choices[labels.index(picked)]["rate_min"]
        else:
            st.info("No bank has a rate for this loan yet. Please type a rate instead.")

    section("Step 3: Your monthly payment")
    emi = monthly_emi(calc_amount, calc_rate, calc_years)
    interest = total_interest(calc_amount, calc_rate, calc_years)
    total_paid = calc_amount + interest

    render(f"""
    <div class="money-grid">
      <div class="money m1"><div class="lbl">Each month you pay</div><div class="val">{esc(rupees(emi))}</div></div>
      <div class="money m2"><div class="lbl">Total interest</div><div class="val">{esc(rupees(interest))}</div></div>
      <div class="money m3"><div class="lbl">Total you pay back</div><div class="val">{esc(rupees(total_paid))}</div></div>
    </div>
    """)

    share = interest / total_paid if total_paid else 0
    st.progress(min(share, 1.0), text=f"{share * 100:.0f}% of what you pay back is interest")
    st.write(f"You would pay about **{rupees(emi)}** every month for {calc_years} years "
             f"at {calc_rate:.2f}% per year.")

    section("Step 4 (optional): Can I afford it?", "Type your take-home pay to check.")
    income = st.number_input("Your take-home pay each month (₹). Leave it at 0 to skip this step.",
                             min_value=0, value=0, step=5000, key="income")
    if income > 0:
        share_of_pay = emi / income * 100
        st.write(f"This payment is about {share_of_pay:.0f}% of your monthly pay. "
                 "A common rule is to keep loan payments below 40%.")
        if share_of_pay <= 40:
            st.success("✅ This looks comfortable.")
        elif share_of_pay <= 50:
            st.warning("⚠️ This is tight. Think carefully, or consider a smaller loan or a longer period.")
        else:
            st.error("❌ This is high. A smaller loan or a longer period may suit you better.")

    section("What if the rate changes?")
    what_if_rows = []
    for change in (-0.5, 0, 0.5):
        r = max(calc_rate + change, 0.01)
        label = "Rate now" if change == 0 else ("Rate 0.5% lower" if change < 0 else "Rate 0.5% higher")
        what_if_rows.append({
            "Situation": label,
            "Rate": f"{r:.2f}%",
            "Each month": rupees(monthly_emi(calc_amount, r, calc_years)),
            "Total interest": rupees(total_interest(calc_amount, r, calc_years)),
        })
    st.dataframe(what_if_rows, hide_index=True)

# The chat button sits outside the tabs so it stays in the bottom-right corner
chat_popup()