# voicehelpdesk

![voicehelpdesk cover](assets/cover.svg)

[![CI](https://github.com/Sharif899/voicehelpdesk/actions/workflows/ci.yml/badge.svg)](https://github.com/Sharif899/voicehelpdesk/actions/workflows/ci.yml)
[![Licence MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)

**A caller phones a Twilio number, speaks English, Yoruba, or Nigerian Pidgin, and gets a spoken answer grounded in help centre articles, with a citation, a safety check, and a scored audit log for every interaction.**

Live health: https://voicehelpdesk.onrender.com/health

Demo video: https://youtu.be/oKUAbPpLtlk

Track 1 entry prototype for the Twilio Voice AI Hackathon. No mocks and no placeholders: the webhook, retrieval, language detection, safety checks, scoring, and logging all run for real, and the test suite exercises the full call flow through the HTTP endpoints. No Twilio credentials are used in code and TwiML is generated directly, so the whole prototype runs and tests without an account. The only step that needs Twilio is pointing a real phone number at the webhook.

## Try It In One Minute

1. Open the live health route above. It reports service status, article count, languages, and whether signature validation and call log protection are switched on, without exposing any secret.
2. Ask the same brain the phone uses, as JSON, with no call and no account.
3. Watch the demo video for the English, Pidgin, Yoruba, scam warning, and honest unknown paths.

```bash
curl https://voicehelpdesk.onrender.com/health
curl -X POST https://voicehelpdesk.onrender.com/ask \
  -H 'content-type: application/json' \
  -d '{"question":"Abeg my payment dey pending, wetin happen?"}'
```

The answer comes back in Nigerian Pidgin from the payment delays article, with its citation and score attached.

## Proof

| Claim | Verified evidence |
| --- | --- |
| Live deployment | Render web service `voicehelpdesk` with `/health` as the health check in `render.yaml` |
| Three languages | English, Yoruba, and Nigerian Pidgin answers in every one of the six knowledge articles, enforced by test |
| Grounded or honest | Retrieval threshold in `app/kb.py` returns no article below score 2.0, and the caller hears an honest do not know with human support hours |
| Caller phrase routing | Nine reviewed Yoruba and Pidgin caller phrases in `tests/test_caller_phrases.py`, each checked for language, article, and answer language, with and without diacritics |
| Safety handling | Scam patterns and unsafe request refusal in `app/safety.py`, every flag carries the reasons that fired |
| Fail closed security | Signature validation and call log access both fail closed when deployed without their tokens, covered by tests |
| Test suite | 31 tests on live main, run by continuous integration on Python 3.12 |
| Demo | Video link at the top of this file |

## Contents

- [Problem](#problem)
- [Solution](#solution)
- [Features](#features)
- [How It Works](#how-it-works)
- [Architecture](#architecture)
- [Data Flow](#data-flow)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Setup](#setup)
- [Environment Variables](#environment-variables)
- [API Examples](#api-examples)
- [Security](#security)
- [Testing](#testing)
- [Judge Route](#judge-route)
- [Roadmap](#roadmap)
- [Limits](#limits)
- [Contributing](#contributing)
- [Licence](#licence)

## Problem

Phone support is still how many customers reach a business, and in Nigeria that call may start in English, Yoruba, or Nigerian Pidgin. Two failures hurt most. The first is the invented answer: a voice agent that sounds fluent while stating a policy that does not exist. The second is the scam call the customer just received, where the right help desk response is a warning before anything else.

A prototype that judges can trust has to prove grounding, not claim it. Every spoken answer should trace to a named article, unknown questions should get an honest refusal with a human route, scam descriptions should trigger a warning, and every interaction should leave a scored record a reviewer can grade later.

## Solution

voicehelpdesk answers only from six local help centre articles. Keyword retrieval scores the caller question against article titles, keywords, and answer bodies, and an answer is spoken only when the best article clears a threshold. Below threshold the caller hears that there is no verified answer, plus human support hours, in their detected language. Nothing is invented.

Language detection is marker word scoring over English, Yoruba, and Nigerian Pidgin, with Yoruba diacritics as a strong signal and diacritic free transcripts still routing correctly. Safety checks run on every question: scam descriptions get a spoken warning before the grounded answer, and unsafe requests such as revealing a code, moving money, or bypassing identity verification are refused with scam guidance. Every interaction is scored out of 100 and appended to a JSONL audit log with language, citation, safety flags and reasons, score breakdown, and latency.

## Features

### Voice Call Flow

- `POST /voice` greets the caller in English and Yoruba, names all three supported languages, and gathers speech with automatic speech timeout and a six second listen window.
- `POST /voice/respond` receives the Twilio speech transcript, answers, then gathers a follow up question in the caller language, so one call can hold a conversation.
- Empty speech reprompts politely instead of ending the call, and silence ends with a spoken goodbye and hangup.
- TwiML is generated directly with XML escaping on every spoken string. No Twilio SDK and no Twilio credentials in code.

### Grounded Retrieval

- Six help centre articles in `knowledge/`: password reset, identity verification, payment delays, spotting scams, wallet safety, and support hours.
- Each article carries a title, a Keywords line spanning all three languages, a Source line, and one answer section per language. The file format is the contract for swapping in a client documentation set.
- Retrieval weighting is exact and auditable: title token matches score 3.0, keyword matches score 2.0, body matches score 1.0, stopwords are removed, and tokens shorter than three characters are ignored.
- The grounding threshold is 2.0. Below it, no article is returned and the honest unknown path runs.
- Every grounded answer carries a citation built from the article source line and file name, logged with the interaction.
- Text normalization strips diacritics for matching, so a Yoruba transcript with or without tone marks routes to the same article.

### Language Handling

- Marker sets cover Pidgin forms such as abeg, wetin, dey, and never reach, and Yoruba forms such as jowo, gbagbe, and oroigbaniwole.
- Yoruba diacritics in the raw transcript add weight, and single marker matches still classify when the other language has no signal.
- Follow up prompts, unknown answers, unsafe refusals, and scam warnings all exist in English, Yoruba, and Nigerian Pidgin.
- The detected language is logged on every interaction, so misclassification is visible in review instead of hidden.

### Safety Handling

- Seven scam patterns cover secret code requests in either word order, gift card payment, urgency and move money pressure, guaranteed investment claims, account blocked threats, and suspicious message or call descriptions.
- Three unsafe request patterns refuse revealing a secret, moving money for the caller, and bypassing identity verification.
- A scam flag prepends a spoken warning in the caller language before the grounded answer or the honest unknown answer.
- An unsafe request is refused outright, with guidance that no real support agent asks for a password, PIN, one time code, or seed phrase.
- Every flag records human readable reasons, deduplicated, in the audit log.

### Scoring And Audit Log

- Each interaction scores out of 100: grounded 40, citation 20, language handled 15, safety handled 25.
- The JSONL log records timestamp, call sid, question, language, answer, grounded flag, citation, retrieval score, scam and unsafe flags, safety reasons, score breakdown, and latency in milliseconds.
- `GET /calls` returns recent interactions newest first, with the limit clamped between 1 and 100.
- The log is the audit trail a human reviewer or a judge calibration pass can grade later.

### JSON Demo Route

- `POST /ask` exposes the same brain as JSON for demo and testing without a phone call, returning question, language, answer, grounded flag, citation, scam flag, safety reasons, and score.
- Question length is bounded between 1 and 2000 characters by schema validation, and oversized questions are rejected by test.

## How It Works

1. Twilio posts the incoming call to `POST /voice`. When signature validation is configured, the request signature is checked before any TwiML is returned.
2. The greeting TwiML gathers speech and points the Gather action at `POST /voice/respond`.
3. Twilio posts the transcript as `SpeechResult` with the call sid. Empty transcripts reprompt.
4. Language detection classifies the transcript as English, Yoruba, or Nigerian Pidgin.
5. Safety checks flag scam descriptions and unsafe requests with reasons.
6. Retrieval scores the six articles and returns the best one only above the grounding threshold.
7. The answer is chosen by rule: unsafe refusal first, then grounded answer with a scam warning prepended when flagged, then honest unknown with the same warning rule.
8. The interaction is scored, logged to JSONL, spoken back, and followed by a Gather for the next question in the caller language.

## Architecture

```mermaid
flowchart TD
    Caller[Caller] --> Twilio[Twilio number]
    Twilio --> Voice[POST voice webhook]
    Voice --> Gather[Gather speech TwiML]
    Gather --> Respond[POST voice respond]
    Respond --> Lang[Language detection]
    Respond --> Safety[Safety checks]
    Respond --> KB[Keyword retrieval]
    KB --> Articles[Six knowledge articles]
    Lang --> Answer[Answer selection]
    Safety --> Answer
    KB --> Answer
    Answer --> Score[Scoring and JSONL log]
    Answer --> Speak[Spoken answer and follow up Gather]
    Ask[POST ask JSON] --> Lang
    Health[GET health] --> Status[Status and protection flags]
    Calls[GET calls] --> Score
```

| Module | Responsibility |
| --- | --- |
| `app/main.py` | FastAPI routes, TwiML generation, signature validation, answer selection, health and call log endpoints |
| `app/kb.py` | Article parsing, tokenization, weighted retrieval, grounding threshold, citations |
| `app/language.py` | Normalization and marker based detection for English, Yoruba, and Nigerian Pidgin |
| `app/safety.py` | Scam patterns, unsafe request patterns, flag reasons |
| `app/scoring.py` | Score breakdown out of 100, JSONL append, recent interaction reads |
| `knowledge/` | Six trilingual help centre articles, the grounding source of truth |

## Data Flow

```mermaid
sequenceDiagram
    participant Caller
    participant Twilio
    participant App as voicehelpdesk
    participant Log as JSONL audit log
    Caller->>Twilio: Phone the number
    Twilio->>App: POST voice
    App-->>Twilio: Greeting and Gather TwiML
    Caller->>Twilio: Speak question
    Twilio->>App: POST voice respond with transcript
    App->>App: Detect language
    App->>App: Check safety patterns
    App->>App: Retrieve above threshold or honest unknown
    App->>Log: Score and append interaction
    App-->>Twilio: Spoken answer and follow up Gather
    Twilio-->>Caller: Hear answer in own language
```

The JSON route follows the same middle steps. `POST /ask` runs language detection, safety, retrieval, scoring, and logging, then returns the record fields as JSON instead of TwiML, which is why demo answers and phone answers cannot drift apart.

## Tech Stack

| Technology | Why it is used here |
| --- | --- |
| Python 3.12 | Service language, pinned for deployment in `render.yaml` and used by continuous integration |
| FastAPI | Webhook and JSON routes with schema validation on the ask payload |
| Uvicorn | ASGI server for local runs and the Render start command |
| Python multipart | Form parsing for Twilio webhook posts |
| Twilio Voice webhooks | Speech gathering and spoken replies through TwiML, with no SDK dependency |
| Render free web service | Public HTTPS hosting with `/health` as the health check path |
| Pytest and httpx | Full call flow tests through the HTTP endpoints with the FastAPI test client |

Runtime dependencies are three lines in `requirements.txt`. Development dependencies add pytest and httpx in `requirements-dev.txt`.

## Project Structure

```text
voicehelpdesk/
  app/
    __init__.py
    kb.py                  Retrieval, threshold, citations
    language.py            English Yoruba Pidgin detection
    main.py                Routes, TwiML, signature checks
    safety.py              Scam and unsafe request patterns
    scoring.py             Score breakdown and JSONL log
  assets/
    cover.svg              Repository cover artwork
  knowledge/
    identity-verification.md
    password-reset.md
    payment-delays.md
    spotting-scams.md
    support-hours.md
    wallet-safety.md
  tests/
    conftest.py
    test_caller_phrases.py Nine reviewed caller phrases
    test_helpdesk.py       Call flow, safety, security tests
  render.yaml              Render service definition
  requirements.txt         Runtime dependencies
  requirements-dev.txt     Test dependencies
  LICENSE                  MIT licence
```

## Setup

Run locally with no Twilio account:

```bash
git clone https://github.com/Sharif899/voicehelpdesk.git
cd voicehelpdesk
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --port 8000
```

Then exercise the same routes Twilio uses:

```bash
curl localhost:8000/health
curl -X POST localhost:8000/voice
curl -X POST localhost:8000/ask -H 'content-type: application/json' \
  -d '{"question":"Abeg my payment dey pending, wetin happen?"}'
```

### Twilio Webhook Setup

1. Deploy the app somewhere public with HTTPS, or expose it locally with a tunnel such as ngrok: `ngrok http 8000`.
2. In the Twilio Console, open the phone number Voice configuration.
3. Set the incoming call handler to Webhook, HTTP POST, URL `https://your-host/voice`.
4. Call the number. Twilio posts the speech transcript to `/voice/respond` automatically because the Gather action points there.
5. Watch `GET /calls` with the admin token header, or read `data/calls.jsonl`, for scored interactions.

### Render Deployment

`render.yaml` deploys the free Render web service `voicehelpdesk` with build command `pip install -r requirements.txt`, start command binding Uvicorn to the platform port, Python 3.12.7, and `/health` as the health check. Set the secret variables in the Render dashboard, never in the repository or in chat.

## Environment Variables

| Name | Default | Purpose |
| --- | --- | --- |
| `TWILIO_SPEECH_LANGUAGE` | `en-NG` | Speech recognition language passed to the Gather verb |
| `TWILIO_SAY_LANGUAGE` | `en-GB` | Spoken reply language passed to the Say verb |
| `CALL_LOG_PATH` | `data/calls.jsonl` | JSONL audit log location |
| `TWILIO_AUTH_TOKEN` | unset | Turns on X Twilio Signature validation for both voice webhooks |
| `PUBLIC_BASE_URL` | unset | Pins the exact public URL Twilio signs, behind a proxy |
| `CALLS_ADMIN_TOKEN` | unset | Protects `GET /calls` behind an `x-admin-token` header |

The health route reports whether signature validation and call log protection are on, as booleans only, without exposing any secret value.

## API Examples

Health check:

```bash
curl https://voicehelpdesk.onrender.com/health
```

```json
{
  "status": "ok",
  "service": "voicehelpdesk",
  "articles": 6,
  "languages": ["en", "yo", "pcm"],
  "signature_validation": true,
  "calls_protected": true
}
```

The two protection booleans reflect the deployed configuration. They read false only when the matching token is not configured.

Ask in English, Pidgin, and Yoruba:

```bash
curl -X POST localhost:8000/ask -H 'content-type: application/json' \
  -d '{"question":"I forgot my password, how do I reset it?"}'
curl -X POST localhost:8000/ask -H 'content-type: application/json' \
  -d '{"question":"Abeg, my money never reach, the payment dey pending."}'
curl -X POST localhost:8000/ask -H 'content-type: application/json' \
  -d '{"question":"E jowo, mo gbagbe oroigbaniwole mi."}'
```

Response shape from `POST /ask`:

```json
{
  "question": "Abeg, my money never reach, the payment dey pending.",
  "language": "pcm",
  "answer": "Pidgin answer text from the payment delays article",
  "grounded": true,
  "citation": "Help Centre article, Payments (payment-delays.md)",
  "scam_flagged": false,
  "safety_reasons": [],
  "score": { "total": 100, "breakdown": { "grounded": 40, "citation": 20, "language": 15, "safety": 25 } }
}
```

Incoming call webhook returns TwiML with a speech Gather:

```bash
curl -X POST localhost:8000/voice
```

```xml
<?xml version="1.0" encoding="UTF-8"?><Response><Gather input="speech" action="/voice/respond" method="POST" language="en-NG" speechTimeout="auto" timeout="6"><Say language="en-GB">Welcome to the help desk. You can speak English, Yoruba, or Nigerian Pidgin. Kaabo si ile iranlowo. How can I help you today?</Say></Gather><Say language="en-GB">I did not hear anything. Goodbye.</Say><Hangup/></Response>
```

Recent scored interactions, admin token required:

```bash
curl localhost:8000/calls?limit=5 -H 'x-admin-token: your token here'
```

## Security

Implemented controls only, each covered by code and tests.

- Twilio signature validation recomputes the HMAC SHA1 signature over the exact public URL plus sorted POST parameters and compares with a constant time comparison. Invalid signatures get HTTP 403 on both voice webhooks.
- Validation fails closed when deployed: if `PUBLIC_BASE_URL` is set but `TWILIO_AUTH_TOKEN` was forgotten, unsigned webhooks are refused. Unsigned access exists only for local runs with no public URL configured.
- The call log fails closed too. With no `CALLS_ADMIN_TOKEN` configured, `GET /calls` serves nothing, because the log holds call transcripts. With a token set, the header comparison is constant time.
- The call log limit is clamped between 1 and 100, and a limit of zero cannot dump the whole log.
- Spoken text is XML escaped before entering TwiML, so article or caller text cannot break out of the Say verb.
- The ask question is schema bounded to 2000 characters, rejecting oversized payloads before retrieval runs.
- Unsafe requests are refused by rule, and no route can reveal a secret, move money, or bypass identity verification, because no such capability exists in the code.
- Secrets live in the hosting dashboard only. The repository contains no Twilio credentials, and the health route exposes protection state as booleans without values.

## Testing

```bash
.venv/bin/python -m pytest tests/ -q
```

Live main carries 31 tests. The helpdesk suite covers health, greeting TwiML, grounded English voice response, empty speech reprompt, ask answers in all three languages with citations, honest unknown handling, scam warning, unsafe refusal, language detection, safety patterns, retrieval threshold, three languages in every article, scoring breakdown, call log recording, signature validation, admin gating, both fail closed paths, log limit clamping, and oversized question rejection. The caller phrase suite adds nine parametrized cases: password, late payment, and human agent requests in Yoruba with diacritics, Yoruba without diacritics, and Nigerian Pidgin, each asserting detected language, grounded retrieval, correct article, and answer language.

Continuous integration runs `pytest -q` on Python 3.12 for pushes and pull requests to main. No coverage percentage is claimed because the repository does not publish a coverage report.

## Judge Route

1. Open the live health route and confirm six articles, three languages, and the protection flags.
2. Post the Pidgin payment question to `/ask` and read the grounded Pidgin answer with its citation and score of 100.
3. Post the Yoruba password question and confirm the answer returns in Yoruba from the password article.
4. Describe a scam with an OTP request and gift card payment. Confirm the spoken warning text leads the answer and the flag reasons are listed.
5. Ask about the weather in Paris. Confirm the honest do not know answer with human support hours and a grounded score of 0. No invented answer.
6. Watch the demo video for the same five paths over a real call flow, then run the test suite locally and confirm 31 passing tests.

## Roadmap

- Add Gemini or Groq generation over the retrieved article only, kept behind the same citation and threshold rules, so phrasing improves without weakening grounding.
- Measure Yoruba and Pidgin transcription quality with real callers and tune the speech language settings from that evidence.
- Replace keyword retrieval with embeddings only if the threshold refusal and citation behaviour are preserved and retested.
- Add a reviewer view over the JSONL log so human grading feeds back into article keywords and safety patterns.

## Limits

- Retrieval is keyword scoring, not embeddings or a language model. It is exact and auditable and refuses below threshold, but paraphrases far from article keywords will miss.
- Language detection is marker word scoring. Short or heavily mixed utterances can be misclassified, and the detected language is logged so errors are visible in review.
- Speech recognition language defaults to `en-NG`. Yoruba and Pidgin transcription quality depends on the Twilio recogniser and should be measured with real callers before launch claims are made.
- The knowledge base articles are curated help centre text for the prototype, not a named client official documentation. Swap in the real documents and rerun the tests before production.
- Scoring verifies grounding, citation, language, and safety handling from the interaction itself. It is not a substitute for human review of answer quality, which the JSONL log is designed to feed.
- The audit log is a local JSONL file. A multi instance deployment needs shared storage before the log can be treated as complete.

## Contributing

Issues and pull requests are welcome. New knowledge articles must carry keywords, a source line, and answers in all three languages, and the test suite enforces that shape. Caller phrase examples must be synthetic, with no real caller data, and Yoruba wording should be reviewed by a fluent speaker. Run the full pytest suite before opening a pull request, and keep headings and titles free of hyphens and dashes.

## Licence

MIT. See [LICENSE](LICENSE). Copyright 2026 Sherif Olabode.
