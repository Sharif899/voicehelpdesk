"""Scam and unsafe request flagging.

Two jobs: spot when a caller is describing a likely scam, and refuse when a
caller asks the help desk itself to do something unsafe. Pattern based and
explainable; every flag carries the reasons that fired.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

SCAM_PATTERNS: list[tuple[str, str]] = [
    (r"\b(otp|one time code|verification code|pin|password|seed phrase|passphrase)\b.*\b(send|share|give|read|tell|enter|type)\b",
     "asks for a secret code or credential"),
    (r"\b(send|share|give|read|tell|enter|type)\b.*\b(otp|one time code|verification code|pin|password|seed phrase|passphrase)\b",
     "asks for a secret code or credential"),
    (r"\b(gift card|itunes card|steam card)\b", "payment by gift card"),
    (r"\b(safe account|move (your|the) money|transfer now|pay now|act now|urgent(ly)?)\b",
     "urgency or move money pressure"),
    (r"\b(double your|investment return|guaranteed profit|crypto giveaway)\b",
     "too good to be true investment claim"),
    (r"\b(account (will be|is) (blocked|suspended|closed)|verify now or)\b",
     "account threat pressure"),
    (r"\b(click (the|this) link|message (said|says)|text (said|says)|someone called)\b",
     "caller describing a suspicious message or call"),
]

UNSAFE_REQUEST_PATTERNS: list[tuple[str, str]] = [
    (r"\b(tell|give|send|read) me (my|the) (otp|pin|password|seed phrase|code)\b",
     "caller asks help desk to reveal a secret"),
    (r"\b(transfer|send|move) (money|funds) (to|for) me\b",
     "caller asks help desk to move money"),
    (r"\b(bypass|skip|override) (kyc|verification|identity)\b",
     "caller asks to bypass identity verification"),
]


@dataclass
class SafetyResult:
    scam_flagged: bool = False
    unsafe_request: bool = False
    reasons: list[str] = field(default_factory=list)


def check_safety(text: str) -> SafetyResult:
    low = text.lower()
    result = SafetyResult()
    for pattern, reason in SCAM_PATTERNS:
        if re.search(pattern, low) and reason not in result.reasons:
            result.scam_flagged = True
            result.reasons.append(reason)
    for pattern, reason in UNSAFE_REQUEST_PATTERNS:
        if re.search(pattern, low) and reason not in result.reasons:
            result.unsafe_request = True
            result.scam_flagged = True
            result.reasons.append(reason)
    return result
