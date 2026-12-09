"""Concept-rubric evaluator for open-ended Brainstorming / HOTS questions."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class BrainstormEvalResult:
    score: float
    matched_keywords: list[str]
    missing_keywords: list[str]
    feedback: str


def evaluate_brainstorm_response(
    response_text: str,
    expected_keywords: list[str],
    min_words: int = 8,
) -> BrainstormEvalResult:
    """
    Score a student's brainstorming answer against expected concept groups.

    Each item in `expected_keywords` may specify synonyms via `|` (e.g. "hash|dict|dictionary").
    """
    cleaned = (response_text or "").strip()
    words = re.findall(r"\w+", cleaned)
    if len(words) < min_words:
        return BrainstormEvalResult(
            score=0.0,
            matched_keywords=[],
            missing_keywords=list(expected_keywords),
            feedback=f"Please elaborate a bit more (at least {min_words} words explaining your reasoning).",
        )

    lowered = cleaned.lower()
    if not expected_keywords:
        return BrainstormEvalResult(
            score=100.0,
            matched_keywords=[],
            missing_keywords=[],
            feedback="Great effort! Your brainstorming answer has been recorded.",
        )

    matched: list[str] = []
    missing: list[str] = []
    for group in expected_keywords:
        alternatives = [alt.strip().lower() for alt in str(group).split("|") if alt.strip()]
        if any(alt in lowered for alt in alternatives):
            matched.append(str(group))
        else:
            missing.append(str(group))

    score = round((len(matched) / len(expected_keywords)) * 100.0, 2)
    if score >= 80:
        feedback = f"Strong reasoning! You covered {len(matched)}/{len(expected_keywords)} key concepts."
    elif score >= 40:
        feedback = (
            f"Good start ({len(matched)}/{len(expected_keywords)} key ideas). "
            f"Consider also addressing: {', '.join(m.split('|')[0] for m in missing)}."
        )
    else:
        feedback = (
            "Try connecting your idea to core concepts such as: "
            + ", ".join(m.split("|")[0] for m in missing)
            + "."
        )
    return BrainstormEvalResult(
        score=score,
        matched_keywords=matched,
        missing_keywords=missing,
        feedback=feedback,
    )
