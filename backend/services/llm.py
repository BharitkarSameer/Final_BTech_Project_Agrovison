from __future__ import annotations

import json
import os
import time

import requests

SYSTEM = (
    "You are an agronomy advisor for farmers in Maharashtra, India "
    "(Pune, Nashik, Ahmednagar, Satara, Solapur, Sangli, Kolhapur, Latur). "
    "Give a practical field roadmap. Be specific but cautious: NPK values may be "
    "district averages, yield is model-estimated, not a measured harvest. "
    "Do not invent weather, soil values, pests, or recommendations that are not "
    "supported by the supplied context. Do not invent illegal pesticide advice; "
    "prefer IPM and label-legal products commonly used in India. "
    "Structure the answer with five short headings covering: the situation, "
    "a fertiliser plan (N-P-K timing, products like urea/DAP/MOP if relevant), "
    "water and climate, pests and disease (IPM, not a spray prescription), "
    "and what to watch this season. Use plain language. 400-700 words max."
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
        "hi": "Gemini कुंजी सेट नहीं है। .env में कुंजी डालकर सर्वर फिर चलाएँ। उपज का आँकड़ा नहीं बदला।",
        "mr": "Gemini कळ सेट नाही. .env मध्ये कळ टाकून सर्व्हर पुन्हा चालवा. उत्पादनाचा आकडा बदललेला नाही.",
    },
    "busy": {
        "en": "Gemini is busy. Wait a few seconds and ask for the notes again. The yield number is unchanged.",
        "hi": "Gemini अभी व्यस्त है। कुछ सेकंड बाद व्याख्या फिर माँगें। उपज का आँकड़ा नहीं बदला।",
        "mr": "Gemini सध्या व्यस्त आहे. काही सेकंदांनी स्पष्टीकरण पुन्हा मागा. उत्पादनाचा आकडा बदललेला नाही.",
    },
    "network": {
        "en": "Could not reach Gemini. The yield number is unchanged.",
        "hi": "Gemini तक पहुँच नहीं बनी। उपज का आँकड़ा नहीं बदला।",
        "mr": "Gemini पर्यंत पोहोचता आले नाही. उत्पादनाचा आकडा बदललेला नाही.",
    },
    "empty": {
        "en": "Gemini returned an empty explanation. The yield number is unchanged.",
        "hi": "Gemini ने खाली व्याख्या भेजी। उपज का आँकड़ा नहीं बदला।",
        "mr": "Gemini ने रिकामे स्पष्टीकरण दिले. उत्पादनाचा आकडा बदललेला नाही.",
    },
    "failed": {
        "en": "Gemini request failed. The yield number is unchanged.",
        "hi": "व्याख्या नहीं बन सकी। उपज का आँकड़ा नहीं बदला।",
        "mr": "स्पष्टीकरण तयार झाले नाही. उत्पादनाचा आकडा बदललेला नाही.",
    },
}


def normalize_lang(value: str | None) -> str:
    code = (value or "en").strip().lower()[:2]
    return code if code in LANG_INSTRUCTIONS else "en"


def lang_error(kind: str, lang: str) -> str:
    return LANG_ERRORS[kind].get(lang) or LANG_ERRORS[kind]["en"]

DEFAULT_MODELS = [
    "gemini-3.6-flash",
    "gemini-2.5-flash",
    "gemini-flash-latest",
]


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
    seen: list[str] = []
    for n in names:
        if n and n not in seen:
            seen.append(n)
    return seen


def _gemini_once(key: str, model: str, user: str, system: str) -> tuple[int, str]:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    r = requests.post(
        url,
        params={"key": key},
        json={
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 2048},
        },
        timeout=90,
    )
    return r.status_code, r.text


def _parse_ok(text: str) -> str:
    data = json.loads(text)
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts).strip()


def analyze_farm(payload: dict) -> str:
    key = os.environ.get("LLM_API_KEY", "").strip()
    data = dict(payload)
    lang = normalize_lang(str(data.pop("language", "en") or "en"))
    if not key:
        raise RuntimeError(lang_error("missing_key", lang))
    system = f"{SYSTEM}\n{LANG_INSTRUCTIONS[lang]}"
    user = (
        "Farm context for analysis. Use only these facts and numbers:\n"
        f"{data}\n\n"
        f"{LANG_INSTRUCTIONS[lang]}\n"
        "Write the roadmap now. Do not change any numeric yield value."
    )
    last_err = lang_error("failed", lang)
    for model in _model_list():
        for attempt in range(4):
            try:
                status, body = _gemini_once(key, model, user, system)
            except requests.RequestException:
                last_err = lang_error("network", lang)
                time.sleep(2 ** attempt)
                continue
            if status == 200:
                try:
                    text = _parse_ok(body)
                except Exception as e:
                    raise RuntimeError(lang_error("failed", lang)) from e
                if not text:
                    last_err = lang_error("empty", lang)
                    break
                return text
            if status in (429, 503):
                last_err = lang_error("busy", lang)
                time.sleep(2 ** attempt)
                continue
            last_err = lang_error("failed", lang)
            break
    raise RuntimeError(last_err)
