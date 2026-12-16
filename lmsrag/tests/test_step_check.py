"""The check of a Socratic step by putting the answer key into the learner's equations (Tầng 6, step_check)."""
from __future__ import annotations

import pytest

from lmsrag.layer6_feedback.step_check import StepCheck, check_step, inspect_step, task_unknowns

# The demo task of 12/12/2026 (TOAN-DEMO, Socratic), key 7/4.
EQUATION = "Giải phương trình sau:\n$\\qquad\n\\dfrac{5x}{2} - \\left(3 - \\dfrac{3x}{2}\\right) = 4\n$\n$x = $"
WORD = ("Mira charges a flat rate of $15 per tutoring session plus $6 per minute. The total amount paid is $75. "
        "How many minutes did the session last?")


# The LLM called the first two wrong 5 times out of 5: they skip the step it asked about (distributing the minus).
@pytest.mark.parametrize("message", [
    "4x - 3 = 4", "8x = 14", "4x = 7", "5x/2 - 3 + 3x/2 = 4", "Nhân hai vế với 2: 5x - 6 + 3x = 8",
    "-(3 - 3x/2) = -3 + 3x/2", r"$\dfrac{5x}{2} - 3 + \dfrac{3x}{2} = 4$", "2,5x + 1,5x - 3 = 4",
    "ta có 4x = 7 đúng không?", "4x = 7, x > 1",
])
def test_a_right_step_is_right_whatever_the_steps_it_skips(message: str) -> None:
    assert check_step(message, "7/4", EQUATION) is True


@pytest.mark.parametrize("message", [
    "4x = 1", "4x + 3 = 4", "x - 3 = 4", "5x/2 + 3x/2 = 8x",
    "4x - 3 = 4 nên 4x = 1",  # a right step, then a wrong one: wrong
])
def test_a_wrong_step_in_the_unknown_is_wrong(message: str) -> None:
    assert check_step(message, "7/4", EQUATION) is False


def test_a_wrong_message_says_where_it_goes_wrong() -> None:
    """The tutor blamed distributing the minus, which the learner had done right; the move to 4x = 1 was wrong."""
    assert inspect_step("4x - 3 = 4 nên 4x = 1", "7/4", EQUATION) == StepCheck(False, ("4x - 3 = 4",), "4x = 1")
    assert inspect_step("5x/2 - 3 + 3x/2 = 4, 4x - 3 = 4, 4x = 1, x = 1/4", "7/4", EQUATION) == StepCheck(
        False, ("5x/2 - 3 + 3x/2 = 4", "4x - 3 = 4"), "4x = 1")
    assert inspect_step("4x = 1", "7/4", EQUATION) == StepCheck(False, (), "4x = 1")
    assert inspect_step("4x = 7", "7/4", EQUATION) == StepCheck(True)
    assert inspect_step("mình không biết", "7/4", EQUATION) == StepCheck(None)


@pytest.mark.parametrize("message", ["mình không biết", "có phải nhân 2 không?", "x + y = 3", "y = 2", ""])
def test_a_message_without_an_equation_in_the_unknown_is_left_to_the_llm(message: str) -> None:
    assert check_step(message, "7/4", EQUATION) is None


def test_a_word_problem_checks_arithmetic_and_the_learners_own_unknown() -> None:
    assert task_unknowns(WORD, "10") == set()
    assert check_step("15 + 6t = 75", "10", WORD) is True
    assert check_step("6 * 10 = 50", "10", WORD) is False      # false arithmetic is an error anywhere
    assert check_step("6 · 10 = 60", "10", WORD) is None       # true, but is it the step? the LLM says
    assert check_step("22/7 = 3.14", "10", WORD) is None       # a rounded value is not an error
    # T is the total, not the unknown the key answers: false at the key, but not a verdict
    assert check_step("T = 15 + 6·10", "10", WORD) is None


def test_keys_that_are_not_one_real_number_are_not_checked() -> None:
    assert check_step("(4 - 2i)(3 + i) = 12 + 4i - 6i - 2i^2", "14 - 2i", "$(4 - 2i) \\cdot (3 + i)$") is None
    assert check_step("i^2 = -1", "2", "$(1 + i)(1 - i)$") is None  # i is the imaginary unit, not an unknown
    assert check_step("x = 1", "1, 3/2", "$2x^2 - 5x + 3 = 0$") is None
    assert check_step("4x = 7", "", EQUATION) is None


