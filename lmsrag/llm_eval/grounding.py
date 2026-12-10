"""Claim-level NLI grounding and LLM-judge prompt helpers."""
from __future__ import annotations

import json
import math
import re
from collections.abc import Callable, Sequence
from typing import Any


def split_claims(problem: str, solution: str = "") -> list[str]:
    """Split generated problem and solution text into non-empty sentence claims."""
    claims: list[str] = []
    for text in (problem, solution):
        if not isinstance(text, str):
            raise ValueError("Problem and solution must be strings")
        claims.extend(
            sentence.strip()
            for sentence in re.split(r"(?<=[.!?])\s+|\n+", text.strip())
            if sentence.strip()
        )
    return claims


def _chunk_text(chunk: str | dict[str, Any]) -> str:
    text = chunk if isinstance(chunk, str) else chunk.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Every retrieved chunk must contain non-empty text")
    return text.strip()


def evaluate_nli_grounding(
    claims: Sequence[str],
    chunks: Sequence[str | dict[str, Any]],
    score_entailment: Callable[[Sequence[tuple[str, str]]], Sequence[float]],
    *,
    threshold: float = 0.5,
) -> dict[str, Any]:
    """Score each claim against all retrieved chunks using an injected NLI model."""
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
        raise ValueError("threshold must be in [0, 1]")
    normalized_claims = [claim.strip() for claim in claims]
    if any(not claim for claim in normalized_claims):
        raise ValueError("Claims must be non-empty strings")
    normalized_chunks = [_chunk_text(chunk) for chunk in chunks]
    if not normalized_chunks:
        return {
            "applicable": False,
            "reason": "no_retrieved_chunks",
            "threshold": float(threshold),
            "claims": [
                {"claim": claim, "max_entailment": None, "supported": None}
                for claim in normalized_claims
            ],
            "supported_claims": None,
        }
    if not normalized_claims:
        raise ValueError("At least one claim is required when retrieved chunks are present")

    pairs = [(chunk, claim) for claim in normalized_claims for chunk in normalized_chunks]
    scores = list(score_entailment(pairs))
    if len(scores) != len(pairs):
        raise ValueError(f"NLI scorer returned {len(scores)} scores for {len(pairs)} claim/chunk pairs")
    if any(isinstance(score, bool) or not isinstance(score, (int, float))
           or not math.isfinite(score) or not 0 <= score <= 1 for score in scores):
        raise ValueError("NLI entailment scores must be finite probabilities in [0, 1]")

    results = []
    cursor = 0
    for claim in normalized_claims:
        claim_scores = [float(score) for score in scores[cursor:cursor + len(normalized_chunks)]]
        cursor += len(normalized_chunks)
        maximum = max(claim_scores)
        results.append({
            "claim": claim,
            "max_entailment": maximum,
            "supported": maximum >= threshold,
        })
    supported_count = sum(result["supported"] for result in results)
    return {
        "applicable": True,
        "threshold": float(threshold),
        "claims": results,
        "supported_claims": supported_count,
        "support_rate": supported_count / len(results),
    }


def build_llm_judge_prompt(claim: str, chunks: Sequence[str | dict[str, Any]]) -> str:
    """Create the fixed support-only rubric prompt; the caller supplies the judge model."""
    if not claim.strip():
        raise ValueError("claim must be non-empty")
    sources = [_chunk_text(chunk) for chunk in chunks]
    if not sources:
        raise ValueError("LLM grounding judgment is not applicable without retrieved chunks")
    return (
        "Decide whether the claim is supported by the supplied source text. "
        "Mark supported only when the sources entail the claim; do not use outside knowledge. "
        'Return only JSON: {"supported": true} or {"supported": false}.\n'
        f"Claim:\n{claim.strip()}\n"
        "Sources:\n"
        + "\n\n".join(f"[{index}] {source}" for index, source in enumerate(sources, start=1))
    )


