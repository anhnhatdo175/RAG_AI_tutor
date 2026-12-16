"""Offline quantitative benchmark comparing Static RAG (S2) vs Upgraded Adaptive Scaffolding RAG (S3)
on real corpus_v2 with BGE + Cross-Encoder across the 9 curated standard topics.

Measures retrieval-only properties (no LLM calls, zero API cost):
  - family diversity and same-slug clone rate
  - scaffolding difficulty alignment |d_ex - d_target(m, d_item)| for weak/mid/strong learners
  - difficulty overshoot rate (examples much harder than the problem the learner is stuck on)
  - BGE semantic similarity preservation
  - mastery sensitivity (weak vs strong learner on the same hard problem)
  - Vietnamese student-message concept sensitivity across all 9 topics
  - p50 / p95 retrieval latency

    python -m lmsrag.retrieval.eval_step_aware --out reports/tables/plan_b_retrieval_benchmark.csv
"""
from __future__ import annotations

import argparse
import csv
import os
import statistics
from pathlib import Path

import numpy as np

from lmsrag.corpus.plan_b_pool import STANDARD, STANDARD_SKILLS, eligible_items
from lmsrag.retrieval import step_aware
from lmsrag.service.models_v2 import V2Pipeline, scaffolding_target

# Two contrasting Vietnamese learner messages per skill (different steps/misconceptions, no regex required).
SKILL_MESSAGES: dict[str, tuple[str, str]] = {
    "Counting-Methods": (
        "Em nghĩ bài này đổi thứ tự sắp xếp là ra cách mới nên em tính hoán vị.",
        "Em không phân biệt được chọn nhóm tổ hợp hay tính xác suất.",
    ),
    "Division-Fractions": (
        "Em đảo số bị chia rồi nhân thẳng hai phân số.",
        "Trong bài toán lời văn này em không biết lấy tổng cộng chia hay nhân.",
    ),
    "Equivalent-Fractions": (
        "Em chỉ nhân mẫu số và cộng thêm vào tử số.",
        "Em muốn rút gọn phân số về tối giản bằng tích chéo.",
    ),
    "Mean": (
        "Em cộng tất cả rồi chia đều để tính trung bình nhưng không biết tổng.",
        "Bài toán lời văn có nhiều hơn và ít hơn nên em chưa biết tìm phần còn lại.",
    ),
    "Order-of-Operations-All": (
        "Em tính từ trái sang phải, cộng trước rồi mới tính ngoặc.",
        "Em gặp số âm với lũy thừa nên không biết đổi dấu thế nào.",
    ),
    "Percent-Of": (
        "Em chưa biết đổi phần trăm sang thập phân để tính thuế và giảm giá.",
        "Trong bài toán lời văn này em lấy tổng cộng nhân trực tiếp với số phần trăm.",
    ),
    "Probability-of-a-Single-Event": (
        "Em chọn ngẫu nhiên quả bóng nhưng không biết tính tổ hợp chọn nhóm.",
        "Em không rõ xác suất của biến cố trên tổng số khả năng.",
    ),
    "Probability-of-Two-Distinct-Events": (
        "Em tung đồng xu và xúc xắc, hai biến cố độc lập có cộng xác suất không?",
        "Bài lấy ngẫu nhiên không hoàn lại liên tiếp thì mẫu số có giảm không?",
    ),
    "Proportion": (
        "Em thấy tỉ số hai đại lượng nhưng em cộng thêm thay vì nhân theo tỉ lệ.",
        "Bài toán lời văn cho tổng cộng hai phần theo tỉ lệ thì em chia mấy phần?",
    ),
}

MASTERIES = (0.25, 0.55, 0.85)


