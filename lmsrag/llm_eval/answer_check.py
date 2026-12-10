"""Safe mathematical answer comparison and five-run solver consensus."""
from __future__ import annotations

import ast
import math
import re
from typing import Any

import sympy as sp

_MAX_EXPRESSION_LENGTH = 512
_MAX_AST_NODES = 96
_MAX_EXPONENT = 100


def _normalize_expression(value: str) -> str:
    expression = value.strip().strip("`$").strip()
    expression = expression.replace("−", "-").replace("×", "*").replace("·", "*").replace("÷", "/")
    expression = re.sub(r"\\(?:left|right)\b", "", expression)
    expression = expression.replace(r"\cdot", "*").replace(r"\times", "*").replace(r"\div", "/")
    expression = expression.replace(r"\pi", "pi").replace("π", "pi")
    # mixed numbers: "6\dfrac{1}{4}" and "6 1/4" are 6 + 1/4, not 6 * 1/4
    expression = re.sub(r"(?<![\d.}])(\d+)\s*\\[dt]?frac\{(\d+)\}\{(\d+)\}", r"(\1+\2/\3)", expression)
    expression = re.sub(r"(?<![\d./])(\d+)\s+(\d+)/(\d+)(?![\d./])", r"(\1+\2/\3)", expression)
    previous = None
    while previous != expression:  # innermost first, so \frac{-8 + \sqrt{16}}{4} works
        previous = expression
        expression = re.sub(r"\\sqrt\s*\{([^{}]+)\}", r"sqrt(\1)", expression)
        expression = re.sub(r"\\(?:d|t)?frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", expression)
    expression = re.sub(r"\\sqrt\s*\(([^()]*)\)", r"sqrt(\1)", expression)
    expression = re.sub(r"\\sqrt\s*(\d+)", r"sqrt(\1)", expression)
    expression = expression.replace("∛", "cbrt").replace("√", "sqrt")
    expression = re.sub(r"(?<![A-Za-z])sqrt\s*(\d+)", r"sqrt(\1)", expression)
    expression = re.sub(r"(?<![A-Za-z])cbrt\s*(\d+)", r"cbrt(\1)", expression)
    expression = expression.replace("^", "**")
    expression = re.sub(
        r"(?<=\d)\s*(?!(?:[eE][+-]?\d))(?=(?:sqrt|cbrt|[A-Za-z]|\())",
        "*",
        expression,
    )
    expression = re.sub(r"(?<=\))\s*(?=(?:[A-Za-z]|\())", "*", expression)
    if len(expression) > _MAX_EXPRESSION_LENGTH:
        raise ValueError(f"Math expression exceeds {_MAX_EXPRESSION_LENGTH} characters")
    return expression


