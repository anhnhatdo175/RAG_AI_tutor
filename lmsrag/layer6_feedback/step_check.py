"""Is a learner's Socratic step right? A check by putting the answer key into the learner's equations (Tầng 6).

A step that transforms an equation correctly keeps its solution: with the key in place of the unknown, both sides of
the learner's equation stay equal, whether the step is the one the tutor asked about, joins several steps or takes
another method. The /tutor LLM judged such steps by the method it expected: for 5x/2 - (3 - 3x/2) = 4 (key 7/4) it
called "4x - 3 = 4" and "8x = 14" wrong 5 times out of 5 (12/12/2026). When this check has a verdict, the verdict
decides and the LLM only words the reply.

Verdict of ``check_step``:

- True: every equation of the message in a letter is true at the key ("4x = 7", "8x = 14", the distributed
  "-(3 - 3x/2) = -3 + 3x/2"), and none is false;
- False: one equation is false at the key and its letter is the unknown the key answers, or an equation of numbers
  only is false ("6 * 10 = 50");
- None (the LLM judges, as before): no equation, an equation the parser does not read or with more than one letter,
  a key that is not one real number (several values, a matrix, a complex number), or a false equation in a letter
  the key may not answer.

The key answers letter v only when the task itself has an equation in v alone that the key makes true (the demo's
5x/2 - (3 - 3x/2) = 4, "Solve 3y + 2 = 11"). A letter merely seen in the task is not enough: in Khan's
segment_addition (AB = 7x + 6, BC = 5x + 2, AC = 104, find BC: key 42) the working solves for x = 8, and the first
version of this check, which took any letter of the task's maths, called its right steps ("12x + 8 = 104") wrong.
Nor is an equation that only gives v a value: in extraneous_solutions the choice "$x = -7$" is the key, a root the
task's equation rejects. Several values given to one letter are the roots found ("x = 2, x = 9"), right when one is
the key.

Held out: the worked solutions of 3,313 rendered Khan problems, none seen while writing the check
(lmsrag/llm_eval/step_check_khan.py; reports/RESULTS.md, 12/12/2026). Where the task's equation names the unknown
(90 problems, 11 types), 92.5 % of 214 right steps are judged right and 92.5 % of 214 wrong steps wrong, none the
other way; elsewhere no lettered step is judged wrong.

A wrong step that happens to hold at the key passes, and a correct one written with rounded numbers can fail: the
check is a test at one point, not a proof of equivalence.

``inspect_step`` also says where a wrong message goes wrong: its first false equation and the true ones before it
("4x - 3 = 4 nên 4x = 1": right "4x - 3 = 4", wrong "4x = 1"), so the tutor can name the move that broke it instead
of guessing (it pointed at distributing the minus, a step the learner had done right; 12/12/2026).
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class StepCheck:
    """The verdict on a learner's message (see the module) and, when it is False, where it goes wrong."""

    verdict: bool | None
    right: tuple[str, ...] = ()  # the learner's equations true at the key, before the first false one
    wrong: str | None = None     # the first false equation: the error is in the move that wrote it

