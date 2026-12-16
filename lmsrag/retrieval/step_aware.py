"""Step-aware adaptive context for bank Socratic tutoring.

Raw Khan steps and solutions stay private (for judging only). Comparison examples are retrieved
from OTHER exercise families, adapted to the learner's mastery and current step/concept cues,
diversified across Khan slugs, and cleaned of display-only LaTeX noise.
"""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path
import re
import time

from lmsrag.service.models_v2 import scaffolding_target


@lru_cache(maxsize=1)
def rules():
    path = Path(__file__).resolve().parents[1] / "data/plan_b/misconceptions.csv"
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def classify(skill, message):
    # Treat a pattern as a cue to ask a question, never a confirmed diagnosis.
    matches = [r for r in rules() if r["skill_tag"] == skill and re.search(r["pattern"], message, re.I)]
    return matches[0] if len(matches) == 1 else None


# Bilingual Vietnamese/symbol -> English math concept mapper for English BGE + Cross-Encoder queries.
# Works across all skills without hardcoding per-skill regexes.
_CONCEPT_MAP: tuple[tuple[str, str], ...] = (
    (r"ngoặc|\(|\)", "parentheses grouping"),
    (r"nhân trước|cộng trước|trừ trước|trái sang phải|thứ tự|ưu tiên", "order of operations"),
    (r"mũ|lũy thừa|bình phương|lập phương|\^", "exponent power"),
    (r"căn|\\sqrt", "square root radical"),
    (r"số âm|dấu âm|dấu trừ|đổi dấu|\bâm\b", "negative integer sign"),
    (r"nghịch đảo|đảo ngược|\bđảo\b|lật ngược", "reciprocal invert fraction"),
    (r"phân số|tử số|mẫu số|\btử\b|\bmẫu\b|\\d?frac", "fraction numerator denominator"),
    (r"quy đồng|mẫu chung", "common denominator"),
    (r"rút gọn|tối giản", "simplify reduce lowest terms"),
    (r"số bị chia|số chia|phép chia|\bchia\b|\\div", "divide division quotient"),
    (r"phép nhân|\bnhân\b|\\times", "multiply product"),
    (r"phần trăm|giảm giá|thuế|lãi|%", "percent percentage discount tax"),
    (r"thập phân", "decimal"),
    (r"tỉ lệ|tỉ số|tích chéo|nhân chéo|gấp .* lần", "ratio proportion equivalent"),
    (r"hoán vị|sắp xếp|xếp hàng|thứ tự chữ", "permutation arrange order"),
    (r"tổ hợp|chọn nhóm|chọn ra|bắt tay|không kể thứ tự", "combination choose group"),
    (r"xác suất|đồng xu|xúc xắc|ngẫu nhiên|biến cố|quả bóng|viên bi", "probability random event"),
    (r"độc lập|không hoàn lại|có hoàn lại|liên tiếp|lần lượt", "independent dependent probability"),
    (r"trung bình|chia đều", "mean average"),
    (r"phương trình|chuyển vế|giải x|tìm ẩn", "solve linear equation variable"),
    (r"mỗi người|tổng cộng|còn lại|nhiều hơn|ít hơn|đơn giá|vận tốc", "word problem"),
)
_COMPILED_CONCEPTS = tuple((re.compile(pat, re.I), terms) for pat, terms in _CONCEPT_MAP)

# Display-only Khan LaTeX macros that bloat prompts without adding mathematical meaning.
_COLOR_MACRO = re.compile(r"\\(?:blue|red|green|purple|pink|orange|gray|teal|maroon|gold|large|Large|LARGE|normalsize)\s*\{")
_NOOP_MACRO = re.compile(r"\\(?:hphantom\{[^{}]*\}|qquad|quad|text\{\s*\})")


def extract_concepts(student_message: str) -> list[str]:
    """Map Vietnamese/symbolic cues from a learner's message to English math terms."""
    text = (student_message or "").strip()
    if not text:
        return []
    found: list[str] = []
    seen: set[str] = set()
    for pattern, terms in _COMPILED_CONCEPTS:
        if pattern.search(text) and terms not in seen:
            found.append(terms)
            seen.add(terms)
    return found


