"""Optional Socratic AI hint generator with offline deterministic fallback."""
from __future__ import annotations

import json


def _fallback_hint(
    student_code: str,
    error_message: str,
    sample_expected: str = "",
    sample_actual: str = "",
) -> str:
    err = (error_message or "").lower()
    if "syntaxerror" in err:
        return "Check for a missing colon `:`, unclosed bracket `)`, or mismatched quotes near the reported line."
    if "indentationerror" in err:
        return "Python uses 4 spaces for blocks inside `if`, `for`, or `def`. Make sure your indentation aligns cleanly."
    if "nameerror" in err:
        return "A variable or function name is being used before it is defined, or there is a spelling typo."
    if "eoferror" in err:
        return "Your code called `input()` more times than the test case provided inputs. Check how many lines of input the problem expects."
    if "typeerror" in err or "valueerror" in err:
        return "Remember `input()` returns text (`str`). Convert numbers with `int(...)` or `float(...)` before doing math."
    if "time limit exceeded" in err:
        return "Your loop may be running forever. Check that your `while` loop variable changes on every iteration."
    if sample_expected and sample_actual:
        return (
            "Your code ran without errors, but the printed output differs from the sample case. "
            "Check spacing, capitalization, or edge cases (like 0 or negative numbers)."
        )
    if not student_code.strip():
        return "Start by reading the input with `input()` and printing a test value to verify your logic."
    return "Trace your code line by line with the sample input on paper, and compare each variable's value."


def generate_socratic_hint(
    problem_statement: str,
    student_code: str,
    error_message: str = "",
    sample_expected: str = "",
    sample_actual: str = "",
    provider: str = "",
    api_key: str = "",
) -> str:
    """
    Return a short Socratic hint without revealing the full solution.

    Uses OpenAI or Gemini when configured; otherwise uses deterministic beginner hints.
    """
    if not provider or not api_key:
        return _fallback_hint(student_code, error_message, sample_expected, sample_actual)

    prompt = (
        "You are a friendly CBSE Class 6-12 Computer Science tutor on SutraKaksh. "
        "Give a 1-2 sentence Socratic hint pointing the student toward their bug. "
        "NEVER write the full corrected solution.\n\n"
        f"Problem:\n{problem_statement[:600]}\n\n"
        f"Student code:\n{student_code[:800]}\n\n"
        f"Error / Mismatch:\n{error_message[:300]}\n"
        f"Sample Expected: {sample_expected[:150]}\nSample Actual: {sample_actual[:150]}"
    )

    try:
        import httpx

        if provider.lower() == "openai":
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 120,
                    "temperature": 0.4,
                },
                timeout=8.0,
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"].strip()

        if provider.lower() == "gemini":
            resp = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}",
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=8.0,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        # Fail gracefully to deterministic hint if API call fails or times out
        return _fallback_hint(student_code, error_message, sample_expected, sample_actual)

    return _fallback_hint(student_code, error_message, sample_expected, sample_actual)