def test_the_key_answers_a_letter_only_when_the_tasks_own_equation_says_so() -> None:
    assert task_unknowns(EQUATION, "7/4") == {"x"}
    assert task_unknowns("Giải phương trình $3y + 2 = 11$.", "3") == {"y"}
    assert task_unknowns("Giải phương trình $3y + 2 = 11$.", "4") == set()   # the key does not solve it
    assert task_unknowns("Rút gọn $2(x + 1) = 2x + 2$.", "5") == set()         # an identity: any value
    assert task_unknowns("A box holds 12 pens. How many pens are in 3 boxes?", "36") == set()


# Held out (12/12/2026): Khan's worked solutions, not seen while writing the check. The key is BC = 42, the working
# solves for x = 8: x is in the task's maths but the key is not its value, so a step in x is not judged against 42.
SEGMENT = r"If: $\qquad AB = 7x + 6$ , $\qquad AC = 104$ , and $\qquad BC = 5x + 2$ , Find $BC$ ."


@pytest.mark.parametrize("message", [r"$\qquad \blue{7x + 6} + \green{5x + 2} = \purple{104}$", "12x + 8 = 104",
                                     "12x = 96", "x = 8"])
def test_a_step_in_a_letter_the_key_does_not_answer_is_left_to_the_llm(message: str) -> None:
    assert check_step(message, "42", SEGMENT) is None


# Held out: Khan's extraneous_solutions lists its choices as equations; "$x = -7$" (the extraneous root, the key) is a
# choice, not the task's equation, so it does not make x the unknown the key solves.
EXTRANEOUS = ("What is the extraneous solution to this equation?\n$\\dfrac{x^2 - 5}{x + 7}\n= \\dfrac{2x + 58}{x + 7}$\n"
              "$x = -7$\n$x = 7$\nNo extraneous solutions")
ROOTS = r"Giải phương trình $\sqrt{x + 7} = x - 5$."   # squared: (x - 2)(x - 9) = 0, and only 9 solves it


def test_an_answer_slot_or_a_choice_is_not_the_tasks_equation() -> None:
    assert task_unknowns(EXTRANEOUS, "$x = -7$") == set()
    assert check_step("x = 9", "$x = -7$", EXTRANEOUS) is None
    assert task_unknowns("Solve for $x$ :\n$8x = 7$\n$x =$", "$x =$ 0.875") == {"x"}   # the key as the bank writes it


def test_the_roots_found_are_alternatives() -> None:
    assert task_unknowns(ROOTS, "9") == {"x"}
    assert check_step("x + 7 = x^2 - 10x + 25", "9", ROOTS) is True
    assert check_step("(x - 2)(x - 9) = 0 nên x = 2, x = 9", "9", ROOTS) is True
    assert inspect_step("(x - 2)(x - 9) = 0 nên x = 2, x = 8", "9", ROOTS) == StepCheck(
        False, right=("(x - 2)(x - 9) = 0",), wrong="x = 2")


def test_styling_division_by_a_fraction_and_chains_over_lines_are_read() -> None:
    assert check_step(r"$3 \div \dfrac{1}{7} = 21$", "21", r"$\large{3 \div \dfrac{1}{7} = {?}}$") is None  # true
    assert check_step(r"$3 \div \dfrac{1}{7} = 22$", "21", r"$\large{3 \div \dfrac{1}{7} = {?}}$") is False
    assert check_step("x = \\dfrac{18}{3}\n= 7", "6", "Solve $3x = 18$.") is False  # the second line continues
    assert check_step(r"$\blue{4}x = \color{green}{7}$", "7/4", EQUATION) is True


def test_pieces_of_maths_on_one_line_and_tex_arrows_are_separate_steps() -> None:
    one_line = "Giải phương trình $2x + 3 = 7$ $x = $"
    assert task_unknowns(one_line, "2") == {"x"}
    assert inspect_step(r"$2x + 3 = 7$ $\Rightarrow$ $2x = 5$", "2", one_line) == StepCheck(
        False, right=("2x + 3 = 7",), wrong="2x = 5")
    assert check_step(r"\(2x = 4\) \(x = 2\)", "2", one_line) is True
    assert check_step(r"$2x + 3 = 7 \implies 2x = 4 \to x = 2$", "2", one_line) is True


def test_percent_and_x_multiplication_in_word_problems() -> None:
    assert check_step("40% * 400 = 180", "160", "Find 40% of 400.") is False
    assert check_step("40% * 400 = 160", "160", "Find 40% of 400.") is None
    assert check_step("12,5% * 80 = 12", "10", "Find 12.5% of 80.") is False
    assert check_step("20 x 5 = 120", "100", WORD) is False
    assert check_step("20 x 5 = 100", "100", WORD) is None
    # When x is the task's unknown, do not rewrite x as multiplication.
    assert check_step("2 x + 3 = 7", "2", "Solve $2x + 3 = 7$.") is True