def select_eval_items(pipeline: V2Pipeline, max_per_skill: int = 4) -> list[dict]:
    """Deterministic stratified sample of eligible standard-catalog items across difficulty levels."""
    allowed = eligible_items(STANDARD)
    by_skill: dict[str, list[dict]] = {}
    for item in pipeline.content.bank:
        if (item["skill_tag"], item["item_id"]) in allowed:
            by_skill.setdefault(item["skill_tag"], []).append(item)
    picked: list[dict] = []
    for skill in STANDARD_SKILLS:
        items = sorted(by_skill.get(skill, []), key=lambda x: (float(x["difficulty"]), x["item_id"]))
        if not items:
            continue
        if len(items) <= max_per_skill:
            picked.extend(items)
        else:
            # Evenly spaced across difficulty quantiles (from easiest to hardest).
            idxs = [round(i * (len(items) - 1) / (max_per_skill - 1)) for i in range(max_per_skill)]
            for idx in dict.fromkeys(idxs):
                picked.append(items[idx])
    return picked


def evaluate(pipeline: V2Pipeline, *, max_per_skill: int = 4) -> tuple[list[dict], dict[str, dict]]:
    items = select_eval_items(pipeline, max_per_skill=max_per_skill)
    retriever = pipeline.retriever
    row_by_cid = {str(cid): i for i, cid in enumerate(retriever._ids)}
    per_row: list[dict] = []

    for mode, adaptive in (("S2_static", False), ("S3_adaptive", True)):
        for item in items:
            skill = item["skill_tag"]
            msg_a, msg_b = SKILL_MESSAGES[skill]
            # Reference query vector for neutral semantic-similarity measurement (problem itself).
            ref_q = f"{skill.replace('-', ' ')}. {item['statement']}"
            ref_vec = np.asarray(retriever.encoder.encode_queries([ref_q]), dtype="float32")[0]
            top_by_mastery: dict[float, list[str]] = {}
            for mastery in MASTERIES:
                cue = step_aware.classify(skill, msg_a)
                docs, trace = step_aware.context(
                    pipeline,
                    item,
                    mastery,
                    step=1,
                    cue=cue,
                    adaptive=adaptive,
                    student_message=msg_a,
                )
                ex_ids = [e["chunk_id"] for e in trace["examples"]]
                top_by_mastery[mastery] = ex_ids
                ex_metas = [pipeline.content.meta_by_chunk[cid] for cid in ex_ids]
                sims = [float(retriever.vectors[row_by_cid[cid]] @ ref_vec) for cid in ex_ids]
                diffs = [float(m["difficulty"]) for m in ex_metas]
                target = scaffolding_target(mastery, float(item["difficulty"]))
                slugs = [m.get("khan_slug") for m in ex_metas if m.get("khan_slug")]
                has_clone = len(slugs) != len(set(slugs))
                unique_fams = len({m.get("khan_slug") or m["doc_id"] for m in ex_metas})
                overshoot = sum(d > float(item["difficulty"]) + 0.15 for d in diffs) / len(diffs) if diffs else 0.0
                scaff_err = sum(abs(d - target) for d in diffs) / len(diffs) if diffs else float("nan")
                per_row.append({
                    "mode": mode,
                    "skill_tag": skill,
                    "item_id": item["item_id"],
                    "item_difficulty": round(float(item["difficulty"]), 4),
                    "mastery": mastery,
                    "target_difficulty": round(target, 4),
                    "n_examples": len(ex_ids),
                    "unique_families": unique_fams,
                    "diversity_ratio": round(unique_fams / len(ex_ids), 4) if ex_ids else 1.0,
                    "has_slug_clone": int(has_clone),
                    "mean_example_difficulty": round(sum(diffs) / len(diffs), 4) if diffs else "",
                    "scaff_abs_err": round(scaff_err, 4) if diffs else "",
                    "overshoot_rate": round(overshoot, 4),
                    "mean_bge_sim": round(sum(sims) / len(sims), 4) if sims else "",
                    "latency_ms": round(float(trace["retrieval_ms"]), 2),
                })

            # Message sensitivity (msg_a vs msg_b at mastery=0.45) and mastery sensitivity (0.25 vs 0.85).
            cue_a = step_aware.classify(skill, msg_a)
            cue_b = step_aware.classify(skill, msg_b)
            _, tr_a = step_aware.context(pipeline, item, 0.45, 1, cue_a, adaptive=adaptive, student_message=msg_a)
            _, tr_b = step_aware.context(pipeline, item, 0.45, 1, cue_b, adaptive=adaptive, student_message=msg_b)
            ids_a = [e["chunk_id"] for e in tr_a["examples"]]
            ids_b = [e["chunk_id"] for e in tr_b["examples"]]
            per_row[-1]["msg_changed"] = int(ids_a != ids_b)
            per_row[-1]["mastery_changed"] = int(top_by_mastery[0.25] != top_by_mastery[0.85])

    summary: dict[str, dict] = {}
    for mode in ("S2_static", "S3_adaptive"):
        rows = [r for r in per_row if r["mode"] == mode]
        non_empty = [r for r in rows if r["n_examples"] > 0]
        hard_weak = [r for r in non_empty if r["item_difficulty"] >= 0.55 and r["mastery"] == 0.25]
        hard_strong = [r for r in non_empty if r["item_difficulty"] >= 0.55 and r["mastery"] == 0.85]
        lats = sorted(r["latency_ms"] for r in rows)
        msg_flags = [r["msg_changed"] for r in rows if "msg_changed" in r]
        mas_flags = [r["mastery_changed"] for r in rows if "mastery_changed" in r]
        summary[mode] = {
            "queries": len(rows),
            "coverage": round(len(non_empty) / len(rows), 4) if rows else 0.0,
            "mean_examples": round(statistics.mean(r["n_examples"] for r in rows), 2),
            "diversity_ratio": round(statistics.mean(r["diversity_ratio"] for r in non_empty), 4),
            "slug_clone_rate": round(statistics.mean(r["has_slug_clone"] for r in non_empty), 4),
            "scaff_abs_err": round(statistics.mean(r["scaff_abs_err"] for r in non_empty), 4),
            "scaff_err_hard_weak": round(statistics.mean(r["scaff_abs_err"] for r in hard_weak), 4) if hard_weak else None,
            "mean_d_hard_weak": round(statistics.mean(r["mean_example_difficulty"] for r in hard_weak), 4) if hard_weak else None,
            "mean_d_hard_strong": round(statistics.mean(r["mean_example_difficulty"] for r in hard_strong), 4) if hard_strong else None,
            "overshoot_rate": round(statistics.mean(r["overshoot_rate"] for r in non_empty), 4),
            "mean_bge_sim": round(statistics.mean(r["mean_bge_sim"] for r in non_empty), 4),
            "msg_sensitivity": round(statistics.mean(msg_flags), 4) if msg_flags else 0.0,
            "mastery_sensitivity": round(statistics.mean(mas_flags), 4) if mas_flags else 0.0,
            "p50_ms": round(lats[len(lats) // 2], 1),
            "p95_ms": round(lats[int(0.95 * (len(lats) - 1))], 1),
        }
    return per_row, summary


def main():
    os.environ.setdefault("USE_TF", "0")
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-per-skill", type=int, default=4)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    pipeline = V2Pipeline.from_artifacts(state_store=None)
    rows, summary = evaluate(pipeline, max_per_skill=args.max_per_skill)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        fields = list(dict.fromkeys(k for r in rows for k in r.keys()))
        with args.out.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    print(f"\nEvaluated {len(rows) // 2} queries per mode across {len(STANDARD_SKILLS)} standard topics:")
    header = f"{'Metric':24s} {'S2_static':>12s} {'S3_adaptive':>12s}"
    print(header)
    print("-" * len(header))
    for key in summary["S2_static"]:
        v2 = summary["S2_static"][key]
        v3 = summary["S3_adaptive"][key]
        print(f"{key:24s} {str(v2):>12s} {str(v3):>12s}")


if __name__ == "__main__":
    main()