# The clauses of a message: steps joined by words or arrows, or text before a colon ("Nhân hai vế với 2: 5x - ...").
_CLAUSES = re.compile(
    r"\s*(?:=>|⇒|⟹|→|;|\n|,\s|:\s|\\(?:Rightarrow|Longrightarrow|implies|Leftrightarrow|iff|to)(?![A-Za-z])|"
    r"(?<![^\W\d_])(?:nên|vậy|suy\s+ra|do\s+đó|thì|ta\s+có|ta\s+được|được|so|then|hence|thus|therefore)(?![^\W\d_]))\s*",
    re.IGNORECASE,
)
_MATH_DELIMITERS = re.compile(r"\$|\\[()\[\]]")
_MATH_BREAK = re.compile(r"\$[ \t]+\$|\\\)[ \t]*\\\(")   # "$2x + 3 = 7$ $x = $": two pieces of maths, two clauses
_RELATIONS = re.compile(r"[<>≠≤≥≈]|=>")
_EQUALS = re.compile(r"(?<![<>!=])=(?!=)")
_LEADING_WORDS = re.compile(r"^(?:(?!(?:sqrt|cbrt|pi)\b)[^\W\d_]{2,}\s+)+")    # "ta có 4x = 7", "so 4x = 7"
_NOT_UNKNOWNS = {"i", "j"}  # the imaginary unit: "i^2 = -1" is not an equation in an unknown
_TRAILING_WORDS = re.compile(r"(?:\s+[^\W\d_]{2,})+$")   # "4x = 7 đúng không"
_DECIMAL_COMMA = re.compile(r"(?<=\d),(?=\d)")
_ASSIGNMENT = re.compile(r"^\s*[A-Za-z]\s*=\s*")
# TeX that only styles: spacing and sizes, and a command around its argument (\\blue{x}, \\color{green}{12}).
_TEX_SPACING = re.compile(r"\\(?:qquad|quad|displaystyle|textstyle|Huge|huge|LARGE|Large|large|small|[,;!:])(?![A-Za-z])")
_TEX_STYLED = re.compile(
    r"\\(?:color|textcolor)\{[^{}]*\}\{([^{}]*)\}"
    r"|\\(?!(?:d|t)?frac\b|sqrt\b|text\b|mathrm\b|operatorname\b|overline\b|underline\b|left\b|right\b|begin\b|end\b)"
    r"[A-Za-z]+\{([^{}]*)\}"
)
# "3 \\div \\dfrac{1}{7}" is 3 / (1/7): the parser reads \\dfrac{1}{7} as (1)/(7), so 3 / (1)/(7) without these.
_DIVIDED_FRACTION = re.compile(r"(?:\\div|÷)\s*(\\[dt]?frac\{[^{}]*\}\{[^{}]*\})")
_PERCENT = re.compile(r"(?<!\w)(\d+(?:[.,]\d+)?)\s*%")
_NUM_X_NUM = re.compile(r"(?<=\d)\s+[xX]\s+(?=\d)")
_LINE_GOES_ON = re.compile(r"(?<=[=+\-*/·×÷({])[ \t]*\n\s*|[ \t]*\n\s*(?=[=+\-*/·×÷)}]|\\(?:cdot|times|div)\b)")
_REL_TOL = 1e-6      # an equation in the unknown: exact, up to float noise
_ARITH_TOL = 5e-3    # an equation of numbers only: a rounded value ("22/7 = 3.14") is not an error


def _value(text: str):
    """The expression of one member, or None when the parser does not read it."""
    from lmsrag.llm_eval.answer_check import parse_math_expression  # sympy: imported on first use

    try:
        return parse_math_expression(_DECIMAL_COMMA.sub(".", text.strip()))
    except Exception:  # the parser is an allow-list; anything it refuses is not checked
        return None


def _key_value(answer_key: object):
    """The key as one real number ("7/4", "x = 7/4", "$x =$ 0.5"), or None (several values, letters, a matrix, a
    complex number)."""
    key = _MATH_DELIMITERS.sub(" ", str(answer_key if answer_key is not None else ""))
    value = _value(_ASSIGNMENT.sub("", key))
    if value is None or value.free_symbols or value.is_real is not True:
        return None
    return value


def _equations(text: str, *, allow_x_times: bool = False) -> list[str]:
    """The equations written in a text (a learner's message or a task), one per clause, words and styling removed."""
    text = _MATH_DELIMITERS.sub(" ", _MATH_BREAK.sub("\n", str(text or "")))
    text = _TEX_SPACING.sub(" ", text)
    previous = None
    while previous != text:
        previous = text
        text = _TEX_STYLED.sub(lambda match: match.group(1) if match.group(1) is not None else match.group(2), text)
    text = _DIVIDED_FRACTION.sub(r"/(\1)", text)
    text = _PERCENT.sub(r"(\1/100)", text)
    if allow_x_times:
        text = _NUM_X_NUM.sub(" * ", text)
    # A line that starts with an operator, or follows one, goes on with the line above ("x = 18/3" then "= 6").
    text = _LINE_GOES_ON.sub(" ", text)
    equations = []
    for clause in _CLAUSES.split(text):
        clause = clause.strip().rstrip("?.!").strip()
        if "=" not in clause or _RELATIONS.search(clause):
            continue
        equations.append(_TRAILING_WORDS.sub("", _LEADING_WORDS.sub("", clause)).strip())
    return equations


def _parse_equation(equation: str):
    """The members of an equation and its one letter (None for numbers only); None when it is not read or has
    more than one letter."""
    members = [member.strip() for member in _EQUALS.split(equation)]
    if len(members) < 2 or not all(members):
        return None
    exprs = [_value(member) for member in members]
    if any(expr is None for expr in exprs):
        return None
    symbols = set().union(*(expr.free_symbols for expr in exprs))
    if len(symbols) > 1 or any(len(symbol.name) != 1 or symbol.name in _NOT_UNKNOWNS for symbol in symbols):
        return None
    return exprs, next(iter(symbols), None)


