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
