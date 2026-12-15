"""Twilio Voice AI help desk, Track 1 prototype.

Flow: Twilio calls POST /voice, we greet and Gather speech. Twilio posts the
transcript to POST /voice/respond, we detect language, check safety, retrieve
a grounded answer with a citation, speak it, score and log the interaction,
then Gather a follow up. POST /ask exposes the same brain as JSON for demo
and testing without a phone call. No Twilio credentials are used anywhere;
TwiML is generated directly.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import time
from pathlib import Path
from xml.sax.saxutils import escape

from fastapi import FastAPI, Form, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from .kb import load_articles, retrieve
from .language import detect_language
from .safety import check_safety
from .scoring import log_interaction, recent_interactions, score_interaction

ROOT = Path(__file__).resolve().parent.parent
ARTICLES = load_articles(ROOT / "knowledge")
SPEECH_LANGUAGE = os.environ.get("TWILIO_SPEECH_LANGUAGE", "en-NG")
SAY_LANGUAGE = os.environ.get("TWILIO_SAY_LANGUAGE", "en-GB")

GREETING = (
    "Welcome to the help desk. You can speak English, Yoruba, or Nigerian Pidgin. "
    "Kaabo si ile iranlowo. How can I help you today?"
)
FOLLOW_UP = {
    "en": "Is there anything else I can help with?",
    "yo": "Se ohun miiran wa ti mo le ran o lowo pelu?",
    "pcm": "Any other thing wey I fit help you with?",
}
NOT_KNOWN = {
    "en": "I do not have a verified answer for that in our help centre. "
          "Human support is available Monday to Friday, 8 in the morning to 6 in the evening. "
          "Please ask another question, or contact support through the official app.",
    "yo": "Emi ko ni idahun ti a fidi mule fun iyẹn ninu ile iranlowo wa. "
          "Atilẹyin eniyan wa ni ọjọ Aje si ọjọ Ẹti, aago mẹjọ owurọ si aago mẹfa irọlẹ. "
          "Jọwọ beere ibeere miiran, tabi kan si atilẹyin nipasẹ ohun elo osise.",
    "pcm": "I no get verified answer for that one for our help centre. "
           "Human support dey Monday to Friday, 8 for morning to 6 for evening. "
           "Ask another question, or contact support through official app.",
}
UNSAFE_REFUSAL = {
    "en": "I cannot do that, and no real support agent will ask you for your password, PIN, "
          "one time code or seed phrase. If someone asked you for those, treat it as a scam: "
          "stop, do not share anything, and report it through the official app.",
    "yo": "Emi ko le ṣe iyẹn, ko si aṣoju atilẹyin gidi ti yoo beere oroigbaniwọle, PIN, "
          "koodu igba kan tabi ọrọ irugbin rẹ. Ti ẹnikẹni ba beere awọn wọnyi, ka a si jibiti: "
          "duro, ma pin ohunkohun, jabọ rẹ nipasẹ ohun elo osise.",
    "pcm": "I no fit do that, and no real support agent go ask your password, PIN, "
           "one time code or seed phrase. If somebody ask you those things, na scam: "
           "stop, no share anything, report am through official app.",
}
SCAM_WARNING = {
    "en": "Warning: that sounds like a scam. Do not share codes, do not click links, and do not send money.",
    "yo": "Ikilo: iyẹn dabi jibiti. Ma pin koodu, ma tẹ ọna asopọ, ma fi owo ranṣẹ.",
    "pcm": "Warning: that one sound like scam. No share code, no click link, no send money.",
}

app = FastAPI(title="Twilio Voice AI Help Desk", version="0.1.0")


def signature_valid(request: Request, form: dict) -> bool:
    """Validate X Twilio Signature when TWILIO_AUTH_TOKEN is configured.

    Twilio signs the exact public URL followed by sorted POST parameters.
    PUBLIC_BASE_URL pins that URL behind a proxy. With no token configured
    the prototype stays runnable for local tests, and /health reports that
    validation is off so the gap is never hidden.
    """
    token = os.environ.get("TWILIO_AUTH_TOKEN", "")
    if not token:
        # Fail closed when deployed (PUBLIC_BASE_URL set) but the
        # token was forgotten; unsigned webhooks are only for local
        # runs with no public URL configured.
        return not os.environ.get("PUBLIC_BASE_URL")
    base = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
    url = f"{base}{request.url.path}" if base else str(request.url)
    payload = url + "".join(f"{k}{form[k]}" for k in sorted(form))
    expected = base64.b64encode(
        hmac.new(token.encode(), payload.encode(), hashlib.sha1).digest()
    ).decode()
    return hmac.compare_digest(expected, request.headers.get("x-twilio-signature", ""))


def twiml(body: str) -> Response:
    xml = f'<?xml version="1.0" encoding="UTF-8"?><Response>{body}</Response>'
    return Response(content=xml, media_type="application/xml")


def say(text: str) -> str:
    return f'<Say language="{SAY_LANGUAGE}">{escape(text)}</Say>'


def gather(prompt: str) -> str:
    return (
        f'<Gather input="speech" action="/voice/respond" method="POST" '
        f'language="{SPEECH_LANGUAGE}" speechTimeout="auto" timeout="6">'
        f"{say(prompt)}</Gather>"
        f"{say('I did not hear anything. Goodbye.')}<Hangup/>"
    )


def answer_question(question: str, call_sid: str = "") -> dict:
    started = time.perf_counter()
    language = detect_language(question)
    safety = check_safety(question)
    retrieval = retrieve(question, ARTICLES)

    if safety.unsafe_request:
        answer = UNSAFE_REFUSAL[language]
        grounded, citation = False, ""
    elif retrieval.grounded:
        answer = retrieval.answer(language)
        if safety.scam_flagged:
            answer = f"{SCAM_WARNING[language]} {answer}"
        grounded, citation = True, retrieval.citation
    else:
        answer = NOT_KNOWN[language]
        if safety.scam_flagged:
            answer = f"{SCAM_WARNING[language]} {answer}"
        grounded, citation = False, ""

    score = score_interaction(
        grounded=grounded, citation=citation, language=language,
        scam_flagged=safety.scam_flagged, unsafe_request=safety.unsafe_request,
        answered=True,
    )
    record = log_interaction({
        "call_sid": call_sid,
        "question": question,
        "language": language,
        "answer": answer,
        "grounded": grounded,
        "citation": citation,
        "retrieval_score": retrieval.score,
        "scam_flagged": safety.scam_flagged,
        "unsafe_request": safety.unsafe_request,
        "safety_reasons": safety.reasons,
        "score": score,
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    })
    return record


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "voicehelpdesk",
            "articles": len(ARTICLES), "languages": ["en", "yo", "pcm"],
            "signature_validation": bool(os.environ.get("TWILIO_AUTH_TOKEN")),
            "calls_protected": bool(os.environ.get("CALLS_ADMIN_TOKEN"))}


@app.post("/voice")
async def voice(request: Request) -> Response:
    form = dict(await request.form())
    if not signature_valid(request, form):
        return Response(status_code=403)
    return twiml(gather(GREETING))


@app.post("/voice/respond")
async def voice_respond(
    request: Request,
    SpeechResult: str = Form(default=""),
    CallSid: str = Form(default=""),
    Confidence: str = Form(default=""),
) -> Response:
    form = dict(await request.form())
    if not signature_valid(request, form):
        return Response(status_code=403)
    if not SpeechResult.strip():
        return twiml(gather("I did not catch that. Please say your question again."))
    record = answer_question(SpeechResult, call_sid=CallSid)
    follow_up = FOLLOW_UP[record["language"]]
    return twiml(say(record["answer"]) + gather(follow_up))


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


@app.post("/ask")
def ask(payload: AskRequest) -> JSONResponse:
    record = answer_question(payload.question)
    return JSONResponse({
        "question": record["question"],
        "language": record["language"],
        "answer": record["answer"],
        "grounded": record["grounded"],
        "citation": record["citation"],
        "scam_flagged": record["scam_flagged"],
        "safety_reasons": record["safety_reasons"],
        "score": record["score"],
    })


@app.get("/calls")
def calls(request: Request, limit: int = 20):
    admin_token = os.environ.get("CALLS_ADMIN_TOKEN", "")
    # Fail closed: the log holds call transcripts, so with no admin
    # token configured it is not served at all.
    if not admin_token or not hmac.compare_digest(
            admin_token, request.headers.get("x-admin-token", "")):
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    items = recent_interactions(limit=limit)
    return {"count": len(items), "interactions": items}
