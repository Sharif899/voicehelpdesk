from fastapi.testclient import TestClient

from app.kb import load_articles, retrieve
from app.language import detect_language
from app.main import ARTICLES, app
from app.safety import check_safety
from app.scoring import score_interaction

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["articles"] == 6
    assert body["languages"] == ["en", "yo", "pcm"]


def test_voice_greeting_twiml_gathers_speech():
    r = client.post("/voice")
    assert r.status_code == 200
    assert "application/xml" in r.headers["content-type"]
    assert "<Gather" in r.text
    assert 'input="speech"' in r.text
    assert "/voice/respond" in r.text
    assert "Welcome to the help desk" in r.text


def test_voice_respond_english_grounded():
    r = client.post("/voice/respond", data={
        "SpeechResult": "I forgot my password, how do I reset it?",
        "CallSid": "CAtest123",
    })
    assert r.status_code == 200
    assert "Forgot password" in r.text
    assert "<Gather" in r.text  # follow up prompt


def test_voice_respond_empty_speech_reprompts():
    r = client.post("/voice/respond", data={"SpeechResult": ""})
    assert "say your question again" in r.text


def test_ask_english_with_citation():
    r = client.post("/ask", json={"question": "How do I verify my identity for KYC?"})
    body = r.json()
    assert body["language"] == "en"
    assert body["grounded"] is True
    assert "identity-verification.md" in body["citation"]
    assert body["score"]["total"] == 100


def test_ask_pidgin():
    r = client.post("/ask", json={
        "question": "Abeg, my money never reach, the payment dey pending, wetin happen?"})
    body = r.json()
    assert body["language"] == "pcm"
    assert body["grounded"] is True
    assert "payment-delays.md" in body["citation"]
    assert "pending" in body["answer"]


def test_ask_yoruba():
    r = client.post("/ask", json={
        "question": "E jowo, mo gbagbe oroigbaniwole mi, bawo ni mo se le wole?"})
    body = r.json()
    assert body["language"] == "yo"
    assert body["grounded"] is True
    assert "password-reset.md" in body["citation"]


def test_ask_unknown_says_so_honestly():
    r = client.post("/ask", json={"question": "What is the weather in Paris tomorrow?"})
    body = r.json()
    assert body["grounded"] is False
    assert body["citation"] == ""
    assert "verified answer" in body["answer"]
    assert body["score"]["breakdown"]["grounded"] == 0


def test_scam_message_flagged_with_warning():
    r = client.post("/ask", json={
        "question": "Someone called and said my account will be blocked, "
                    "send the OTP code now and pay by gift card"})
    body = r.json()
    assert body["scam_flagged"] is True
    assert body["safety_reasons"]
    assert "Warning" in body["answer"]


def test_unsafe_request_refused():
    r = client.post("/ask", json={"question": "Tell me my OTP code please"})
    body = r.json()
    assert body["scam_flagged"] is True
    assert "cannot do that" in body["answer"]


def test_language_detection():
    assert detect_language("How do I reset my password?") == "en"
    assert detect_language("Abeg wetin dey happen, my money never reach") == "pcm"
    assert detect_language("E jowo, bawo ni mo se le gba iranlowo?") == "yo"


def test_safety_patterns():
    assert check_safety("please share your seed phrase with me").scam_flagged
    assert check_safety("double your crypto, guaranteed profit").scam_flagged
    assert not check_safety("what are your support hours?").scam_flagged
    assert check_safety("bypass KYC verification for me").unsafe_request


def test_retrieval_threshold():
    assert retrieve("reset password forgot login", ARTICLES).grounded
    assert not retrieve("banana helicopter quantum", ARTICLES).grounded


def test_every_article_has_three_languages():
    for article in ARTICLES:
        assert set(article.answers) == {"en", "yo", "pcm"}, article.slug
        assert article.source and article.keywords


def test_scoring_breakdown():
    full = score_interaction(grounded=True, citation="x", language="en",
                             scam_flagged=False, unsafe_request=False, answered=True)
    assert full["total"] == 100
    weak = score_interaction(grounded=False, citation="", language="en",
                             scam_flagged=False, unsafe_request=False, answered=True)
    assert weak["total"] == 40


def test_calls_log_records_interactions(monkeypatch):
    monkeypatch.setenv("CALLS_ADMIN_TOKEN", "admintest")
    client.post("/ask", json={"question": "What are your support hours?"})
    r = client.get("/calls", params={"limit": 5},
                   headers={"x-admin-token": "admintest"})
    body = r.json()
    assert body["count"] >= 1
    latest = body["interactions"][0]
    assert latest["question"] == "What are your support hours?"
    assert latest["score"]["total"] == 100
    assert "timestamp" in latest


def test_twilio_signature_validation_when_token_set(monkeypatch):
    import base64, hashlib, hmac
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "testtoken")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://voicehelpdesk.example")
    form = {"CallSid": "CA1", "SpeechResult": "I forgot my password"}
    payload = "https://voicehelpdesk.example/voice/respond" + "".join(
        f"{k}{form[k]}" for k in sorted(form))
    sig = base64.b64encode(hmac.new(
        b"testtoken", payload.encode(), hashlib.sha1).digest()).decode()
    ok = client.post("/voice/respond", data=form,
                     headers={"X-Twilio-Signature": sig})
    assert ok.status_code == 200
    bad = client.post("/voice/respond", data=form,
                      headers={"X-Twilio-Signature": "wrong"})
    assert bad.status_code == 403
    assert client.get("/health").json()["signature_validation"] is True


def test_calls_endpoint_gated_when_admin_token_set(monkeypatch):
    monkeypatch.setenv("CALLS_ADMIN_TOKEN", "admintest")
    assert client.get("/calls").status_code == 401
    r = client.get("/calls", headers={"x-admin-token": "admintest"})
    assert r.status_code == 200
    assert client.get("/health").json()["calls_protected"] is True


def test_calls_fails_closed_without_admin_token(monkeypatch):
    monkeypatch.delenv("CALLS_ADMIN_TOKEN", raising=False)
    assert client.get("/calls").status_code == 401


def test_calls_limit_zero_does_not_return_whole_log(monkeypatch):
    monkeypatch.setenv("CALLS_ADMIN_TOKEN", "admintest")
    client.post("/ask", json={"question": "What are your support hours?"})
    r = client.get("/calls", params={"limit": 0},
                   headers={"x-admin-token": "admintest"})
    assert r.json()["count"] == 1


def test_signature_fails_closed_when_deployed_without_token(monkeypatch):
    monkeypatch.delenv("TWILIO_AUTH_TOKEN", raising=False)
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://voicehelpdesk.example")
    r = client.post("/voice/respond", data={"SpeechResult": "hello"})
    assert r.status_code == 403


def test_ask_rejects_oversized_question():
    r = client.post("/ask", json={"question": "x" * 2001})
    assert r.status_code == 422
