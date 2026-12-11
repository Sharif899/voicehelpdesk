"""Grounded retrieval over local help centre articles.

Articles are Markdown files in knowledge/ with a title, a Keywords line, a
Source line, and one answer section per language. Retrieval is keyword
scoring with title and keyword weighting. An answer is only returned when
the best article clears a threshold, so the help desk says it does not know
instead of inventing. Every answer carries its citation.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .language import normalise

STOPWORDS = {
    "the", "a", "an", "is", "are", "i", "my", "me", "to", "of", "for",
    "how", "what", "when", "can", "do", "does", "and", "or", "in", "on",
    "please", "help", "want", "need", "get", "it", "this", "that",
}

SECTION_BY_LANGUAGE = {"en": "English", "yo": "Yoruba", "pcm": "Nigerian Pidgin"}
MIN_SCORE = 2.0


@dataclass
class Article:
    slug: str
    title: str
    keywords: str
    source: str
    answers: dict[str, str]


@dataclass
class RetrievalResult:
    article: Article | None
    score: float

    @property
    def grounded(self) -> bool:
        return self.article is not None

    def answer(self, language: str) -> str:
        if self.article is None:
            return ""
        return self.article.answers.get(language) or self.article.answers["en"]

    @property
    def citation(self) -> str:
        if self.article is None:
            return ""
        return f"{self.article.source} ({self.article.slug})"


def parse_article(path: Path) -> Article:
    text = path.read_text(encoding="utf-8")
    title = ""
    keywords = ""
    source = ""
    answers: dict[str, str] = {}
    current: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        if current:
            lang = {v: k for k, v in SECTION_BY_LANGUAGE.items()}[current]
            answers[lang] = " ".join(buffer).strip()

    for line in text.splitlines():
        line = line.strip()
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("Keywords:"):
            keywords = line[len("Keywords:"):].strip()
        elif line.startswith("Source:"):
            source = line[len("Source:"):].strip()
        elif line.startswith("## "):
            flush()
            current = line[3:].strip()
            buffer = []
        elif line and current:
            buffer.append(line)
    flush()
    return Article(slug=path.name, title=title, keywords=keywords,
                   source=source, answers=answers)


def load_articles(knowledge_dir: Path) -> list[Article]:
    return [parse_article(p) for p in sorted(knowledge_dir.glob("*.md"))]


def _tokens(text: str) -> list[str]:
    return [t for t in normalise(text).split() if t not in STOPWORDS and len(t) > 2]


def retrieve(question: str, articles: list[Article]) -> RetrievalResult:
    q_tokens = _tokens(question)
    if not q_tokens:
        return RetrievalResult(article=None, score=0.0)
    best: Article | None = None
    best_score = 0.0
    for article in articles:
        title_tokens = set(_tokens(article.title))
        keyword_tokens = set(_tokens(article.keywords))
        body_tokens = set(_tokens(" ".join(article.answers.values())))
        score = 0.0
        for token in q_tokens:
            if token in title_tokens:
                score += 3.0
            if token in keyword_tokens:
                score += 2.0
            if token in body_tokens:
                score += 1.0
        if score > best_score:
            best, best_score = article, score
    if best is None or best_score < MIN_SCORE:
        return RetrievalResult(article=None, score=best_score)
    return RetrievalResult(article=best, score=best_score)
