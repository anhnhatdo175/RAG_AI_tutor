"""The /tutor and S0-S3 reply prompt: one question, no rule, no new number, compare with an example."""
import json

from lmsrag.layer5_generation.socratic import build_reply_prompt, build_tutor_prompt, socratic_style_issues

PROBLEM = "Evaluate the following expression.\n$3 + 8 \\times 6$"
STUDENT = "Em tính từ trái sang phải, lấy 3 cộng 8."
EXAMPLE = "Problem: 2 + 5 * 4. Step 1: 5 * 4 = 20. Step 2: 2 + 20 = 22."


def issues(message, examples=()):
    return socratic_style_issues(message, problem=PROBLEM, student_message=STUDENT, example_texts=examples)


def test_first_pilot_reply_is_rejected_for_every_reason():
    found = issues("Bạn cần tuân theo thứ tự: nhân trước, cộng sau. Hãy tính 8 × 6 trước.")
    assert any("question mark" in i for i in found) and any("rule" in i for i in found)
    assert any("not given" in i for i in issues("Em đã tính 8 × 6 = 48 chưa?"))
    assert any("rule" in i for i in issues("Em có nhớ phép chia là nhân với nghịch đảo không?"))
    assert any("more than one" in i for i in issues("Em làm gì? Vì sao?"))
    assert any("sentence" in i for i in issues("Trong ví dụ, người ta nhân trước. Em thấy sao?", [EXAMPLE]))
    assert any("document id" in i for i in issues("Trong ví dụ example/x, người giải làm gì?", [EXAMPLE]))
    assert any("few-shot" in i for i in issues("Trong ví dụ 6 ÷ 1/2, người giải làm gì?", [EXAMPLE]))
    assert any("rule" in i for i in issues("Em sẽ biến đổi phép chia thành phép nhân thế nào?"))


def test_socratic_questions_pass():
    assert issues("Ngoài phép cộng, biểu thức này còn phép tính nào, và em dựa vào đâu để chọn làm phép cộng trước?") == []
    assert issues("Trong ví dụ 2 + 5 × 4, người giải làm phép tính nào đầu tiên, và cách đó khác gì với cách em vừa làm?",
                  [EXAMPLE]) == []
    # an example in the context must be used
    assert any("example" in i for i in issues("Em dựa vào đâu để chọn làm phép cộng trước?", [EXAMPLE]))
    # the student's own words may be echoed
    assert socratic_style_issues("Vì sao em cộng trước?", problem=PROBLEM, student_message="Em cộng trước") == []


def test_conditions_share_instructions_and_private_docs_stay_private():
    solution = {"doc_id": "private_solution/x#w", "text": "3 + 48 = 51"}
    example = {"doc_id": "example/y#w", "text": EXAMPLE}
    task = {"prompt": PROBLEM, "skill_tag": "Order-of-Operations-All", "hints": ["Multiply first"]}
    prompts = [build_tutor_prompt(task, key, [], STUDENT, docs)
               for key, docs in [(None, []), ("51", [solution]), ("51", [solution, example])]]
    assert len({p.split("CONTEXT_JSON:")[0] for p in prompts}) == 1
    context = json.loads(prompts[2].split("CONTEXT_JSON:\n")[1])
    assert context["private_reference"] == [solution]
    assert context["comparison_examples"] == [{"name": "ví dụ 1", "text": EXAMPLE}]
    assert "hints" not in context["task"]
    assert build_reply_prompt(task, "51", [], STUDENT, [solution], judge_step=True) == prompts[1].replace(
        '"language": "vi"', '"language": "en"')
    repaired = build_tutor_prompt(task, None, [], STUDENT, [], repair=["more than one question"])
    assert "rejected for: more than one question" in repaired


def test_a_correct_step_is_confirmed_and_moved_on():
    right = "Em tính 8 nhân 6 được 48 rồi."
    check = lambda m, **kw: socratic_style_issues(m, problem=PROBLEM, student_message=right, **kw)
    assert check("Đúng rồi, với 48 vừa tìm được em làm tiếp thế nào?", step_correct=True) == []
    assert check("Đúng rồi, với 48 vừa tìm được em làm tiếp thế nào?", step_correct=True,
                 example_texts=[EXAMPLE]) == []          # no example needed after a right step
    assert any("justify" in i for i in check("Đúng rồi, vì sao em nhân trước?", step_correct=True))
    assert any("confirm" in i for i in check("Em làm tiếp thế nào?", step_correct=True))
    assert any("example" in i for i in check("Đúng rồi, trong ví dụ 1 người giải làm gì tiếp?",
                                             step_correct=True, example_texts=[EXAMPLE]))
    assert any("right" in i for i in issues("Đúng rồi, em làm tiếp thế nào?") +
               socratic_style_issues("Đúng rồi, em làm tiếp thế nào?", problem=PROBLEM, student_message=STUDENT,
                                     step_correct=False))


def test_letters_of_the_task_only():
    problem = "What number could replace $p$ below?\n$\\dfrac{2}{3} = \\dfrac{p}{6}$"
    ok = socratic_style_issues("Chính xác, em sẽ tìm p thế nào?", problem=problem,
                               student_message="Em lấy 6 chia 3 được 2.", step_correct=True)
    bad = socratic_style_issues("Chính xác, em sẽ tìm a thế nào?", problem=problem,
                                student_message="Em lấy 6 chia 3 được 2.", step_correct=True)
    assert ok == [] and any("letter" in i for i in bad)


def test_prompt_tells_a_right_step_from_a_wrong_one():
    text = build_tutor_prompt({"prompt": PROBLEM}, None, [], STUDENT, [])
    assert "If step_correct is true: confirm it briefly" in text and "never introduce another letter" in text