def _parse_node(node: ast.AST) -> sp.Expr:
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("Only numeric constants are supported")
        if isinstance(node.value, float) and not math.isfinite(node.value):
            raise ValueError("Non-finite numeric constants are not supported")
        return sp.Rational(str(node.value)) if isinstance(node.value, float) else sp.Integer(node.value)
    if isinstance(node, ast.Name):
        if node.id == "pi":
            return sp.pi
        if node.id == "e":
            return sp.E
        if node.id in {"sqrt", "cbrt"}:
            raise ValueError(f"{node.id} must be called with one argument")
        return sp.Symbol(node.id)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _parse_node(node.operand)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp):
        left = _parse_node(node.left)
        right = _parse_node(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
        if isinstance(node.op, ast.Pow):
            if right.is_number and right.is_real is True and abs(right) > _MAX_EXPONENT:
                raise ValueError(f"Exponent magnitude must not exceed {_MAX_EXPONENT}")
            return left ** right
        raise ValueError(f"Unsupported math operator: {type(node.op).__name__}")
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords and len(node.args) == 1:
        argument = _parse_node(node.args[0])
        if node.func.id == "sqrt":
            return sp.sqrt(argument)
        if node.func.id == "cbrt":
            return sp.real_root(argument, 3)
        raise ValueError(f"Unsupported math function: {node.func.id}")
    raise ValueError(f"Unsupported math syntax: {type(node).__name__}")


def parse_math_expression(value: str | int | float) -> sp.Expr:
    """Parse arithmetic using a small AST allowlist; never evaluate input as Python."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError("Math answers must be strings or finite numbers")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Math answers must be finite")
    expression = _normalize_expression(str(value))
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"Invalid math expression: {value!r}") from exc
    if sum(1 for _ in ast.walk(tree)) > _MAX_AST_NODES:
        raise ValueError(f"Math expression exceeds {_MAX_AST_NODES} syntax nodes")
    return _parse_node(tree.body)


def _expected_expression(answer_key: str | int | float, answer_type: str | None) -> sp.Expr:
    expected = parse_math_expression(answer_key)
    normalized_type = (answer_type or "").casefold()
    if normalized_type == "radical":
        return sp.sqrt(expected)
    if normalized_type == "cuberoot":
        return sp.real_root(expected, 3)
    return expected


_ASSIGNMENT = re.compile(r"^\s*[A-Za-z](?:_\{?\w+\}?)?\s*=\s*")
_BARE_VARIABLE = re.compile(r"\s*[A-Za-z](?:_\{?\w+\}?)?\s*")
_THOUSANDS = re.compile(r"(?<![\d/.,])\d{1,3}(?:,\d{3})+(?![\d,])")
_PLUS_MINUS = re.compile(r"\\pm|±|\+/-")
# LaTeX written into a JSON string without doubling the backslash: "\frac" decodes to form feed + "rac"
_JSON_ESCAPES = ((re.compile("\x0c"), r"\\f"), (re.compile("\x08"), r"\\b"), (re.compile("\x0b"), r"\\v"),
                 (re.compile(r"\t(?=[A-Za-z])"), r"\\t"), (re.compile(r"\r(?=[A-Za-z])"), r"\\r"),
                 (re.compile(r"\n(?=(?:eq|e|u|ot|abla)(?![A-Za-z]))"), r"\\n"))


def restore_latex_escapes(text: str) -> str:
    """Undo JSON escapes that ate the backslash of a LaTeX command (``\\x0crac`` -> ``\\frac``)."""
    for pattern, replacement in _JSON_ESCAPES:
        text = pattern.sub(replacement, text)
    return text


def _split_top_level(text: str, separators: tuple[str, ...] = (",", ";", " or ", " and ")) -> list[str]:
    """Split on the separators (default commas, semicolons, ' or ', ' and ') that are outside (), [], {}."""
    parts, depth, start, i = [], 0, 0, 0
    lowered = text.casefold()
    while i < len(text):
        char = text[i]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth = max(0, depth - 1)
        elif depth == 0:
            for sep in separators:
                if lowered.startswith(sep, i) and not (sep == "=" and (text[i - 1:i] in "<>!=" and i > 0
                                                                       or text[i + 1:i + 2] == "=")):
                    parts.append(text[start:i])
                    i += len(sep)
                    start = i
                    break
            else:
                i += 1
                continue
            continue
        i += 1
    parts.append(text[start:])
    return [part.strip() for part in parts if part.strip()]


def _last_of_chain(text: str) -> str:
    """``(-2 + 6)/2 = 4/2 = 2`` -> ``2``: the final member of a chain of top-level equalities."""
    members = _split_top_level(text, ("=",))
    return members[-1] if len(members) > 1 else text


def _bracketed(text: str) -> tuple[str, list[str]] | None:
    """``("(", ["2", "-1"])`` for a tuple ``(2, -1)``, ``("{", [...])`` for a set; None when not bracketed."""
    text = text.strip().strip("$").strip()
    pairs = {"(": ")", "[": "]", "{": "}"}
    if len(text) < 2 or text[0] not in pairs or text[-1] != pairs[text[0]]:
        return None
    depth = 0
    for i, char in enumerate(text):
        depth += char in "([{"
        depth -= char in ")]}"
        if depth == 0 and i < len(text) - 1:
            return None  # "(1) + (2)": the first bracket closes before the end
    inner = _split_top_level(text[1:-1], (",", ";"))
    return (text[0], inner) if len(inner) > 1 else None


def _parse_answer(value: str | int | float) -> tuple[list[str], bool]:
    """(values, ordered): ordered is True for a tuple ``(2, -1)`` or ``[2, -1]``, whose order matters."""
    if not isinstance(value, str):
        return [str(value)], False
    text = restore_latex_escapes(value).strip().strip("$").strip()
    text = _THOUSANDS.sub(lambda m: m.group(0).replace(",", ""), text)
    members = _split_top_level(text, ("=",))
    if len(members) > 1 and not _BARE_VARIABLE.fullmatch(members[0]):
        text = members[-1]
    bracketed = _bracketed(text)
    parts = bracketed[1] if bracketed else _split_top_level(text)
    values = []
    for part in parts:
        part = _last_of_chain(_ASSIGNMENT.sub("", part.strip().strip("$").strip()))
        if _PLUS_MINUS.search(part):
            values += [_PLUS_MINUS.sub("+", part, count=1), _PLUS_MINUS.sub("-", part, count=1)]
        elif part:
            values.append(part)
    return values or [text], bool(bracketed and bracketed[0] in "([")


def answer_values(value: str | int | float) -> list[str]:
    """The separate values of an answer: ``"x = 1, x = 3/2"`` -> ``["1", "3/2"]``; ``a \\pm b`` -> ``[a+b, a-b]``.

    A single-valued answer gives a one-element list. Thousands separators (``1,000``) are not split. A chain of
    working that ends in the result (``(-2+6)/2, (4-6)/2 = (2, -1)``) gives the values of its last member, and a
    tuple or set (``(2, -1)``, ``{2, 1/2}``) gives its elements.
    """
    return _parse_answer(value)[0]


def _percent_number(value: str | int | float) -> str | None:
    """``"37.5%"`` -> ``"37.5"``; None when the value is not a percent."""
    if isinstance(value, str) and value.strip().endswith("%"):
        return value.strip()[:-1].strip()
    return None


def _single_equivalent(candidate, answer_key, answer_type, rel_tol, abs_tol) -> bool:
    if isinstance(candidate, str) and isinstance(answer_key, str):
        candidate, answer_key = restore_latex_escapes(candidate), restore_latex_escapes(answer_key)
        if (answer_type or "").casefold() not in {"radical", "cuberoot"}:
            if re.sub(r"\s+", "", candidate).casefold() == re.sub(r"\s+", "", answer_key).casefold():
                return True
    left, right = _percent_number(candidate), _percent_number(answer_key)
    if left is not None and right is not None:  # 37.5% against 37.5%: compare the numbers only
        return _symbolic_equivalent(left, right, answer_type, rel_tol, abs_tol)
    if left is not None:  # 37.5% matches 37.5 (percent sign dropped) and 0.375
        return any(_symbolic_equivalent(c, answer_key, answer_type, rel_tol, abs_tol)
                   for c in (left, f"({left})/100"))
    if right is not None:
        return any(_symbolic_equivalent(candidate, k, answer_type, rel_tol, abs_tol)
                   for k in (right, f"({right})/100"))
    return _symbolic_equivalent(candidate, answer_key, answer_type, rel_tol, abs_tol)


def _symbolic_equivalent(candidate, answer_key, answer_type, rel_tol, abs_tol) -> bool:
    try:
        actual = parse_math_expression(candidate)
        expected = _expected_expression(answer_key, answer_type)
        difference = sp.simplify(actual - expected)
        if difference == 0 or difference.is_zero is True:
            return True
        if not difference.free_symbols:
            actual_value = float(sp.N(actual, 30))
            expected_value = float(sp.N(expected, 30))
            return math.isclose(actual_value, expected_value, rel_tol=rel_tol, abs_tol=abs_tol)
    except (ValueError, TypeError, ZeroDivisionError, OverflowError):
        return False
    return False


def answers_equivalent(
    candidate: str | int | float,
    answer_key: str | int | float,
    answer_type: str | None = None,
    *,
    rel_tol: float = 1e-9,
    abs_tol: float = 1e-9,
) -> bool:
    """Compare exact/symbolic answers, restoring Khan radical answer formats.

    Answers with several values (roots of an equation, ``a \\pm b``) are compared as multisets, in any order;
    a leading ``x =`` is ignored. Two tuples (``(2, -1)``, points) are compared in order. A percent matches the
    same number written without ``%`` or as a decimal.
    """
    if _single_equivalent(candidate, answer_key, answer_type, rel_tol, abs_tol):
        return True
    (left, left_ordered), (right, right_ordered) = _parse_answer(candidate), _parse_answer(answer_key)
    if len(left) != len(right):
        return False
    if len(left) == 1:  # e.g. "x = 2" against "2"
        return _single_equivalent(left[0], right[0], answer_type, rel_tol, abs_tol)
    if left_ordered and right_ordered:
        return all(_single_equivalent(a, b, answer_type, rel_tol, abs_tol) for a, b in zip(left, right))
    remaining = list(right)
    for value in left:
        match = next((k for k, other in enumerate(remaining)
                      if _single_equivalent(value, other, answer_type, rel_tol, abs_tol)), None)
        if match is None:
            return False
        remaining.pop(match)
    return True


_MATH_DELIMITERS = re.compile(r"\\[()\[\]]")


def strip_math_delimiters(text: str | int | float) -> str | int | float:
    """``\\( x = 1/2 \\)`` -> ``x = 1/2``; ``37.5\\%`` -> ``37.5%``; LaTeX spacing ``\\,`` ``\\!`` dropped.

    DeepSeek writes its final answers inside inline-math delimiters, which the checker does not parse. Used by the
    v2 solver path only (``run.parse_final_answer``, the cascade comparison); the H7 answers were scored without it.
    """
    if not isinstance(text, str):
        return text
    text = _MATH_DELIMITERS.sub(" ", text).replace(r"\%", "%").replace(r"\,", "").replace(r"\!", "")
    return re.sub(r"\s+", " ", text).strip()


def is_numeric_expression(problem: str) -> bool:
    """True only when the entire prompt is a parseable, symbol-free expression."""
    if not isinstance(problem, str) or not problem.strip():
        return False
    if not re.fullmatch(r"[0-9A-Za-z\s()+\-*/^.,{}\\$×·÷−√∛π]+", problem):
        return False
    try:
        return not parse_math_expression(problem).free_symbols
    except ValueError:
        return False


def solver_majority(
    solver_answers: list[str | int | float],
) -> str | int | float | None:
    """Return a strict majority answer from exactly five independent solver outputs."""
    if len(solver_answers) != 5:
        raise ValueError("Exactly five independent solver answers are required")
    groups: list[list[str | int | float]] = []
    for answer in solver_answers:
        if isinstance(answer, str) and not answer.strip():
            continue
        for group in groups:
            if answers_equivalent(answer, group[0]):
                group.append(answer)
                break
        else:
            groups.append([answer])
    winners = [group for group in groups if len(group) >= 3]
    return winners[0][0] if len(winners) == 1 else None


def evaluate_answer(
    problem: str,
    answer_key: str | int | float,
    candidate: str | int | float,
    *,
    answer_type: str | None = None,
    solver_answers: list[str | int | float] | None = None,
) -> dict[str, Any]:
    """Verify the candidate and answer key against SymPy or five-run consensus."""
    if is_numeric_expression(problem):
        solved = sp.simplify(parse_math_expression(problem))
        expected = str(solved)
        return {
            "method": "sympy",
            "correct": (
                answers_equivalent(expected, answer_key, answer_type)
                and answers_equivalent(candidate, answer_key, answer_type)
            ),
            "consensus_answer": expected,
        }
    if solver_answers is None:
        raise ValueError("Non-expression problems require five independent solver answers")
    consensus = solver_majority(solver_answers)
    return {
        "method": "solver_majority",
        "correct": (
            consensus is not None
            and answers_equivalent(consensus, answer_key, answer_type)
            and answers_equivalent(candidate, answer_key, answer_type)
        ),
        "consensus_answer": consensus,
    }
