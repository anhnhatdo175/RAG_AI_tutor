"""The keyed grader of Tầng 6 accepts an answer written another way, not a step of working (answer_match)."""
from __future__ import annotations

import pytest

from lmsrag.layer6_feedback.feedback import FeedbackLoop


def score(key: str, answer: str, response_type: str = "exact", tolerance: float = 0.0) -> float:
    task = {"answer_key": key, "response_type": response_type, "tolerance": tolerance}
    return FeedbackLoop._grade_answer_key(task, answer).score


# Found on the demo Moodle (10/12/2026): every one of these was graded 0 against "7/4".
@pytest.mark.parametrize("answer", ["7/4", "x = 7/4", "x=7/4", "1.75", "1,75", "x = 1,75", "7 / 4", r"\frac{7}{4}",
                                    "đáp án là 7/4", "Em nghĩ là 1.75"])
def test_the_same_value_written_another_way_is_right(answer: str) -> None:
    assert score("7/4", answer) == 1.0


@pytest.mark.parametrize("answer", ["4x = 7", "4x - 3 = 4", "5x/2 - 3 + 3x/2 = 4", "2", "1.7", "7",
                                    "Em không biết bắt đầu từ đâu ạ", ""])
def test_steps_and_other_values_are_wrong(answer: str) -> None:
    assert score("7/4", answer) == 0.0


def test_an_equation_in_the_unknown_is_a_step_even_when_its_right_side_is_the_key() -> None:
    assert score("4", "4x - 3 = 4") == 0.0
    assert score("4", "x = 4") == 1.0 and score("4", "x bằng 4") == 1.0
    assert score("4", "2 + 2 = 4") == 1.0  # arithmetic ending in the value: the learner's working
    assert score("y = 2x + 1", "y=1+2x") == 1.0 and score("y = 2x + 1", "y = 2x - 1") == 0.0


# Found 12/12/2026: a Socratic learner who wrote the last step and the answer in one message was not done.
@pytest.mark.parametrize("answer", ["vậy x = 7/4", "Vậy x = 1,75.", "suy ra x = 7/4", "vậy đáp án là 7/4",
                                    "4x = 7 nên x = 7/4", "4x = 7 => x = 1,75", "4x - 3 = 4; 4x = 7; x = 7/4"])
def test_working_that_ends_in_the_answer_is_right(answer: str) -> None:
    assert score("7/4", answer) == 1.0


@pytest.mark.parametrize("answer", ["4x = 7 nên x = 2", "x = 7/4 nên 4x = 7", "4x = 7 nên x = 2x - 1",
                                    "vậy 4x = 7"])
def test_working_that_ends_in_a_step_or_another_value_is_wrong(answer: str) -> None:
    assert score("7/4", answer) == 0.0


def test_working_ending_in_a_step_whose_right_side_is_the_key_is_not_the_answer() -> None:
    assert score("7", "4x - 3 = 4 nên 4x = 7") == 0.0
    assert score("7", "4x - 3 = 25 nên 4x = 28 nên x = 7") == 1.0
    assert score("10", "15 + 6t = 75 nên t = 10 phút", "numeric") == 1.0


@pytest.mark.parametrize("answer, expected", [
    ("9", 1.0), ("x = 9", 1.0), ("9 m", 1.0), ("9 mét", 1.0), ("9m^2", 1.0), ("9 cm²", 1.0), ("9 cuốn sách", 1.0),
    ("9,0", 1.0), ("3^2", 1.0), ("8", 0.0), ("2x", 0.0), ("9 x", 0.0), ("12 cuốn sách", 0.0),
])
def test_numeric_keys_take_units_and_expressions(answer: str, expected: float) -> None:
    assert score("9", answer, "numeric") == expected


def test_vietnamese_decimal_comma_and_thousands_dot() -> None:
    assert score("1.25", "1,25", "numeric") == 1.0 and score("0.5", "0,5", "numeric") == 1.0
    assert score("1000", "1.000", "numeric") == 1.0 and score("1000", "1,000", "numeric") == 1.0
    assert score("1000", "10.00", "numeric") == 0.0


def test_numeric_tolerance_still_applies() -> None:
    assert score("3.14", "3.1416", "numeric", tolerance=0.01) == 1.0
    assert score("3.14", "3.2", "numeric", tolerance=0.01) == 0.0


def test_several_values_in_any_order_and_vietnamese_connectives() -> None:
    assert score("2, 3", "3, 2") == 1.0
    assert score("2, 3", "x = 2 hoặc x = 3") == 1.0 and score("2, 3", "x=2 và x=3") == 1.0
    assert score("2, 3", "2") == 0.0


def test_choice_keys_ignore_case_only() -> None:
    assert score("A", "a") == 1.0 and score("A", "B") == 0.0