def build_support_query(
    skill: str,
    student_message: str = "",
    cue: dict | None = None,
    step_index: int = 1,
) -> str:
    """English retrieval query fragment built from misconception cues and universal math concepts."""
    parts: list[str] = []
    if cue and cue.get("query"):
        parts.append(str(cue["query"]).strip())
    concepts = extract_concepts(student_message)
    if concepts:
        parts.append(" ".join(concepts))
    if not parts and step_index > 1:
        parts.append(f"step {int(step_index)}")
    # Deduplicate words while keeping order so BGE/CE see a crisp, compact English phrase.
    tokens: list[str] = []
    seen: set[str] = set()
    for word in " ".join(parts).split():
        key = word.lower()
        if key not in seen:
            tokens.append(word)
            seen.add(key)
    return " ".join(tokens)


def clean_example_text(text: str) -> str:
    """Strip display-only Khan colour/size LaTeX macros while keeping the math intact."""
    if not text:
        return ""
    out = _NOOP_MACRO.sub(" ", str(text))
    # Unwrap \color{...} and \large{...} macros cleanly (handling nested braces).
    while True:
        match = _COLOR_MACRO.search(out)
        if not match:
            break
        start = match.end()
        depth, pos = 1, start
        while pos < len(out) and depth > 0:
            if out[pos] == "{":
                depth += 1
            elif out[pos] == "}":
                depth -= 1
            pos += 1
        if depth != 0:
            break
        out = out[:match.start()] + out[start:pos - 1] + out[pos:]
    lines = [" ".join(line.split()) for line in out.splitlines()]
    return "\n".join(line for line in lines if line)


QUESTIONS = {
    "Division-Fractions": [
        "Em hãy chỉ ra số bị chia và số chia trong đề.",
        "Với một phép chia dễ hơn như 6 chia 1/2, em sẽ tìm kết quả thế nào?",
        "Em thử kiểm tra bằng cách nhân kết quả dự kiến với số chia nhé?",
    ],
    "Equivalent-Fractions": [
        "Hai tử số hay hai mẫu số đã biết? Em thử so sánh chúng.",
        "Từ phân số đầu sang phân số mới, tử số và mẫu số đã thay đổi thế nào?",
        "Làm sao em kiểm tra được hai phân số này có biểu diễn cùng một lượng không?",
    ],
    "Order-of-Operations-All": [
        "Biểu thức này có những phép tính nào, và em định làm phép nào trước?",
        "Em làm phép đó trước dựa vào đâu?",
        "Em kiểm tra lại các dấu và thứ tự các phép tính còn lại thế nào?",
    ],
    "Counting-Methods": [
        "Trong bài này, việc đổi vị trí các đối tượng đã chọn có tạo ra cách mới không?",
        "Với mỗi vị trí hoặc lựa chọn đầu tiên, em có bao nhiêu khả năng?",
        "Nếu mỗi nhóm bị đếm lặp nhiều lần, em cần xử lý sự lặp đó thế nào?",
    ],
    "Probability-of-a-Single-Event": [
        "Tổng số kết quả có thể xảy ra trong bài là bao nhiêu?",
        "Có bao nhiêu kết quả thuận lợi cho biến cố đề bài hỏi?",
        "Tỉ số giữa số kết quả thuận lợi và tổng số kết quả có nằm giữa 0 và 1 không?",
    ],
    "Probability-of-Two-Distinct-Events": [
        "Kết quả của sự kiện thứ nhất có làm thay đổi số khả năng ở sự kiện thứ hai không?",
        "Xác suất của từng sự kiện riêng lẻ là bao nhiêu?",
        "Làm sao để kiểm tra xác suất kết hợp nhỏ hơn hay lớn hơn xác suất từng sự kiện?",
    ],
    "Mean": [
        "Trong bài này có tất cả bao nhiêu giá trị cần tính chung?",
        "Em đã biết tổng các giá trị hay đang cần tìm một giá trị còn thiếu từ trung bình?",
        "Nếu lấy giá trị trung bình nhân với số phần tử thì em thu được đại lượng nào?",
    ],
    "Percent-Of": [
        "Trong bài này, phần trăm đó được tính trên đại lượng gốc nào?",
        "Em định biểu diễn số phần trăm này sang phân số hay số thập phân như thế nào?",
        "Ước lượng nhanh xem kết quả của em lớn hơn hay nhỏ hơn đại lượng gốc?",
    ],
    "Proportion": [
        "Hai đại lượng trong tỉ số ban đầu tương ứng với những số nào ở đề bài?",
        "Tỉ lệ giữa hai đại lượng thay đổi theo phép nhân hay phép cộng?",
        "Em kiểm tra lại tỉ số của kết quả vừa tìm được có khớp với đề bài không?",
    ],
}


