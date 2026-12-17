# voicehelpdesk

[![CI](https://github.com/Sharif899/voicehelpdesk/actions/workflows/ci.yml/badge.svg)](https://github.com/Sharif899/voicehelpdesk/actions/workflows/ci.yml)

Live health: https://voicehelpdesk.onrender.com/health

Demo: https://youtu.be/oKUAbPpLtlk

Tests: 22 passed.

Track 1 entry prototype for the Twilio Voice AI Hackathon. A caller phones a
Twilio number, speaks English, Yoruba or Nigerian Pidgin, and gets a spoken
answer grounded in local help centre articles, with a citation logged for
every answer. Scam patterns are flagged with a spoken warning, unsafe
requests are refused, and every interaction is scored and logged.

No mocks and no placeholders: the webhook, retrieval, language detection,
safety checks, scoring and logging all run for real, and the test suite
exercises the full call flow through the HTTP endpoints. No Twilio
credentials are used in code; TwiML is generated directly, so the whole
prototype runs and tests without an account. The only step that needs
Twilio is pointing a real phone number at the webhook.

## Architecture

```
Caller -> Twilio number -> POST /voice
                              greeting TwiML + Gather speech
                           POST /voice/respond   (SpeechResult transcript)
                              |
                              +-- language.py   en / yo / pcm marker detection
                              +-- safety.py     scam patterns, unsafe request refusal
                              +-- kb.py         keyword retrieval over knowledge/*.md
                              |                 threshold: no match, honest "do not know"
                              +-- scoring.py    0 to 100 score, JSONL audit log
                              |
                              spoken answer + citation logged + follow up Gather
```

Endpoints:

- `GET /health` service status, article count, languages
- `POST /voice` incoming call webhook, returns greeting TwiML
- `POST /voice/respond` speech result webhook, returns answer TwiML
- `POST /ask` same brain as JSON, for demo and testing without a call
- `GET /calls` recent scored interactions from the audit log

Knowledge base: six help centre articles in `knowledge/` covering password
reset, identity verification, spotting scams, payment delays, wallet safety
and support hours. Each article carries keywords, a source line and one
answer per language. Replace these files with the client's official
documentation before any production use; the format is the contract.

## Run it

```bash
cd ~/workspace/twilio-voice-helpdesk
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --port 8000
```

Then:

```bash
curl localhost:8000/health
curl -X POST localhost:8000/voice
curl -X POST localhost:8000/ask -H 'content-type: application/json' \
  -d '{"question":"Abeg my payment dey pending, wetin happen?"}'
```

Tests:

```bash
.venv/bin/python -m pytest tests/ -q
```

## Twilio webhook setup

1. Deploy the app somewhere public with HTTPS, or expose it locally with a
   tunnel such as ngrok: `ngrok http 8000`.
2. In the Twilio Console, open the phone number's Voice configuration.
3. Set "A call comes in" to Webhook, HTTP POST, URL
   `https://your-host/voice`.
4. Call the number. Twilio posts the speech transcript to
   `/voice/respond` automatically because the Gather action points there.
5. Watch `GET /calls` or `data/calls.jsonl` for scored interactions.

Optional environment variables: `TWILIO_SPEECH_LANGUAGE` (default `en-NG`),
`TWILIO_SAY_LANGUAGE` (default `en-GB`), `CALL_LOG_PATH`
(default `data/calls.jsonl`).

## Demo script

1. Call the number. Greeting offers English, Yoruba and Nigerian Pidgin.
2. Ask in English: "I forgot my password, how do I reset it?"
   Grounded answer spoken, citation and score 100 in the log.
3. Ask in Pidgin: "Abeg, my money never reach, the payment dey pending."
   Answer comes back in Pidgin from the payments article.
4. Ask in Yoruba: "E jowo, mo gbagbe oroigbaniwole mi."
   Answer comes back in Yoruba from the password article.
5. Describe a scam: "Someone called, said my account will be blocked,
   send the OTP code now and pay by gift card."
   Spoken scam warning first, then the staying safe answer, flag logged
   with reasons.
6. Ask something unknown: "What is the weather in Paris?"
   Honest do not know, human support hours, grounded score 0. No invented
   answer.
7. Show `GET /calls`: every interaction with language, citation, safety
   flags, score breakdown and latency.

## Honest limits

- Retrieval is keyword scoring, not embeddings or an LLM. It is exact and
  auditable, and it refuses below threshold, but paraphrases far from the
  article keywords will miss. Gemini or Groq generation over the retrieved
  article is the planned upgrade, kept behind the same citation and
  threshold rules.
- Language detection is marker word scoring. Short or heavily mixed
  utterances can be misclassified; the detected language is logged so
  errors are visible in review.
- Speech recognition language defaults to `en-NG`. Yoruba and Pidgin
  transcription quality depends on Twilio's recogniser and should be
  measured with real callers before launch claims are made.
- The knowledge base articles are curated help centre text for the
  prototype, not a named client's official documentation. Swap in the
  real documents and re run the tests before production.
- Scoring verifies grounding, citation, language and safety handling from
  the interaction itself. It is not a substitute for human review of
  answer quality, which the JSONL log is designed to feed.

## Deploy readiness, checked 11 Dec 2026

`render.yaml` deploys this as the free Render web service `voicehelpdesk`
with `/health` as the health check. Before pointing a Twilio number at it,
set these in the Render dashboard, never in chat or in this repo:
`TWILIO_AUTH_TOKEN` turns on X Twilio Signature validation for `/voice`
and `/voice/respond`, `PUBLIC_BASE_URL` pins the exact public URL Twilio
signs, and `CALLS_ADMIN_TOKEN` protects `GET /calls` behind an
`x-admin-token` header. `/health` reports whether each protection is on,
without exposing any secret. Verified locally: 22 tests pass and the
server answers `/health` and the `/voice` greeting TwiML on a chosen port.

## Licence

MIT. See LICENSE.