def _holds(exprs, symbol, value, tolerance: float) -> bool | None:
    """Whether every member is equal at ``symbol = value``; None when a member is not a finite real there."""
    try:
        sides = [complex((expr.subs(symbol, value) if symbol is not None else expr).evalf()) for expr in exprs]
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    if any(side.imag != 0 or side.real != side.real or abs(side.real) == float("inf") for side in sides):
        return None
    return all(abs(a.real - b.real) <= tolerance * max(1.0, abs(a.real), abs(b.real)) for a, b in zip(sides, sides[1:]))


def _assigned(parsed) -> tuple[str, object] | None:
    """(letter, value) when a parsed equation only gives its letter a value ("x = 9", "-7 = x"), else None."""
    if parsed is None or parsed[1] is None or len(parsed[0]) != 2:
        return None
    (left, right), symbol = parsed
    for side, other in ((left, right), (right, left)):
        if side == symbol and not other.free_symbols:
            return symbol.name, other
    return None


def task_unknowns(task_prompt: str, answer_key: object) -> set[str]:
    """The letters whose value the key is: those of the task's own equations in one letter that the key makes true
    and that are not identities (the key, not any value, makes them true). An equation that only gives the letter a
    value is an answer slot or a choice ("$x = -7$" among the choices for the extraneous root), not the task's."""
    key = _key_value(answer_key)
    unknowns: set[str] = set()
    if key is None:
        return unknowns
    for equation in _equations(task_prompt):
        parsed = _parse_equation(equation)
        if parsed is None or parsed[1] is None or _assigned(parsed) is not None:
            continue
        exprs, symbol = parsed
        if _holds(exprs, symbol, key, _REL_TOL) and not _holds(exprs, symbol, key + 1, _REL_TOL):
            unknowns.add(symbol.name)
    return unknowns


def _equation_verdict(equation: str, key, unknowns: set[str]) -> str | None:
    """"true", "false" or "unsure" (false in a letter the key may not answer) for one equation; None when it says
    nothing (not read, more than one letter, numbers only and true)."""
    parsed = _parse_equation(equation)
    if parsed is None:
        return None
    exprs, symbol = parsed
    holds = _holds(exprs, symbol, key, _REL_TOL if symbol is not None else _ARITH_TOL)
    if holds is None:
        return None
    if symbol is None:
        return None if holds else "false"
    if holds:
        return "true"
    return "false" if symbol.name in unknowns else "unsure"


def inspect_step(message: str, answer_key: object, task_prompt: str = "") -> StepCheck:
    """The verdict on the learner's equations at the key and, for a wrong message, its first false equation with
    the true ones before it (see the module)."""
    key = _key_value(answer_key)
    if key is None:
        return StepCheck(None)
    unknowns = task_unknowns(str(task_prompt or ""), answer_key)
    allow_x_times = "x" not in unknowns and "X" not in unknowns
    checked = [(equation, _equation_verdict(equation, key, unknowns))
               for equation in _equations(message, allow_x_times=allow_x_times)]
    # Values given to one letter are alternatives, the roots found ("(x - 2)(x - 9) = 0 nên x = 2, x = 9"): when one
    # of them is the key, the others are roots the learner has yet to reject, not errors.
    assigned = [_assigned(_parse_equation(equation)) for equation, _ in checked]
    keyed = {item[0] for item, (_, verdict) in zip(assigned, checked) if item is not None and verdict == "true"}
    checked = [(equation, None if item is not None and item[0] in keyed and verdict != "true" else verdict)
               for item, (equation, verdict) in zip(assigned, checked)]
    verdicts = [verdict for _, verdict in checked]
    if "false" in verdicts:
        first = verdicts.index("false")
        right = tuple(clause for clause, verdict in checked[:first] if verdict == "true")
        return StepCheck(False, right=right, wrong=checked[first][0])
    if "unsure" in verdicts:
        return StepCheck(None)
    return StepCheck(True if "true" in verdicts else None)


def check_step(message: str, answer_key: object, task_prompt: str = "") -> bool | None:
    """True or False when the learner's equations can be checked at the key, else None (see the module)."""
    return inspect_step(message, answer_key, task_prompt).verdict
