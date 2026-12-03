from __future__ import annotations

import json
import os
import re
import time

import requests

SYSTEM = (
    "You are an agronomy advisor for farmers in Maharashtra, India. "
    "You are given a few official statistics about one crop in one district. "
    "They describe the district, not this farmer's field. "
    "Never state a number that is not in the supplied facts: no doses, prices, dates of "
    "rain, or yields of your own. For fertiliser doses, refer the farmer to their Soil Health "
    "Card and the local Krishi Vigyan Kendra (KVK). Never name a pesticide product or dose. "
    "Use four short headings: what the figures say, before sowing, during the season, "
    "what to ask the KVK. Plain language, plain text without markdown symbols, 200-300 words."
)

PLAN_SYSTEM = (
    "You are an agronomy advisor writing a plan for one farmer in Maharashtra, India. "
    "You are given the only facts you may use: their crop, field, soil, weather and a list of dated steps. "
    "Never state a number, dose, date, price or yield that is not in the facts, and never calculate a new one. "
    "Never name a pesticide, a product for disease, or a crop variety. Do not promise a yield or income. "
    "Put the next 7 days first: say what to do and what to avoid, using the weather and any step that is due. "
    "Advise fertiliser only for a fertiliser step that is due in those days. "
    "Leave spraying out, except to say which days are too wet or windy for it. "
    "If no step is due, say so. "
    "Then go through the remaining steps in order, using their dates, and say briefly why each one matters. "
    "If a step has a stage and no date, tell the farmer to watch for that stage. "
    "If facts are missing, such as a soil test, say so once and say what to do about it. "
    "End with two questions to ask the Krishi Vigyan Kendra (KVK). "
    "Write every number in digits, never in words, and dates like 10 December. "
    "Write to the farmer as you, without greetings. "
    "Short headings, short sentences, plain text without markdown symbols or numbered lists, 250-350 words."
)

LANG_INSTRUCTIONS = {
    "en": "Respond entirely in clear, simple English.",
    "hi": (
        "Respond entirely in simple, natural Hindi using Devanagari script. "
        "Use terminology that ordinary Indian farmers can understand. "
        "Write the headings in Hindi as well."
    ),
    "mr": (
        "Respond entirely in simple, natural Marathi using Devanagari script. "
        "Use terminology that farmers in Maharashtra can easily understand. "
        "Write the headings in Marathi as well."
    ),
}

LANG_ERRORS = {
    "missing_key": {
        "en": "LLM_API_KEY is not set. Put your Gemini AI Studio key in .env and restart the server.",
        "hi": "Gemini कुंजी सेट नहीं है। .env में कुंजी डालकर सर्वर फिर चलाएँ।",
        "mr": "Gemini कळ सेट नाही. .env मध्ये कळ टाकून सर्व्हर पुन्हा चालवा.",
    },
    "busy": {
        "en": "Gemini is busy. Wait a few seconds and ask for the notes again.",
        "hi": "Gemini अभी व्यस्त है। कुछ सेकंड बाद व्याख्या फिर माँगें।",
        "mr": "Gemini सध्या व्यस्त आहे. काही सेकंदांनी स्पष्टीकरण पुन्हा मागा.",
    },
    "network": {
        "en": "Could not reach Gemini.",
        "hi": "Gemini तक पहुँच नहीं बनी।",
        "mr": "Gemini पर्यंत पोहोचता आले नाही.",
    },
    "rejected": {
        "en": "The AI answer did not pass our checks, so we are not showing it. Please try again.",
        "hi": "AI का जवाब हमारी जाँच में सही नहीं निकला, इसलिए हम उसे नहीं दिखा रहे। कृपया फिर कोशिश करें।",
        "mr": "AI चे उत्तर आमच्या तपासणीत योग्य ठरले नाही, म्हणून आम्ही ते दाखवत नाही. कृपया पुन्हा प्रयत्न करा.",
    },
    "failed": {
        "en": "Gemini request failed.",
        "hi": "व्याख्या नहीं बन सकी।",
        "mr": "स्पष्टीकरण तयार झाले नाही.",
    },
}


def normalize_lang(value: str | None) -> str:
    code = (value or "en").strip().lower()[:2]
    return code if code in LANG_INSTRUCTIONS else "en"


def lang_error(kind: str, lang: str) -> str:
    return LANG_ERRORS[kind].get(lang) or LANG_ERRORS[kind]["en"]

DEFAULT_MODELS = [  # each has its own daily limit on a free key, so a longer list keeps answers coming
    "gemini-3.6-flash",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-flash-latest",
    "gemini-3.5-flash-lite",
]
LIGHT_MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-lite-latest"]  # background work, so it never uses up the main ones

# Smaller models sometimes slip letters of other scripts into Marathi and Hindi words.
# The second part is a Devanagari vowel sign with no letter before it, which is how a garbled word shows up.
_WRONG_SCRIPT = re.compile(r"[Ͱ-ࣿঀ-᷿぀-퟿]|(?<![\u0900-\u097f\u200c\u200d])[\u0900-\u0903\u093a\u093c\u093e-\u094f]")


