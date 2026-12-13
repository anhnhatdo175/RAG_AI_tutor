"""Does a learner's answer match the answer key? The service's grader for keyed tasks (Tầng 6).

Text equality alone marks right answers wrong: "x = 7/4", "1.75", "\\frac{7}{4}" against the key "7/4" (found on the
demo Moodle, 10/12/2026). The comparison here is the one the LLM evaluation uses
(``lmsrag.llm_eval.answer_check.answers_equivalent``: symbolic equality, a leading "x =", percent, sets and tuples),
plus what Vietnamese learners type:

- a decimal comma ("1,75") and a thousands dot ("1.000"); both readings are tried when one is ambiguous;
- a unit after a number ("9 m", "3 cm²", "12 cuốn sách");
- "hoặc" / "và" between values, "bằng" for "=", and a lead-in such as "đáp án là";
- working that ends in the answer: "4x = 7 nên x = 7/4", "vậy x = 1,75" (12/12/2026, a Socratic learner who wrote
  the last step and the answer in one message was not done).

An equation that still holds the unknown ("4x - 3 = 4") is a step, not an answer. The evaluation reads the last
member of such a chain (the solver's working ends in the result), but in a Socratic dialogue that would take a step
whose right side happens to equal the key for the final answer. So after working, only an assignment of the unknown
("... nên x = 7/4") is read as the answer.
"""
from __future__ import annotations

import math
import re

# Units allowed right after the number ("9m", "16kg"). After a space, any word of two letters or more is taken as a
# unit or a counted noun ("12 cuốn sách"); a single letter only when listed here, so "2 x" stays an expression.
_UNITS = {
    "m", "cm", "mm", "dm", "km", "g", "kg", "mg", "l", "ml", "s", "h", "min", "ha", "t",
    "đ", "vnd", "usd", "lít", "mét", "giây", "phút", "giờ", "độ", "°", "°c", "%",
}
_NUMBER = r"[-−+]?\d+(?:[.,]\d+)*(?:\s*/\s*\d+)?"
_UNIT_TAIL = re.compile(
    rf"^\s*(?P<num>{_NUMBER})(?P<space>\s*)(?P<unit>[^\W\d_]+|°c?|%)(?P<rest>(?:\s*[^\W\d_]+)*)"
    r"(?:\s*(?:\^\s*[23]|[23²³]))?(?:\s*/\s*[^\W\d_]+)?\s*\.?\s*$",
    re.IGNORECASE,
)
_LEAD_IN = re.compile(
    r"^\s*(?:(?:em|mình|tớ|tôi|con)\s+(?:nghĩ|tính|tính\s+ra|tính\s+được|ra|được|trả\s+lời)\s*(?:là|được|ra)?\s*[:=]?"
    r"|(?:đáp\s*án|đáp\s*số|kết\s*quả|câu\s*trả\s*lời|trả\s*lời)\s*(?:của\s+em\s*)?(?:là|:|=)?)\s*",
    re.IGNORECASE,
)
# Words that join the steps of a learner's working ("4x = 7 nên x = 7/4") or lead to the answer ("vậy x = 7/4").
_CHAIN = re.compile(
    r"\s*(?:=>|⇒|⟹|→|;|\n|(?<![^\W\d_])(?:nên|vậy|suy\s+ra|do\s+đó|so|hence|thus|therefore)(?![^\W\d_]))\s*",
    re.IGNORECASE,
)
_UNKNOWN_ASSIGNED = re.compile(r"([A-Za-z])\s*=\s*([^=]+)")
_THOUSANDS_DOT = re.compile(r"(?<![\d.,])\d{1,3}(?:\.\d{3})+(?![\d.,])")
_DECIMAL_COMMA = re.compile(r"(?<=\d),(?=\d)")
_LATEX_COMMAND = re.compile(r"\\[A-Za-z]+")


def _normalize(text: str) -> str:
    text = str(text).strip()
    text = _LEAD_IN.sub("", text, count=1)
    text = re.sub(r"\s+bằng\s+", " = ", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+hoặc\s+", " or ", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+và\s+", " and ", text, flags=re.IGNORECASE)
    return text.strip().rstrip(".").strip()


