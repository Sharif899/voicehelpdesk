"""Synthetic examples for text routing.

The contributor reviewed the Yoruba and Nigerian Pidgin wording and
confirmed that both match the intended meanings.

The English gloss records what the caller means. The article identifies
when to use the example. Each Yoruba phrase also has a plain transcript
to check routing when a transcription omits diacritics. No real caller data.
"""
import pytest

from app.kb import retrieve
from app.language import detect_language
from app.main import ARTICLES


@pytest.mark.parametrize(
    "language, phrase, meaning, article",
    [
        # A caller cannot remember the password.
        ("yo", "Mo ti gbàgbé ọ̀rọ̀ aṣínà mi.",
         "I have forgotten my password.", "password-reset.md"),
        ("yo", "Mo ti gbagbe oro asina mi.",
         "I have forgotten my password.", "password-reset.md"),
        ("pcm", "I don forget my password.",
         "I have forgotten my password.", "password-reset.md"),
        # A caller wants to know why an incoming payment is late.
        ("yo", "Kí ló dé tí owó mi kò tíì dé?",
         "Why hasn't my money arrived yet?", "payment-delays.md"),
        ("yo", "Ki lo de ti owo mi ko tii de?",
         "Why hasn't my money arrived yet?", "payment-delays.md"),
        ("pcm", "Abeg, why my money never reach?",
         "Please, why hasn't my money arrived yet?", "payment-delays.md"),
        # A caller wants to speak to a human.
        ("yo", "Mo fẹ́ bá ènìyàn sọ̀rọ̀.",
         "I want to speak to a person.", "support-hours.md"),
        ("yo", "Mo fe ba eniyan soro.",
         "I want to speak to a person.", "support-hours.md"),
        ("pcm", "Abeg, I wan talk to an agent.",
         "Please, I want to speak to an agent.", "support-hours.md"),
    ],
)
def test_caller_phrase(language, phrase, meaning, article):
    assert detect_language(phrase) == language, meaning
    result = retrieve(phrase, ARTICLES)
    assert result.grounded, meaning
    assert result.article.slug == article, meaning
    assert result.article.answers[language] == result.answer(language), meaning