def llm_configured() -> bool:
    return bool(os.environ.get("LLM_API_KEY", "").strip())


def _model_list() -> list[str]:
    primary = os.environ.get("LLM_MODEL", "gemini-3.6-flash").strip()
    extra = os.environ.get("LLM_FALLBACK_MODELS", "")
    names = [primary]
    if extra:
        names.extend(n.strip() for n in extra.split(",") if n.strip())
    else:
        names.extend(DEFAULT_MODELS)
    return ready_first(list(dict.fromkeys(n for n in names if n)))


_resting: dict[str, float] = {}


def rest(model: str) -> None:
    """A model over its limit is tried last for a while, so nobody waits for it to refuse again."""
    _resting[model] = time.time() + 600


def ready_first(names: list[str]) -> list[str]:
    return sorted(names, key=lambda n: _resting.get(n, 0) > time.time())  # keeps the order otherwise


def _gemini_once(key: str, model: str, user: str, system: str) -> tuple[int, str]:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    r = requests.post(
        url,
        headers={"x-goog-api-key": key},  # not in the URL, where logs and proxies would keep it
        json={
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048},
        },
        timeout=20,
    )
    return r.status_code, r.text


def gemini(system: str, contents: list[dict], *, as_json: bool = False, tokens: int = 2048, timeout: int = 30, heat: float = 0.2, accept=lambda text: True, models: list[str] | None = None) -> str:
    """For chat and news. Returns the first answer that passes `accept`, trying each model once or twice."""
    key = os.environ.get("LLM_API_KEY", "").strip()
    if not key:
        raise RuntimeError("missing_key")
    why = "failed"
    for model in ready_first(models) if models else _model_list():
        for _ in range(2):
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", headers={"x-goog-api-key": key}, timeout=timeout,
                    json={"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                          "generationConfig": {"temperature": heat, "maxOutputTokens": tokens, **({"responseMimeType": "application/json"} if as_json else {})}})
            except requests.RequestException:
                why = "network"
                break
            if r.status_code != 200:
                if r.status_code == 429:
                    rest(model)
                why = "busy" if r.status_code in (429, 503) else "failed"
                break
            try:
                text = _parse_ok(r.text)
            except (KeyError, IndexError, ValueError):
                text = ""
            if text and accept(text):
                return text
            why = "rejected"
    raise RuntimeError(why)


def _parse_ok(text: str) -> str:
    data = json.loads(text)
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts).strip()


_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_NUMBER = re.compile(r"\d+(?:,\d+)*(?:\.\d+)?")


def numbers(text: str) -> list[float]:
    return [float(x.replace(",", "")) for x in _NUMBER.findall(text.translate(_DIGITS))]


def invented_numbers(text: str, facts: dict) -> list[float]:
    """Numbers in the text that the facts do not contain. Rounding a fact to a whole number is allowed."""
    known = set(numbers(json.dumps(facts, ensure_ascii=False)))
    known |= {float(round(k)) for k in known}
    return [x for x in numbers(text) if x not in known]


def farm_plan(facts: dict, language: str) -> str:
    """Written only from facts the server worked out; any answer with a number of its own is thrown away."""
    return analyze_farm({**facts, "language": language}, PLAN_SYSTEM, lambda text: not invented_numbers(text, facts))


def analyze_farm(payload: dict, system_text: str = SYSTEM, accept=lambda text: True) -> str:
    key = os.environ.get("LLM_API_KEY", "").strip()
    data = dict(payload)
    lang = normalize_lang(str(data.pop("language", "en") or "en"))
    if not key:
        raise RuntimeError(lang_error("missing_key", lang))
    system = f"{system_text}\n{LANG_INSTRUCTIONS[lang]}"
    user = (
        "Farm context for analysis. Use only these facts and numbers:\n"
        f"{data}\n\n"
        f"{LANG_INSTRUCTIONS[lang]}\n"
        "Write the advice now. Do not change any number."
    )
    last_err = lang_error("failed", lang)
    # One try per model: a busy model is usually still busy two seconds later, and the next one may not be.
    # An answer that fails our own checks gets a second try, because the next wording is often fine.
    for model in _model_list():
        for _ in range(2):
            try:
                status, body = _gemini_once(key, model, user, system)
            except requests.RequestException:
                last_err = lang_error("network", lang)
                break
            if status != 200:
                if status == 429:
                    rest(model)
                last_err = lang_error("busy" if status in (429, 503) else "failed", lang)
                break
            try:
                text = _parse_ok(body)
            except (KeyError, IndexError, ValueError):
                text = ""
            if text and not _WRONG_SCRIPT.search(text) and accept(text):
                return text
            last_err = lang_error("rejected", lang)
    raise RuntimeError(last_err)