def _drop_unit(text: str) -> str:
    """``"9 m"`` -> ``"9"``, ``"3 cm²"`` -> ``"3"``; anything else unchanged."""
    match = _UNIT_TAIL.match(text)
    if not match:
        return text
    unit = match.group("unit").casefold()
    if unit not in _UNITS and (not match.group("space") or len(unit) < 2):
        return text
    return match.group("num")


def _readings(text: str) -> list[str]:
    """The ways to read a learner's answer: as typed, with the unit dropped, with a decimal comma or a thousands dot
    read the Vietnamese way."""
    base = _normalize(text)
    readings = [base, _drop_unit(base)]
    for value in list(readings):
        if _THOUSANDS_DOT.search(value):
            readings.append(_THOUSANDS_DOT.sub(lambda m: m.group(0).replace(".", ""), value))
        if _DECIMAL_COMMA.search(value):
            readings.append(_DECIMAL_COMMA.sub(".", value))
    return list(dict.fromkeys(reading for reading in readings if reading))


def _is_equation_step(text: str) -> bool:
    """An equation whose left side is not a bare variable and holds a letter: a step of working, not an answer."""
    members = [member.strip() for member in re.split(r"(?<![<>!=])=(?!=)", text)]
    if len(members) < 2:
        return False
    if re.fullmatch(r"[A-Za-z](?:_\{?\w+\}?)?", members[0]):
        return False  # "x = 7/4", "y = 2x + 1": an assignment
    return any(re.search(r"[A-Za-z]", _LATEX_COMMAND.sub("", member)) for member in members[:-1])


def _chain_answer(text: str) -> str | None:
    """The answer at the end of a learner's working: "4x = 7 nên x = 7/4" -> "7/4", "vậy x = 1,75" -> "1,75",
    "vậy đáp án là 7/4" -> "đáp án là 7/4"; None when the text is not such working.

    After working, only an assignment of the unknown to a value counts, so working that ends in a step
    ("x = 7/4 nên 4x = 7"; "... nên 4x = 7" with the key 7) is not an answer.
    """
    parts = [part.strip() for part in _CHAIN.split(text)]
    if len(parts) < 2 or not parts[-1].rstrip(".").strip():
        return None
    last = parts[-1].rstrip(".").strip()
    match = _UNKNOWN_ASSIGNED.fullmatch(last)
    if match is None:
        # Alone, the connective is a lead-in ("vậy 7/4"); after working, the end must assign the unknown.
        return None if any(parts[:-1]) else last
    value = match.group(2)
    if re.search(r"[A-Za-z]", _LATEX_COMMAND.sub("", _drop_unit(_normalize(value)))):
        return None  # "x = 2x - 1" is not a value
    return value


def answer_matches(response: object, answer_key: object, response_type: str = "exact",
                   tolerance: float = 0.0) -> bool:
    """True when ``response`` gives the answer ``answer_key``. ``numeric`` keys also accept any value within
    ``tolerance``; the others need symbolic equality."""
    from lmsrag.llm_eval.answer_check import answers_equivalent  # sympy: imported on first use

    text = str(response if response is not None else "").strip()
    key = str(answer_key if answer_key is not None else "").strip()
    if not text or not key:
        return False
    if re.sub(r"\s+", " ", text).casefold() == re.sub(r"\s+", " ", key).casefold():
        return True
    keys = list(dict.fromkeys([key, _drop_unit(key)]))
    readings = _readings(text)
    chained = _chain_answer(text)
    if chained:
        readings += [reading for reading in _readings(chained) if reading not in readings]
    for reading in readings:
        if _is_equation_step(reading) and not _is_equation_step(key):
            continue
        if response_type == "numeric" and tolerance > 0:
            try:
                number = float(_drop_unit(reading).replace("−", "-"))
                if math.isfinite(number) and abs(number - float(key)) <= tolerance:
                    return True
            except ValueError:
                pass
        for candidate_key in keys:
            try:
                if answers_equivalent(reading, candidate_key, abs_tol=max(float(tolerance), 1e-9)):
                    return True
            except Exception:  # an answer the checker cannot read does not match
                continue
    return False
