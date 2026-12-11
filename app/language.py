"""Simple, explainable language detection for English, Yoruba, Nigerian Pidgin.

Marker word scoring only. No model, no network. Honest limit: short or
mixed utterances can be misclassified, so the caller can always be answered
in English and the detected language is logged for review.
"""
from __future__ import annotations

import re
import unicodedata

PIDGIN_MARKERS = {
    "abeg", "wetin", "wahala", "dey", "una", "sabi", "fit", "wey", "don",
    "never reach", "how far", "no wahala", "my money", "dem", "na", "go",
    "wan", "make i", "i no", "no fit",
}

YORUBA_MARKERS = {
    "bawo", "e jowo", "jowo", "mo fe", "kini", "owo mi", "iranlowo",
    "e se", "ese", "pelu", "oroigbaniwole", "gbagbe", "wole", "apamowo",
    "ijeri", "idanimọ", "idanimo", "ifiranse", "jibiti", "akọọlẹ", "akọọle",
    "sisan", "idaduro", "eniyan", "wakati", "kan si",
}


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", " ", text).strip()


def detect_language(text: str) -> str:
    """Return 'yo', 'pcm' (Nigerian Pidgin) or 'en'."""
    norm = f" {normalise(text)} "
    # Yoruba diacritics in the raw text are a strong signal on their own.
    yoruba_score = sum(1 for m in YORUBA_MARKERS if f" {normalise(m)} " in norm)
    if any(ord(c) > 127 for c in text):
        yoruba_score += 2
    pidgin_score = sum(1 for m in PIDGIN_MARKERS if f" {m} " in norm)
    if yoruba_score >= 2 and yoruba_score >= pidgin_score:
        return "yo"
    if pidgin_score >= 2 and pidgin_score > yoruba_score:
        return "pcm"
    if yoruba_score == 1 and pidgin_score == 0:
        return "yo"
    if pidgin_score == 1 and yoruba_score == 0:
        return "pcm"
    return "en"
