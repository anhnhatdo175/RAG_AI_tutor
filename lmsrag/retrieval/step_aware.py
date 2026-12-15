"""Context for a bank conversation. Raw Khan steps are private, including final answers."""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path
import re
import time


@lru_cache(maxsize=1)
def rules():
    path = Path(__file__).resolve().parents[1] / "data/plan_b/misconceptions.csv"
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def classify(skill, message):
    # Treat a pattern as a cue to ask a question, never a confirmed diagnosis.
    matches = [r for r in rules() if r["skill_tag"] == skill and re.search(r["pattern"], message, re.I)]
    return matches[0] if len(matches) == 1 else None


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
}


def safe_questions(skill):
    return QUESTIONS.get(skill, ["Em hãy viết lại bước vừa làm và cho biết em đang vướng ở đâu."])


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


def context(pipeline, item, mastery, step, cue=None, previous=None, *, adaptive=True):
    started = time.perf_counter()
    content = pipeline.content
    doc = item["doc_id"]
    skill = item["skill_tag"]
    previous = previous or {}
    error = cue["code"] if cue else "unknown"
    key = [item["item_id"], skill, float(mastery), step, error, adaptive]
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
                skill, mastery, int(item["difficulty_level"]), exclude_doc_ids=excluded_docs(content, item),
                k=3, support_query=(f"Step {step}. {cue['query'] if cue else ''}" if adaptive else ""),
                problem=item["statement"], adaptive=adaptive,
            )
            examples = [{"chunk_id": cid, "rank": n, "score": float(score)}
                        for n, (cid, score) in enumerate(hits, 1)]
            if not examples:
                status = "empty"
        except (OSError, RuntimeError, ValueError):
            status = "unavailable"
    docs = [{"doc_id": "private_solution/" + r["chunk_id"], "text": r["text"]} for r in private]
    docs += [{"doc_id": "private_step/" + r["chunk_id"], "text": r["text"]} for r in current]
    docs += [{"doc_id": "example/" + hit["chunk_id"], "text": content.meta_by_chunk[hit["chunk_id"]]["text"]}
             for hit in examples if hit["chunk_id"] in content.meta_by_chunk]
    return docs, {"context_key": key, "examples": examples, "step_index": step, "error_code": error,
                  "chunk_ids": [d["doc_id"].split("/", 1)[1] for d in docs], "retrieval": status,
                  "mastery": float(mastery), "retrieval_ms": (time.perf_counter() - started) * 1000}