def safe_questions(skill):
    return QUESTIONS.get(skill, ["Em hãy viết lại bước vừa làm và cho biết em đang vướng ở đâu?"])


def source_steps(content, doc_id):
    rows = [content.meta[i] for i in content.chunk_ids_by_doc.get(doc_id, [])]
    hints = {}
    for r in rows:
        match = re.search(r"#h(\d+)(?:\.(\d+))?$", r["chunk_id"])
        if match and r["content_type"] == "hint_step":
            hints.setdefault(int(match[1]), []).append((int(match[2] or 0), r))
    return sorted((n, [r for _, r in sorted(group)]) for n, group in hints.items())


def excluded_docs(content, item):
    doc_id = item["doc_id"]
    rows = [content.meta[i] for i in content.chunk_ids_by_doc.get(doc_id, [])]
    slug = next((r.get("khan_slug") for r in rows if r.get("khan_slug")), None)
    # Same Khan exercise family can have many near-identical numerical variants.
    return {doc_id} | (content.family_docs.get(slug, set()) if slug else set())


def context(
    pipeline,
    item,
    mastery,
    step,
    cue=None,
    previous=None,
    *,
    adaptive=True,
    student_message: str = "",
):
    started = time.perf_counter()
    content = pipeline.content
    doc = item["doc_id"]
    skill = item["skill_tag"]
    previous = previous or {}
    error = cue["code"] if cue else "unknown"
    concepts = extract_concepts(student_message) if adaptive else []
    support = build_support_query(skill, student_message, cue, step) if adaptive else ""
    item_diff = float(item.get("difficulty", 0.5))
    target_diff = round(scaffolding_target(float(mastery), item_diff), 4)
    key = [item["item_id"], skill, float(mastery), step, error, support, adaptive]
    reuse = previous.get("context_key") == key and bool(previous.get("examples"))
    examples = previous["examples"] if reuse else []
    private = [content.meta[i] for i in content.chunk_ids_by_doc.get(doc, [])
               if content.meta[i]["content_type"] == "worked_example"]
    steps = source_steps(content, doc)
    current = steps[step - 1][1] if 0 < step <= len(steps) else []
    status = "cache" if reuse else "retrieved"
    if not reuse:
        try:
            hits = pipeline.retriever.retrieve(
                skill,
                mastery,
                int(item["difficulty_level"]),
                exclude_doc_ids=excluded_docs(content, item),
                k=3,
                support_query=support,
                problem=item["statement"],
                adaptive=adaptive,
                item_difficulty=item_diff,
            )
            examples = [{"chunk_id": cid, "rank": n, "score": float(score)}
                        for n, (cid, score) in enumerate(hits, 1)]
            if not examples:
                status = "empty"
        except (OSError, RuntimeError, ValueError):
            status = "unavailable"
    docs = [{"doc_id": "private_solution/" + r["chunk_id"], "text": r["text"]} for r in private]
    docs += [{"doc_id": "private_step/" + r["chunk_id"], "text": r["text"]} for r in current]
    example_metas = [content.meta_by_chunk[hit["chunk_id"]] for hit in examples if hit["chunk_id"] in content.meta_by_chunk]
    docs += [{"doc_id": "example/" + meta["chunk_id"], "text": clean_example_text(meta["text"])}
             for meta in example_metas]
    families = [meta.get("khan_slug") or meta.get("source") for meta in example_metas]
    avg_diff = (round(sum(float(m.get("difficulty", 0.5)) for m in example_metas) / len(example_metas), 4)
                if example_metas else None)
    return docs, {
        "context_key": key,
        "examples": examples,
        "step_index": step,
        "error_code": error,
        "concepts": concepts,
        "support_query": support,
        "target_difficulty": target_diff,
        "avg_example_difficulty": avg_diff,
        "families": families,
        "chunk_ids": [d["doc_id"].split("/", 1)[1] for d in docs],
        "retrieval": status,
        "mastery": float(mastery),
        "retrieval_ms": (time.perf_counter() - started) * 1000,
    }