VERDICTS = {"supported": True, "unsupported": False, "no_math": None}
_RUBRICS = {
    # the wording of the H7 per-claim prompt, for all the claims of a task at once
    "entailment": (
        "Decide for every claim whether it is supported by the supplied source text. Mark a claim supported only "
        "when the sources entail it; do not use outside knowledge. Use only \"supported\" or \"unsupported\"."),
    # the rubric the human raters used (P3-04 grounding sheet, rubric v1.2)
    "human_v1.2": (
        "Decide for every claim whether its mathematical content has a basis in the supplied source text. Use only "
        "the sources (several may be combined), never outside knowledge; a claim that is mathematically right but "
        "has no basis in the sources is unsupported.\n"
        "- A formula, definition, rule or method step: supported when the sources state or use it, even in other "
        "words; unsupported when they do not, or when the claim differs from them.\n"
        "- A problem or question with new numbers: supported when the sources contain a problem of the same type "
        "whose method of solution applies to it unchanged (other numbers are fine); unsupported when the sources "
        "have no such problem type, or it needs a concept or knowledge the sources do not have.\n"
        "- A claim of a specific result (\"So x = 3\"): supported only when the sources give that result for the "
        "same data.\n"
        "- A mathematically wrong claim: always unsupported.\n"
        "- An instruction on how to write the answer (\"Express your answer as an ordered pair\", \"Round to 2 "
        "decimal places\"): supported when the sources give that instruction or have an answer written that way.\n"
        "- A sentence cut in the middle: judge the part it contains.\n"
        "- A sentence with no mathematics to check (encouragement, \"Show your work.\"): no_math.\n"
        "If one part of a claim has a basis and another part has none, it is unsupported."),
}


def build_llm_judge_batch_prompt(claims: Sequence[str], chunks: Sequence[str | dict[str, Any]],
                                 rubric: str = "entailment") -> str:
    """All the claims of one generated task in one judge call (v2); one verdict per claim, in order."""
    if rubric not in _RUBRICS:
        raise ValueError(f"rubric must be one of {sorted(_RUBRICS)}")
    if not claims or any(not str(c).strip() for c in claims):
        raise ValueError("claims must be non-empty")
    sources = [_chunk_text(chunk) for chunk in chunks]
    if not sources:
        raise ValueError("LLM grounding judgment is not applicable without retrieved chunks")
    return (
        _RUBRICS[rubric] + "\n"
        f'Return only JSON: {{"verdicts": [...]}} with exactly {len(claims)} values, one per claim, in the order of '
        "the claims.\n"
        "Claims:\n" + "\n".join(f"{i}. {str(c).strip()}" for i, c in enumerate(claims, start=1)) + "\n"
        "Sources:\n" + "\n\n".join(f"[{index}] {source}" for index, source in enumerate(sources, start=1))
    )


def judge_batch_schema(n_claims: int) -> dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": ["verdicts"],
            "properties": {"verdicts": {"type": "array", "minItems": n_claims, "maxItems": n_claims,
                                        "items": {"type": "string", "enum": sorted(VERDICTS)}}}}


def parse_judge_batch(response: str, n_claims: int) -> list[bool | None]:
    """``supported`` -> True, ``unsupported`` -> False, ``no_math`` -> None; the count must match the claims."""
    try:
        parsed = json.loads(response)
    except (TypeError, json.JSONDecodeError):
        raise ValueError("LLM judge response must be JSON") from None
    verdicts = parsed.get("verdicts") if isinstance(parsed, dict) else None
    if not isinstance(verdicts, list) or len(verdicts) != n_claims or any(v not in VERDICTS for v in verdicts):
        raise ValueError(f"LLM judge must return {n_claims} verdicts from {sorted(VERDICTS)}")
    return [VERDICTS[v] for v in verdicts]


def parse_judge_verdict(response: str) -> bool:
    """Parse only an explicit JSON boolean or an unambiguous supported/unsupported label."""
    if not isinstance(response, str) or not response.strip():
        raise ValueError("LLM judge response must be non-empty text")
    try:
        parsed = json.loads(response)
    except json.JSONDecodeError:
        label = response.strip().casefold()
        if label == "supported":
            return True
        if label == "unsupported":
            return False
        raise ValueError("LLM judge response must contain an explicit supported verdict")
    if (not isinstance(parsed, dict) or set(parsed) != {"supported"}
            or not isinstance(parsed.get("supported"), bool)):
        raise ValueError('LLM judge JSON must have a boolean "supported" field')
    return parsed["supported"]
