"""Moodle-facing operations that adapt the existing Layer 1-6 pipeline."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import threading
import time
import math
import uuid
import zlib
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any, Callable

from sqlalchemy import delete, insert, select, update
from sqlalchemy.exc import IntegrityError

from lmsrag import config
from lmsrag.application import LearningPipeline, NoLearningContentError
from lmsrag.layer1_data.learner_state import LearnerState
from lmsrag.layer5_generation.generator import GenerationValidationError
from lmsrag.layer5_generation.socratic import (
    TUTOR_REPLY_SCHEMA, SocraticTutor, build_tutor_prompt, parse_reply, socratic_style_issues,
)
from lmsrag.layer6_feedback.step_check import StepCheck, inspect_step
from lmsrag.layer6_feedback.feedback import GradingResult
from lmsrag.service.db import (
    DatabaseStateStore,
    ServiceDatabase,
    assignments,
    chunks,
    insert_ignore,
    insert_ignore_many,
    submissions,
    recommendation_impressions,
    task_citations,
    task_difficulty,
    tasks,
    tutor_turns,
)
from lmsrag.service import flow
from lmsrag.retrieval import step_aware
from lmsrag.service.models_v2 import DIFFICULTY_WINDOW, calibrated_p_hat, expected_correct


CITATION_EXCERPT_CHARS = 400
REPLY_ATTEMPTS = 3        # as llm_eval.run: a reply that does not parse or leaks the answer is asked again
TUTOR_LANGUAGE = "vi"     # /generate writes the tasks in Vietnamese
# A Socratic session ends after the state machine's misses (max_steps wrong messages) or after this many messages in
# all: right steps do not count as misses, so this bounds a dialogue that keeps going.
TUTOR_MAX_MESSAGES = 12
TUTOR_LIMIT_MESSAGE = "Mình dừng hội thoại ở đây. Hãy nộp đáp án cuối của bạn ở ô bên dưới."
# The reply to a step the substitution check found right when the LLM gives no usable reply.
TUTOR_STEP_RIGHT_MESSAGE = "Bước này đúng. Bước tiếp theo bạn sẽ làm gì?"

ReplyFn = Callable[[str], str]


def ollama_reply(prompt: str) -> str:
    """Raw JSON of one Socratic reply from the configured LLM backend (``TUTOR_REPLY_SCHEMA``)."""
    from lmsrag.llm_client import generate_answer

    raw, _seconds = generate_answer(prompt, json_mode=True, json_schema=TUTOR_REPLY_SCHEMA)
    return raw


def delta_zpd_band(delta: float) -> str:
    """Band of the v1 rule (Bảng 2.4): Δ = difficulty - mastery in [0.05, 0.30] is in the zone. The v2 ranker
    names its band from p_hat instead (``models_v2.zpd_band``)."""
    if 0.05 <= delta <= 0.30:
        return "in"
    if -0.10 <= delta < 0.05:
        return "near"
    if 0.30 < delta <= 0.50:
        return "stretch"
    return "easy" if delta < -0.10 else "hard"


def _optional_float(value: Any) -> float | None:
    return None if value is None else float(value)


class ServiceNotFoundError(LookupError):
    """A requested task or assignment does not exist."""


class ServiceConflictError(RuntimeError):
    """The request conflicts with persisted task or submission state."""


class ServiceEngine:
    def __init__(
        self,
        database: ServiceDatabase,
        pipeline: LearningPipeline,
        learner_id_salt: str,
        *,
        reply_fn: ReplyFn | None = None,
        curve: flow.GeneratorCurve | None | str = "auto",
    ):
        if not isinstance(learner_id_salt, str) or len(learner_id_salt) < 32:
            raise ValueError("LEARNER_ID_SALT must contain at least 32 characters")
        self.database = database
        self.pipeline = pipeline
        self.reply_fn: ReplyFn = reply_fn or ollama_reply
        self.state_store = pipeline.state_store
        self.learner_id_salt = learner_id_salt.encode("utf-8")
        self.socratic_tutor = SocraticTutor()
        self._submission_locks = [threading.Lock() for _ in range(64)]
        self._task_locks = [threading.Lock() for _ in range(64)]  # item-side updates of one task, one at a time
        # The class flow (lmsrag.service.flow) needs the v2 learner model: its calibrated p_hat gives d* and the
        # item update. The curve is the measured one of GENERATION_MODEL ("auto"), or one given by a test.
        self.flow_ready = hasattr(pipeline, "params") and hasattr(pipeline.params, "coef")
        self._bank_by_item: dict[str, dict[str, Any]] = {}
        for item in self.pipeline.recommender.exercise_bank:
            self._bank_by_item.setdefault(str(item["item_id"]), item)
        self.pilot_items = None
        catalog_mode = os.getenv("PLAN_B_CATALOG", "").strip().lower()
        if os.getenv("PLAN_B_PILOT_ONLY") == "1" or catalog_mode == "pilot":
            from lmsrag.corpus.plan_b_pool import eligible_items
            self.pilot_items = eligible_items()
        elif catalog_mode == "standard":
            from lmsrag.corpus.plan_b_pool import STANDARD, eligible_items
            self.pilot_items = eligible_items(STANDARD)
        self.curve: flow.GeneratorCurve | None = None
        if self.flow_ready:
            if curve == "auto":
                try:
                    medians = flow.level_medians(self.pipeline.recommender.exercise_bank)
                except ValueError:  # a bank without some level: no level scale, so rounds use the bank only
                    medians = None
                self.curve = None if medians is None else flow.curve_for(config.GENERATION_MODEL, medians)
            else:
                self.curve = curve if isinstance(curve, flow.GeneratorCurve) else None
        self.database.create_schema()
        chunk_rows = [
            {
                "chunk_id": str(item["chunk_id"]),
                "doc_id": str(item["doc_id"]),
                "source": str(item["source"]),
                "skill_tag": str(item["skill_tag"]),
                "text": str(item["text"]),
                "metadata": item,
            }
            for item in self.pipeline.recommender.store.meta
        ]
        self._chunk_meta_by_id = {
            str(item["chunk_id"]): item
            for item in self.pipeline.recommender.store.meta
        }
        with self.database.engine.begin() as connection:
            insert_ignore_many(
                connection,
                chunks,
                chunk_rows,
                [chunks.c.chunk_id],
            )

    @classmethod
    def from_artifacts(
        cls,
        database: ServiceDatabase,
        learner_id_salt: str,
    ) -> "ServiceEngine":
        """Serve the models named by ``SERVICE_MODELS``: ``v2`` (default, ``lmsrag.service.models_v2``) or ``v1``."""
        models = os.getenv("SERVICE_MODELS", "v2").strip().lower()
        state_store = DatabaseStateStore(database)
        if models == "v2":
            from lmsrag.service.models_v2 import V2Pipeline

            pipeline = V2Pipeline.from_artifacts(state_store=state_store)
        elif models == "v1":
            pipeline = LearningPipeline.from_artifacts(
                state_store=state_store,
                initialize_state_snapshot=False,
                task_database=os.getenv(
                    "SERVICE_TASK_DATABASE",
                    str(config.ART / "service_issued_tasks.sqlite"),
                ),
            )
        else:
            raise ValueError("SERVICE_MODELS must be v1 or v2")
        return cls(database, pipeline, learner_id_salt)

    @property
    def models_version(self) -> str:
        return str(self.pipeline.models_version)

    def _query_vector(self, text: str) -> Any:
        """Query vector for the Layer 4 ranker; v2 ranks without one (its pipeline has no encoder)."""
        if self.pipeline.encoder is None:
            return None
        return self.pipeline.encoder.encode_queries([text])[0]

    def _mastery(self, state: LearnerState, skill_tag: str) -> float:
        """Current mastery of a skill; an unpractised skill reads the pipeline's prior (v1: 0.5)."""
        if skill_tag in state.canonical_M:
            return float(state.canonical_M[skill_tag])
        return float(self.pipeline.skill_prior(skill_tag))

    def close(self) -> None:
        self.pipeline.close()
        self.database.close()

    def learner_identity(self, external_id: str | int) -> tuple[str, int]:
        learner_hash = self.hash_external_id("learner", external_id)
        runtime_id = int(learner_hash[:15], 16)
        if not isinstance(self.state_store, DatabaseStateStore):
            raise RuntimeError("Service pipeline requires DatabaseStateStore")
        self.state_store.register_identity(runtime_id, learner_hash)
        return learner_hash, runtime_id

    def hash_external_id(self, namespace: str, external_id: str | int) -> str:
        if isinstance(external_id, bool) or not isinstance(external_id, (str, int)):
            raise ValueError("External identifiers must be strings or integers")
        normalized = str(external_id).strip()
        if not normalized or len(normalized) > 200:
            raise ValueError("External identifiers must contain 1 to 200 characters")
        message = f"{namespace}:{normalized}".encode("utf-8")
        return hmac.new(self.learner_id_salt, message, hashlib.sha256).hexdigest()

    def _generation_identity(
        self,
        teacher_hash: str,
        course_hash: str,
        task_nonce: str,
    ) -> int:
        synthetic = hmac.new(
            self.learner_id_salt,
            f"generation:{teacher_hash}:{course_hash}:{task_nonce}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        runtime_id = int(synthetic[:15], 16)
        if not isinstance(self.state_store, DatabaseStateStore):
            raise RuntimeError("Service pipeline requires DatabaseStateStore")
        self.state_store.register_identity(runtime_id, synthetic)
        return runtime_id

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def _row_dict(row: Any) -> dict[str, Any]:
        return dict(row._mapping)

    def _task_row(self, task_id: str) -> dict[str, Any]:
        with self.database.engine.connect() as connection:
            row = connection.execute(
                select(tasks).where(tasks.c.task_id == task_id)
            ).first()
        if row is None:
            raise ServiceNotFoundError("Task was not found")
        return self._row_dict(row)

    def _difficulty_rows(self, task_ids: list[str]) -> dict[str, dict[str, Any]]:
        if not task_ids:
            return {}
        with self.database.engine.connect() as connection:
            rows = connection.execute(
                select(task_difficulty).where(task_difficulty.c.task_id.in_(task_ids))
            ).fetchall()
        return {str(row.task_id): self._row_dict(row) for row in rows}

    @staticmethod
    def _task_source(row: dict[str, Any], difficulty_row: dict[str, Any] | None) -> str:
        if difficulty_row is not None:
            return str(difficulty_row["source"])
        return "bank" if (row.get("generation") or {}).get("source") == "bank" else "generated"

    def _public_task(self, row: dict[str, Any]) -> dict[str, Any]:
        return self._public_from(row, self._difficulty_rows([row["task_id"]]).get(row["task_id"]))

    def _public_from(self, row: dict[str, Any], difficulty_row: dict[str, Any] | None) -> dict[str, Any]:
        generation = row.get("generation") or {}
        generated_task = generation.get("task") or {}
        source = self._task_source(row, difficulty_row)
        return {
            "source": source,
            "difficulty_estimate": None if difficulty_row is None else float(difficulty_row["estimate"]),
            "answers": 0 if difficulty_row is None else int(difficulty_row["answers"]),
            "task_id": row["task_id"],
            "item_id": row["item_id"],
            "skill_tag": row["skill_tag"],
            "difficulty": row["difficulty"],
            "prompt": row["prompt"],
            "response_type": row["response_type"],
            "hints": row.get("hints") or [],
            "personalization_reason": generated_task.get("personalization_reason", ""),
            "supporting_doc_ids": generated_task.get("supporting_doc_ids", []),
            "tutor_turn": generation.get("tutor_turn"),
            "status": row["status"],
            "mode": row.get("mode") or "practice",
            "citations": [] if source == "bank" else self._task_citations(row["task_id"]),
        }

    def _task_citations(self, task_id: str) -> list[dict[str, Any]]:
        """Chunks the task cites, with an excerpt for the teacher (no answer key is stored here)."""
        with self.database.engine.connect() as connection:
            rows = connection.execute(
                select(task_citations.c.chunk_id, task_citations.c.doc_id, task_citations.c.source)
                .where(task_citations.c.task_id == task_id)
                .order_by(task_citations.c.id)
            ).fetchall()
        result = []
        for chunk_id, doc_id, source in rows:
            meta = self._chunk_meta_by_id.get(str(chunk_id), {})
            text = " ".join(str(meta.get("text", "")).split())
            result.append({
                "chunk_id": str(chunk_id),
                "doc_id": str(doc_id),
                "source": str(source),
                "topic_label": str(meta["topic_label"]) if meta.get("topic_label") else None,
                "content_type": str(meta["content_type"]) if meta.get("content_type") else None,
                "text": text[:CITATION_EXCERPT_CHARS],
            })
        return result

    def get_task(self, task_id: str) -> dict[str, Any]:
        task = self._public_task(self._task_row(task_id))
        if task["source"] == "bank" and task["status"] != "hidden":
            with self.database.engine.connect() as con:
                active = con.execute(select(assignments.c.id).where(
                    assignments.c.task_id == task_id, assignments.c.status == "active")).first()
            if not active:
                task["status"] = "closed"
        return task

    def review_answer_key(self, task_id: str) -> str | None:
        row = self._task_row(task_id)
        if row["status"] not in {"draft", "needs_review"}:
            raise ServiceConflictError("Only draft or needs_review tasks can be reviewed")
        answer_key = row.get("answer_key")
        return None if answer_key is None else str(answer_key)

    def _chunks_for_doc(self, doc_id: str) -> list[dict[str, str]]:
        recommender = self.pipeline.recommender
        indices = recommender.chunk_ids_by_doc.get(str(doc_id), [])
        citations = []
        for index in indices:
            metadata = recommender.store.meta[index]
            citations.append({
                "chunk_id": str(metadata["chunk_id"]),
                "source": str(metadata["source"]),
            })
        return citations

    def recommend(
        self,
        user_id: str | int,
        skill_tag: str | None,
        k: int,
    ) -> list[dict[str, Any]]:
        started = time.perf_counter()
        learner_hash, runtime_id = self.learner_identity(user_id)
        state = self.state_store.get(runtime_id) or LearnerState(runtime_id)
        bank = self.pipeline.recommender.exercise_bank
        groups = sorted({
            (str(item.get("subject")), str(item.get("grade")), str(item.get("skill_tag")))
            for item in bank
            if item.get("mapping_status") == "mapped"
            and (skill_tag is None or item.get("skill_tag") == skill_tag)
        })
        if skill_tag is not None and not groups:
            raise ServiceNotFoundError("No mapped exercises match the requested skill")

        query_ms = 0.0
        ranking_ms = 0.0
        ranked: list[tuple[float, dict[str, Any], list[dict[str, str]]]] = []
        for subject, grade, skill in groups:
            stage_started = time.perf_counter()
            query_vector = self._query_vector(skill.replace("-", " "))
            query_ms += (time.perf_counter() - stage_started) * 1000

            stage_started = time.perf_counter()
            candidates = self.pipeline.recommender.recommend(
                user_id=runtime_id,
                state=state,
                query_vector=query_vector,
                target_subject=subject,
                target_grade=grade,
                target_skill=skill,
                top_k=k,
            )
            ranking_ms += (time.perf_counter() - stage_started) * 1000
            for item in candidates:
                citations = self._chunks_for_doc(str(item["doc_id"]))
                ranked.append((float(item["ranking_score"]), item, citations))

        ranked.sort(key=lambda result: result[0], reverse=True)
        # An exercise with several skill tags can come back under each skill: keep its best place.
        unique: dict[str, tuple[float, dict[str, Any], list[dict[str, str]]]] = {}
        for result in ranked:
            unique.setdefault(str(result[1]["item_id"]), result)
        ranked = list(unique.values())
        response = []
        cited_chunks: list[dict[str, str]] = []
        scores: dict[str, Any] = {}
        reasons: dict[str, Any] = {"models": self.models_version}
        for score, item, citations in ranked[:k]:
            band = item.get("zpd_band") or delta_zpd_band(float(item["difficulty"]) - float(item["mastery"]))
            response.append({
                "item_id": str(item["item_id"]),
                "skill_tag": str(item["skill_tag"]),
                "prompt": str(item.get("statement", item.get("prompt", ""))),
                "difficulty": float(item["difficulty"]),
                "response_type": str(item.get("response_type", "exact")),
                "score": score,
                "reason": {
                    "mastery": float(item["mastery"]),
                    "p_hat": float(item["cf_predicted_success"]),
                    "zpd_score": float(item["zpd_score"]),
                    "zpd_band": band,
                    "cf_score": _optional_float(item.get("cf_score")),
                    "cold_start": state.n == 0,
                },
                "citations": citations,
            })
            cited_chunks.extend(citations)
            scores[str(item["item_id"])] = score
            reasons[str(item["item_id"])] = {
                "mastery": item["mastery"],
                "p_hat": item["cf_predicted_success"],
                "zpd_score": item["zpd_score"],
                "zpd_band": band,
                "cf_score": item.get("cf_score"),
                "mastery_source": item["mastery_source"],
            }

        total_ms = (time.perf_counter() - started) * 1000
        self.database.add_decision(
            decision_id=str(uuid.uuid4()),
            learner_hash=learner_hash,
            endpoint="recommend",
            query=skill_tag,
            retrieved_chunks=cited_chunks,
            scores=scores,
            reasons=reasons,
            model=None,
            stage_latency_ms={
                "query_embedding": query_ms,
                "ranking": ranking_ms,
            },
            latency_ms=total_ms,
        )
        return response

    def rank_tasks(
        self,
        user_id: str | int,
        task_ids: list[str],
        k: int,
        course_id: str | int | None = None,
        view_id: str | None = None,
    ) -> dict[str, Any]:
        """Order a course's approved tasks for one learner with the Layer 4 hybrid score.

        ``/recommend`` ranks exercise-bank items, which a Moodle learner cannot answer; this ranks
        the teacher-approved tasks themselves (same mastery, ZPD and CF terms). A task is skipped
        when it is unknown, not approved, not assigned, or already answered by this learner.
        """
        started = time.perf_counter()
        learner_hash, runtime_id = self.learner_identity(user_id)
        state = self.state_store.get(runtime_id) or LearnerState(runtime_id)
        if view_id and course_id is None:
            raise ValueError("A course is required for a recommendation view")
        course = self.hash_external_id("course", course_id) if course_id is not None else None
        wanted = list(dict.fromkeys(str(task_id) for task_id in task_ids))
        with self.database.engine.connect() as connection:
            rows = [
                self._row_dict(row) for row in connection.execute(
                    select(tasks).where(tasks.c.task_id.in_(wanted))
                ).fetchall()
            ]
            active = set(connection.execute(
                select(assignments.c.task_id).where(
                    assignments.c.task_id.in_(wanted),
                    assignments.c.course_hash == course if course else True,
                    assignments.c.status == "active",
                )
            ).scalars())
            answered = set(connection.execute(
                select(submissions.c.task_id).where(
                    submissions.c.task_id.in_(wanted),
                    submissions.c.learner_hash == learner_hash,
                )
            ).scalars())
            cited = connection.execute(
                select(task_citations.c.task_id, task_citations.c.doc_id)
                .where(task_citations.c.task_id.in_(wanted))
                .order_by(task_citations.c.id)
            ).fetchall()
        docs_by_task: dict[str, list[str]] = defaultdict(list)
        for task_id, doc_id in cited:
            docs_by_task[str(task_id)].append(str(doc_id))

        indexed_docs = self.pipeline.recommender.chunk_ids_by_doc
        estimates = self._difficulty_rows(wanted)
        seen = {str(item) for item in state.seen}
        by_skill: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            if row["status"] != "approved" or row["task_id"] not in active or row["task_id"] in answered:
                continue
            if str(row["item_id"]) in seen:
                continue  # the same exercise was answered in another course or under another skill
            generated_task = (row.get("generation") or {}).get("task") or {}
            docs = docs_by_task.get(row["task_id"]) or [
                str(doc) for doc in generated_task.get("supporting_doc_ids", [])
            ]
            item = self._pool_entry(row, estimates.get(row["task_id"]))
            by_skill[str(row["skill_tag"])].append({
                **item,
                "doc_id": next((doc for doc in docs if doc in indexed_docs), None),
            })

        query_ms = 0.0
        ranking_ms = 0.0
        scored: list[dict[str, Any]] = []
        for skill in sorted(by_skill):
            stage_started = time.perf_counter()
            query_vector = self._query_vector(skill.replace("-", " "))
            query_ms += (time.perf_counter() - stage_started) * 1000
            stage_started = time.perf_counter()
            scored.extend(self.pipeline.recommender.score_items(
                user_id=runtime_id,
                state=state,
                query_vector=query_vector,
                target_skill=skill,
                items=by_skill[skill],
            ))
            ranking_ms += (time.perf_counter() - stage_started) * 1000
        scored.sort(key=lambda item: (-float(item["ranking_score"]), item["task_id"]))

        # Exploration is opt-in: keep the published v2 baseline reproducible by default.
        shuffle_seed = None
        if self.flow_ready and os.getenv("PLAN_B_EXPLORE") == "1":
            day = self._now().date().isoformat()
            shuffle_seed = hashlib.sha256(f"{learner_hash}/{day}".encode()).hexdigest()[:16]
            target = self.pipeline.params.target
            def priority(item):
                gap = float(item["cf_predicted_success"]) - target
                if abs(gap) <= 0.05 + 1e-12:
                    tie = hashlib.sha256(f"{shuffle_seed}/{item['task_id']}".encode()).digest()
                    return (0, int(state.n < 3 and gap < 0), tie)
                return (1, abs(gap), item["task_id"])
            scored.sort(key=priority)

        selected_scored = self._diversify_ranked(scored, k)
        ranked = [{
            "task_id": item["task_id"],
            "skill_tag": item["skill_tag"],
            "difficulty": float(item["difficulty"]),  # the system's current difficulty: the one p_hat used
            "score": float(item["ranking_score"]),
            "reason": {
                "source": item["source"],
                "mastery": float(item["mastery"]),
                "mastery_source": str(item["mastery_source"]),
                "delta": float(item["delta"]),
                "zpd_score": float(item["zpd_score"]),
                "zpd_band": item.get("zpd_band") or delta_zpd_band(float(item["delta"])),
                "p_hat": float(item["cf_predicted_success"]),
                "cf_score": _optional_float(item.get("cf_score")),
                "semantic_score": _optional_float(item.get("semantic_score")),
                "profile_score": _optional_float(item.get("profile_score")),
                "cold_start": state.n == 0,
            },
        } for item in selected_scored]
        ranked_ids = {item["task_id"] for item in scored}
        skipped = [task_id for task_id in wanted if task_id not in ranked_ids]
        self.database.add_decision(
            decision_id=str(uuid.uuid4()),
            learner_hash=learner_hash,
            endpoint="rank_tasks",
            query=None,
            retrieved_chunks=[],
            scores={item["task_id"]: item["score"] for item in ranked},
            reasons={
                "models": self.models_version,
                "shuffle_seed": shuffle_seed,
                "candidates": len(wanted),
                "skipped": len(skipped),
                **{item["task_id"]: item["reason"] for item in ranked},
            },
            model=None,
            stage_latency_ms={"query_embedding": query_ms, "ranking": ranking_ms},
            latency_ms=(time.perf_counter() - started) * 1000,
        )
        if view_id and ranked:
            with self.database.engine.begin() as con:
                insert_ignore(con, recommendation_impressions, {
                    "view_id": self.hash_external_id("view", view_id), "learner_hash": learner_hash,
                    "course_hash": course, "created_at": self._now(), "ranker": self.models_version + ("-explore" if shuffle_seed else ""),
                    "positions": {item["task_id"]: i for i, item in enumerate(ranked, 1)},
                }, ["view_id"])
        return {"ranked": ranked, "skipped": skipped}

    def select_recommendation(self, user_id, course_id, view_id, task_id) -> bool:
        learner, _ = self.learner_identity(user_id)
        table = recommendation_impressions
        match = (table.c.view_id == self.hash_external_id("view", view_id),
                 table.c.course_hash == self.hash_external_id("course", course_id),
                 table.c.learner_hash == learner, table.c.chosen_task.is_(None))
        with self.database.engine.begin() as con:
            positions = con.execute(select(table.c.positions).where(*match)).scalar_one_or_none()
            if not positions or task_id not in positions:
                return False
            return con.execute(update(table).where(*match).values(chosen_task=task_id,
                                                                 chosen_at=self._now())).rowcount == 1

    def _resolve_grade(
        self,
        *,
        skill_tag: str,
        subject: str,
        difficulty: float,
        requested_grade: str | None,
    ) -> str:
        if not self.pipeline.uses_grade:
            requested_grade = None  # v2: the corpus has no school grade
        candidates = [
            item for item in self.pipeline.recommender.exercise_bank
            if item.get("mapping_status") == "mapped"
            and item.get("skill_tag") == skill_tag
            and item.get("subject") == subject
            and (requested_grade is None or str(item.get("grade")) == requested_grade)
            and abs(float(item.get("difficulty", -1.0)) - difficulty) <= 0.10
        ]
        if not candidates:
            if not self.pipeline.uses_grade:
                # v2 has many skills and levels, but not every skill is represented at every
                # quintile. Do not fail the whole batch before the generation loop: generate()
                # records these requests as needs_review so a teacher can enter the task and key.
                skill_candidates = [
                    item for item in self.pipeline.recommender.exercise_bank
                    if item.get("mapping_status") == "mapped"
                    and item.get("skill_tag") == skill_tag
                    and item.get("subject") == subject
                ]
                if skill_candidates:
                    counts = Counter(str(item["grade"]) for item in skill_candidates)
                    return sorted(counts, key=lambda grade: (-counts[grade], grade))[0]
                return "Mathematics"
            raise NoLearningContentError(
                "No mapped source exercise matches the requested skill, subject, grade, and difficulty."
            )
        if requested_grade is not None:
            return requested_grade
        counts = Counter(str(item["grade"]) for item in candidates)
        return sorted(counts, key=lambda grade: (-counts[grade], grade))[0]

    def generate(
        self,
        *,
        teacher_id: str | int,
        course_id: str | int,
        skill_tag: str,
        difficulty: float,
        count: int,
        mode: str,
        subject: str,
        grade: str | None,
    ) -> list[dict[str, Any]]:
        """Tasks at a difficulty the teacher picks, outside the round (the round picks levels from the class data).
        A task still starts from the generator curve's expected difficulty when the curve is known."""
        teacher_hash = self.hash_external_id("teacher", teacher_id)
        course_hash = self.hash_external_id("course", course_id)
        initial = self.curve.expected_at(difficulty) if self.curve is not None else float(difficulty)
        return self._generate_batch(
            teacher_hash=teacher_hash, course_hash=course_hash, skill_tag=skill_tag, difficulty=difficulty,
            initial=initial, count=count, mode=mode, subject=subject, grade=grade, round_info=None,
        )

    def _generate_batch(
        self,
        *,
        teacher_hash: str,
        course_hash: str,
        skill_tag: str,
        difficulty: float,
        initial: float,
        count: int,
        mode: str,
        subject: str,
        grade: str | None,
        round_info: dict[str, Any] | None,
    ) -> list[dict[str, Any]]:
        started = time.perf_counter()
        target_grade = self._resolve_grade(
            skill_tag=skill_tag,
            subject=subject,
            difficulty=difficulty,
            requested_grade=grade,
        )
        generated = []
        used_source_items: set[str] = set()
        # A batch rewrites a different template for each task: one Khan problem type with other numbers gives
        # nearly the same task (flow.seed_template). When the templates run out, prepare_activity reuses them.
        same_template: dict[str, list[str]] = {}
        for item in getattr(getattr(self.pipeline, "recommender", None), "exercise_bank", None) or []:
            if item.get("skill_tag") == skill_tag:
                same_template.setdefault(flow.seed_template(item["item_id"]), []).append(str(item["item_id"]))
        for _ in range(count):
            task_nonce = str(uuid.uuid4())
            runtime_id = self._generation_identity(teacher_hash, course_hash, task_nonce)
            activity = None
            failure: str | None = None
            try:
                activity = self.pipeline.prepare_activity(
                    user_id=runtime_id,
                    query=skill_tag.replace("-", " "),
                    target_subject=subject,
                    target_grade=target_grade,
                    target_skill=skill_tag,
                    mode=mode,
                    language="vi",
                    allow_new_task_generation=True,
                    target_difficulty=difficulty,
                    issue_task=False,
                    exclude_item_ids=frozenset(used_source_items),
                )
                if activity.internal_task is not None:
                    reference = str(activity.internal_task.get("reference_item_id", ""))
                    used_source_items.update(same_template.get(flow.seed_template(reference), [reference]))
            except (GenerationValidationError, NoLearningContentError) as exc:
                failure = str(exc)

            generation = activity.generation if activity is not None else {
                "schema_version": "1.0",
                "status": "needs_review",
                "mode": mode,
                "task": None,
                "tutor_turn": None,
                "safety": {"contains_final_answer": False, "grounded": False},
            }
            internal_task = activity.internal_task if activity is not None else None
            successful = (
                failure is None
                and activity is not None
                and generation.get("status") == "ok"
                and internal_task is not None
            )
            task_id = str(uuid.uuid4())
            generated_task = generation.get("task") if successful else {}
            status = "draft" if successful else "needs_review"
            item_id = (
                str(internal_task["item_id"])
                if successful
                else f"REVIEW-{task_id}"
            )
            prompt = str(generated_task.get("prompt", ""))
            citations: list[dict[str, str]] = []
            for doc_id in generated_task.get("supporting_doc_ids", []):
                citations.extend(self._chunks_for_doc(str(doc_id)))

            now = self._now()
            task_values = {
                "task_id": task_id,
                "item_id": item_id,
                "skill_tag": skill_tag,
                "difficulty": difficulty,
                "prompt": prompt,
                "response_type": str(generated_task.get("response_type", "exact")),
                "answer_key": str(internal_task["answer_key"]) if successful else None,
                "hints": generated_task.get("hints", []),
                "generation": generation,
                "mode": mode,
                "status": status,
                "created_by_hash": teacher_hash,
                "created_at": now,
                "updated_at": now,
            }
            with self.database.engine.begin() as connection:
                connection.execute(insert(tasks).values(**task_values))
                for citation in {item["chunk_id"]: item for item in citations}.values():
                    source_meta = self._chunk_meta_by_id.get(citation["chunk_id"])
                    if source_meta is not None:
                        connection.execute(insert(task_citations).values(
                            task_id=task_id,
                            chunk_id=citation["chunk_id"],
                            source=citation["source"],
                            doc_id=str(source_meta["doc_id"]),
                        ))
                connection.execute(insert(assignments).values(
                    task_id=task_id,
                    teacher_hash=teacher_hash,
                    course_hash=course_hash,
                    status=status,
                    created_at=now,
                ))
                connection.execute(insert(task_difficulty).values(
                    task_id=task_id,
                    source="generated",
                    requested=float(difficulty),
                    initial=float(initial),
                    estimate=float(initial),
                    answers=0,
                    updated_at=now,
                ))

            stage_latency = activity.stage_latency_ms if activity is not None else {}
            if failure:
                stage_latency = {**stage_latency, "generation_error": 0.0}
            self.database.add_decision(
                decision_id=str(uuid.uuid4()),
                learner_hash=None,
                endpoint="generate",
                query=skill_tag,
                retrieved_chunks=citations,
                scores={},
                reasons={
                    "models": self.models_version,
                    "status": status,
                    "failure": failure,
                    "target_difficulty": difficulty,
                    "initial_estimate": initial,
                    "target_grade": target_grade,
                    "round": round_info,
                },
                model=config.GENERATION_MODEL,
                stage_latency_ms=stage_latency,
                latency_ms=(time.perf_counter() - started) * 1000,
            )
            row = self._task_row(task_id)
            generated.append(self._public_task(row))
        return generated

    # ------------------------------------------------------------ the class flow (lmsrag.service.flow)
    def _require_flow(self) -> None:
        if not self.flow_ready:
            raise ValueError("Class topics and generation rounds need the v2 learner model (SERVICE_MODELS=v2)")

    @staticmethod
    def _gradable(item: dict[str, Any]) -> bool:
        """A mapped bank exercise the service grades on its own: a numeric answer key. The others (choices,
        expressions, sets) stay references for generation."""
        if item.get("mapping_status") != "mapped" or item.get("response_type") != "numeric":
            return False
        try:
            key = float(str(item.get("gold_answer")).strip())
        except (TypeError, ValueError):
            return False
        return math.isfinite(key)

    def _bank_candidates(self, skill_tag: str) -> list[dict[str, Any]]:
        """Bank exercises of the skill the service grades on its own (``_gradable``)."""
        result = [item for item in self.pipeline.recommender.exercise_bank
                  if item.get("skill_tag") == skill_tag and self._gradable(item)]
        return sorted(result, key=lambda item: str(item["item_id"]))

    def _bank_task_id(self, course_hash: str, skill_tag: str, item_id: str) -> str:
        digest = hashlib.sha256(f"{course_hash}:{skill_tag}:{item_id}".encode("utf-8")).hexdigest()
        return f"bank-{digest[:40]}"

    @staticmethod
    def _diversify_ranked(scored: list[dict[str, Any]], k: int) -> list[dict[str, Any]]:
        """Keep the #1 ZPD item first, then avoid repeating the same Khan template or one skill inside the ZPD band."""
        if k <= 1 or len(scored) <= 1:
            return scored[:k]
        picked: list[dict[str, Any]] = []
        picked_ids: set[str] = set()
        seen_skills: set[str] = set()
        seen_slugs: set[str] = set()
        in_zpd = [item for item in scored if (item.get("zpd_band") or delta_zpd_band(float(item["delta"]))) == "in"]

        # Pass 1: best in-ZPD item per open skill (preserves global #1 when any item is in ZPD).
        for item in in_zpd:
            skill = str(item["skill_tag"])
            slug = item.get("khan_slug")
            if skill in seen_skills or (slug and slug in seen_slugs):
                continue
            picked.append(item)
            picked_ids.add(item["task_id"])
            seen_skills.add(skill)
            if slug:
                seen_slugs.add(str(slug))
            if len(picked) == k:
                return picked

        # Pass 2: fill remaining slots with other in-ZPD items from unseen Khan templates.
        for item in in_zpd:
            if item["task_id"] in picked_ids:
                continue
            slug = item.get("khan_slug")
            if slug and str(slug) in seen_slugs:
                continue
            picked.append(item)
            picked_ids.add(item["task_id"])
            if slug:
                seen_slugs.add(str(slug))
            if len(picked) == k:
                return picked

        # Pass 3: fall back to the exact original ZPD ranking order for any remaining slots.
        for item in scored:
            if item["task_id"] in picked_ids:
                continue
            picked.append(item)
            picked_ids.add(item["task_id"])
            if len(picked) == k:
                break
        return picked

    def _pool_entry(self, row: dict[str, Any], difficulty_row: dict[str, Any] | None) -> dict[str, Any]:
        """What the ranker reads of a course task: the system's current difficulty and, for a bank exercise, the
        success rate of its template in the history (e_i), as /recommend reads it."""
        source = self._task_source(row, difficulty_row)
        difficulty = float(difficulty_row["estimate"]) if difficulty_row is not None else float(row["difficulty"])
        bank_item = self._bank_by_item.get(str(row["item_id"])) if source == "bank" else None
        return {
            "task_id": row["task_id"],
            "item_id": str(row["item_id"]),
            "skill_tag": str(row["skill_tag"]),
            "difficulty": difficulty,
            "p_correct_hist": None if bank_item is None else bank_item.get("p_correct_hist"),
            "khan_slug": None if bank_item is None else bank_item.get("khan_slug"),
            "source": source,
        }

    def _course_pool(self, course_hash: str, skill_tag: str) -> list[dict[str, Any]]:
        """Approved tasks of the skill assigned to the course: the bank part and the approved generated tasks."""
        with self.database.engine.connect() as connection:
            rows = [
                self._row_dict(row) for row in connection.execute(
                    select(tasks)
                    .join(assignments, assignments.c.task_id == tasks.c.task_id)
                    .where(
                        assignments.c.course_hash == course_hash,
                        assignments.c.status == "active",
                        tasks.c.status == "approved",
                        tasks.c.skill_tag == skill_tag,
                    )
                    .order_by(tasks.c.task_id)
                ).fetchall()
            ]
        estimates = self._difficulty_rows([row["task_id"] for row in rows])
        return [self._pool_entry(row, estimates.get(row["task_id"])) for row in rows]

    def plan_round(
        self,
        *,
        course_id: str | int,
        skill_tag: str,
        user_ids: list[str | int],
        tasks_per_group: int = flow.TASKS_PER_GROUP,
    ) -> dict[str, Any]:
        """The generation round's plan for a class, without generating (lmsrag.service.flow). The pool counted is
        the course's approved tasks of the skill plus the skill's gradable bank exercises not yet in it (a round
        adds them). A bank exercise the teacher hid stays out."""
        self._require_flow()
        started = time.perf_counter()
        if not self._bank_by_item or skill_tag not in self._mapped_skills():
            raise ServiceNotFoundError("No mapped exercises match the requested skill")
        course_hash = self.hash_external_id("course", course_id)
        pool = self._course_pool(course_hash, skill_tag)
        candidates = {self._bank_task_id(course_hash, skill_tag, str(item["item_id"])): item
                      for item in self._bank_candidates(skill_tag)}
        with self.database.engine.connect() as connection:  # in the pool already, or hidden from it
            added = set(connection.execute(
                select(tasks.c.task_id).where(tasks.c.task_id.in_(list(candidates)))
            ).scalars()) if candidates else set()
        pool += [
            {"task_id": None, "item_id": str(item["item_id"]), "skill_tag": skill_tag,
             "difficulty": float(item["difficulty"]), "p_correct_hist": item.get("p_correct_hist"), "source": "bank"}
            for task_id, item in candidates.items() if task_id not in added
        ]
        task_ids = [entry["task_id"] for entry in pool if entry["task_id"] is not None]
        params = self.pipeline.params
        learners = []
        for user_id in dict.fromkeys(user_ids):
            learner_hash, runtime_id = self.learner_identity(user_id)
            state = self.state_store.get(runtime_id) or LearnerState(runtime_id)
            mastery, attempts, _source = self.pipeline.recommender.mastery(state, skill_tag)
            seen = {str(item) for item in state.seen}
            answered: set[str] = set()
            if task_ids:
                with self.database.engine.connect() as connection:
                    answered = set(connection.execute(
                        select(submissions.c.task_id).where(
                            submissions.c.learner_hash == learner_hash,
                            submissions.c.task_id.in_(task_ids),
                        )
                    ).scalars())
            available = 0
            for entry in pool:
                if entry["item_id"] in seen or (entry["task_id"] is not None and entry["task_id"] in answered):
                    continue
                expected = expected_correct(entry["p_correct_hist"], entry["difficulty"])
                p_hat = calibrated_p_hat(mastery, attempts, expected, params.coef)
                available += params.lo <= p_hat <= params.hi
            learners.append({
                "id": learner_hash,
                "available": available,
                "d_star": flow.d_star(mastery, attempts, params.coef, params.target),
            })
        groups = flow.plan_groups(learners, class_size=len(learners))
        bank_tasks = sum(entry["source"] == "bank" for entry in pool)
        seeds: tuple[int, ...] = ()
        if self.curve is not None:
            seeds = flow.seed_counts(
                self.curve.requested,
                ((float(item["difficulty"]), str(item["item_id"])) for item in self.pipeline.recommender.exercise_bank
                 if item.get("skill_tag") == skill_tag),
                DIFFICULTY_WINDOW,
            )
        requests = flow.plan_requests(groups, self.curve, tasks_per_group, bank_tasks=bank_tasks,
                                      seeds=seeds if self.curve is not None else None)
        curve = None
        if self.curve is not None:
            curve = {"model": self.curve.model, "levels": list(flow.LEVELS),
                     "requested": [round(value, 4) for value in self.curve.requested],
                     "expected": [round(value, 4) for value in self.curve.expected]}
        plan = {
            "skill_tag": skill_tag,
            "generator": config.GENERATION_MODEL,
            "curve": curve,
            "band": [params.lo, params.hi],
            "need": flow.NEED,
            "class_size": len(learners),
            "lacking": sum(len(group) for group in groups),
            "pool_bank": bank_tasks,
            "pool_generated": sum(entry["source"] == "generated" for entry in pool),
            "seeds_per_level": list(seeds),
            "groups": requests,
            "to_generate": sum(int(group["count"]) for group in requests),
        }
        self.database.add_decision(
            decision_id=str(uuid.uuid4()),
            learner_hash=None,
            endpoint="round_plan",
            query=skill_tag,
            retrieved_chunks=[],
            scores={},
            reasons={"models": self.models_version, **{key: value for key, value in plan.items() if key != "curve"}},
            model=None,
            stage_latency_ms={"plan": (time.perf_counter() - started) * 1000},
            latency_ms=(time.perf_counter() - started) * 1000,
        )
        return plan

    def _topic_items(self, skill_tag: str) -> list[dict[str, Any]]:
        return [item for item in self._bank_candidates(skill_tag)
                if self.pilot_items is None or (skill_tag, item["item_id"]) in self.pilot_items]

    def topic_skills(self) -> list[str]:
        return [skill for skill in self.available_skills() if self._topic_items(skill)] if self.flow_ready else []

    def open_topic(self, teacher_id, course_id, skill_tag: str) -> dict[str, Any]:
        self._require_flow()
        candidates = self._topic_items(skill_tag)
        if not candidates:
            raise ServiceNotFoundError("No eligible bank exercises for this topic")
        teacher = self.hash_external_id("teacher", teacher_id)
        course = self.hash_external_id("course", course_id)
        pool = self._ensure_bank_pool(teacher, course, skill_tag, candidates=candidates)
        return {"tasks": pool, "closed_ids": []}

    def close_topic(self, teacher_id, course_id, skill_tag: str) -> dict[str, Any]:
        # Ownership and enrolment are checked by Moodle. Do not close AI drafts or other courses.
        course = self.hash_external_id("course", course_id)
        with self.database.engine.begin() as con:
            ids = list(con.execute(
                select(assignments.c.task_id).select_from(
                    assignments.join(tasks).join(task_difficulty, task_difficulty.c.task_id == tasks.c.task_id))
                .where(assignments.c.course_hash == course, tasks.c.skill_tag == skill_tag,
                       task_difficulty.c.source == "bank", assignments.c.status != "hidden")
            ).scalars())
            if ids:
                con.execute(update(assignments).where(
                    assignments.c.course_hash == course, assignments.c.task_id.in_(ids)
                ).values(status="closed"))
        return {"tasks": [], "closed_ids": ids}

    def _ensure_bank_pool(self, teacher_hash: str, course_hash: str, skill_tag: str, *,
                          candidates: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
        """Put the skill's gradable bank exercises in the course pool (once; approved, as checked exercises with a
        key) and return every bank task of the pool for the skill. One the teacher hid stays hidden."""
        now = self._now()
        reopen = candidates is not None
        candidates = self._topic_items(skill_tag) if candidates is None else candidates
        task_rows, assignment_rows, difficulty_rows = [], [], []
        for item in candidates:
            task_id = self._bank_task_id(course_hash, skill_tag, str(item["item_id"]))
            source = "Khan Academy" if str(item.get("source")) == "khan" else "GSM8K"
            prompt = str(item.get("statement", ""))
            reason = f"Bài trong ngân hàng ({source}), đã có đáp án."
            task_rows.append({
                "task_id": task_id,
                "item_id": str(item["item_id"]),
                "skill_tag": skill_tag,
                "difficulty": float(item["difficulty"]),
                "prompt": prompt,
                "response_type": "numeric",
                "answer_key": str(item["gold_answer"]).strip(),
                "hints": [],
                "generation": {
                    "schema_version": "1.0", "status": "ok", "mode": "practice", "source": "bank",
                    "task": {"prompt": prompt, "personalization_reason": reason, "supporting_doc_ids": []},
                    "tutor_turn": None,
                    "safety": {"contains_final_answer": False, "grounded": True},
                },
                "mode": "practice",
                "status": "approved",
                "created_by_hash": teacher_hash,
                "created_at": now,
                "updated_at": now,
            })
            assignment_rows.append({"task_id": task_id, "teacher_hash": teacher_hash, "course_hash": course_hash,
                                    "status": "active", "created_at": now})
            difficulty_rows.append({"task_id": task_id, "source": "bank", "requested": float(item["difficulty"]),
                                    "initial": float(item["difficulty"]), "estimate": float(item["difficulty"]),
                                    "answers": 0, "updated_at": now})
        with self.database.engine.begin() as connection:
            insert_ignore_many(connection, tasks, task_rows, [tasks.c.task_id])
            insert_ignore_many(connection, assignments, assignment_rows,
                               [assignments.c.task_id, assignments.c.course_hash])
            insert_ignore_many(connection, task_difficulty, difficulty_rows, [task_difficulty.c.task_id])
            scope = (assignments.c.course_hash == course_hash,
                     assignments.c.task_id.in_([row["task_id"] for row in task_rows]))
            if reopen:
                connection.execute(
                    update(assignments).where(*scope, assignments.c.status != "hidden").values(status="active")
                )
            status_filter = (
                assignments.c.status == "active" if reopen else assignments.c.status != "closed"
            )
            rows = [
                self._row_dict(row) for row in connection.execute(
                    select(tasks).select_from(tasks.join(assignments)).where(*scope, status_filter)
                    .order_by(tasks.c.task_id)
                ).fetchall()
            ] if task_rows else []
        estimates = self._difficulty_rows([row["task_id"] for row in rows])
        return [self._public_from(row, estimates.get(row["task_id"])) for row in rows]

    def run_round(
        self,
        *,
        teacher_id: str | int,
        course_id: str | int,
        skill_tag: str,
        user_ids: list[str | int],
        mode: str,
        subject: str,
        tasks_per_group: int = flow.TASKS_PER_GROUP,
    ) -> dict[str, Any]:
        """One generation round: the plan, the bank in the class pool, then the tasks of every group the generator
        reaches (drafts for the teacher to approve). Groups it does not reach are served by the bank."""
        plan = self.plan_round(course_id=course_id, skill_tag=skill_tag, user_ids=user_ids,
                               tasks_per_group=tasks_per_group)
        teacher_hash = self.hash_external_id("teacher", teacher_id)
        course_hash = self.hash_external_id("course", course_id)
        result = self._ensure_bank_pool(teacher_hash, course_hash, skill_tag)
        for group in plan["groups"]:
            if group["action"] != "generate":
                continue
            result += self._generate_batch(
                teacher_hash=teacher_hash, course_hash=course_hash, skill_tag=skill_tag,
                difficulty=float(group["requested_difficulty"]), initial=float(group["expected_difficulty"]),
                count=int(group["count"]), mode=mode, subject=subject, grade=None,
                round_info={"level": group["level"], "d_star": group["d_star"], "learners": group["learners"]},
            )
        return {"plan": plan, "tasks": result}

    def _update_item_difficulty(
        self,
        connection: Any,
        task_row: dict[str, Any],
        state: LearnerState,
        score: float,
    ) -> dict[str, Any] | None:
        """Tầng 6, item side (lmsrag.service.flow.item_step): a graded answer to a generated task moves the task's
        difficulty. Bank exercises keep theirs. Runs inside the submission's transaction."""
        if not self.flow_ready:
            return None
        row = connection.execute(
            select(task_difficulty).where(task_difficulty.c.task_id == task_row["task_id"])
        ).first()
        if row is None:
            if not str(task_row["item_id"]).startswith("GEN-"):
                return None
            # a generated task from before the flow: it starts from its stored difficulty
            start = float(task_row["difficulty"])
            connection.execute(insert(task_difficulty).values(
                task_id=task_row["task_id"], source="generated", requested=start, initial=start, estimate=start,
                answers=0, updated_at=self._now(),
            ))
            before, answers = start, 0
        else:
            if row.source != "generated":
                return None
            before, answers = float(row.estimate), int(row.answers)
        params = self.pipeline.params
        mastery, attempts, _source = self.pipeline.recommender.mastery(state, str(task_row["skill_tag"]))
        p_hat = calibrated_p_hat(mastery, attempts, expected_correct(None, before), params.coef)
        after = flow.item_step(before, answers, score, p_hat, params.coef[2])
        connection.execute(
            update(task_difficulty)
            .where(task_difficulty.c.task_id == task_row["task_id"])
            .values(estimate=after, answers=answers + 1, updated_at=self._now())
        )
        return {"before": before, "after": after, "p_hat": p_hat, "answers": answers + 1}

    def review(
        self,
        task_id: str,
        *,
        action: str,
        edit: dict[str, Any] | None,
    ) -> dict[str, Any]:
        row = self._task_row(task_id)
        values: dict[str, Any] = {"updated_at": self._now()}
        assignment_status = None
        if action in {"hide", "show"}:
            # A bank exercise needs no review, but the teacher can take it out of the class pool (wrong for the
            # class, a duplicate) and put it back. Hidden, it is not ranked, not counted by a round, and refuses
            # answers, like a rejected task. Only this course's copy changes: each course has its own task id.
            if self._task_source(row, None) != "bank":
                raise ServiceConflictError("Only bank exercises of a class pool can be hidden or shown")
            if row["status"] != ("approved" if action == "hide" else "hidden"):
                raise ServiceConflictError(f"The exercise is not {'shown' if action == 'hide' else 'hidden'}")
            values["status"] = "hidden" if action == "hide" else "approved"
            assignment_status = "hidden" if action == "hide" else "active"
        elif row["status"] not in {"draft", "needs_review"}:
            raise ServiceConflictError("Only draft or needs_review tasks can be reviewed")
        elif action == "approve":
            if not row.get("answer_key") and not (edit and edit.get("answer_key")):
                raise ServiceConflictError("A task needs an answer key before it can be approved")
            values["status"] = "approved"
            assignment_status = "active"
        elif action == "reject":
            values["status"] = "rejected"
            assignment_status = "rejected"
        elif action == "edit":
            if not edit:
                raise ValueError("Edit fields are required for an edit action")
            generation = dict(row["generation"] or {})
            generated_task = dict(generation.get("task") or {})
            for key in ("prompt", "hints", "personalization_reason"):
                if key in edit:
                    generated_task[key] = edit[key]
            generation["task"] = generated_task
            if "prompt" in edit:
                values["prompt"] = edit["prompt"]
            if "hints" in edit:
                values["hints"] = edit["hints"]
            if "answer_key" in edit:
                values["answer_key"] = str(edit["answer_key"])
            values["generation"] = generation
            values["status"] = "draft"
            assignment_status = "draft"
        else:
            raise ValueError("action must be approve, edit, reject, hide or show")

        with self.database.engine.begin() as connection:
            connection.execute(update(tasks).where(tasks.c.task_id == task_id).values(**values))
            if assignment_status is not None:
                connection.execute(
                    update(assignments)
                    .where(assignments.c.task_id == task_id)
                    .values(status=assignment_status)
                )
        updated = self._task_row(task_id)
        self.database.add_decision(
            decision_id=str(uuid.uuid4()),
            learner_hash=None,
            endpoint="review",
            query=None,
            retrieved_chunks=[],
            scores={},
            reasons={"action": action, "status": updated["status"]},
            model=None,
            stage_latency_ms={},
            latency_ms=0.0,
        )
        return self._public_task(updated)

    def delete_task(self, task_id: str) -> dict[str, Any]:
        """Delete a generated task no learner has answered or talked to the tutor about, with its citations, course
        assignment and difficulty row. A task with answers stays (it is part of learners' history and mastery): the
        teacher rejects it instead. A bank exercise is not deleted but hidden from the class (review action hide)."""
        row = self._task_row(task_id)
        if self._task_source(row, None) == "bank":
            raise ServiceConflictError("A bank exercise is hidden from the class, not deleted")
        try:
            with self.database.engine.begin() as connection:
                # The row lock makes an answer arriving now wait (its foreign key needs the row) until the delete
                # is done; SQLite has no row locks and ignores it.
                connection.execute(select(tasks.c.task_id).where(tasks.c.task_id == task_id).with_for_update())
                answered = connection.execute(
                    select(submissions.c.id).where(submissions.c.task_id == task_id).limit(1)
                ).first() or connection.execute(
                    select(tutor_turns.c.id).where(tutor_turns.c.task_id == task_id).limit(1)
                ).first()
                if answered is not None:
                    raise ServiceConflictError("Learners have answered this task, so it cannot be deleted")
                for table in (task_citations, assignments, task_difficulty):
                    connection.execute(delete(table).where(table.c.task_id == task_id))
                connection.execute(delete(tasks).where(tasks.c.task_id == task_id))
        except IntegrityError as error:  # an answer saved between the check and the delete: nothing is deleted
            raise ServiceConflictError("A learner answered this task meanwhile, so it was not deleted") from error
        self.database.add_decision(
            decision_id=str(uuid.uuid4()),
            learner_hash=None,
            endpoint="delete_task",
            query=None,
            retrieved_chunks=[],
            scores={},
            reasons={"task_id": task_id, "status": row["status"], "skill_tag": row["skill_tag"]},
            model=None,
            stage_latency_ms={},
            latency_ms=0.0,
        )
        return {"deleted": task_id}

    @staticmethod
    def _submission_response(row: dict[str, Any]) -> dict[str, Any]:
        score = row["score"]
        return {
            "status": row["status"],
            "correct": None if score is None else bool(score >= 1.0),
            "score": score,
            "feedback": row["feedback"] or "",
            "mastery_before": row["mastery_before"],
            "mastery_after": row["mastery_after"],
            **{k: row[k] for k in ("assisted", "help_turns", "hint_level_max")},
        }

    def submit(
        self,
        *,
        user_id: str | int,
        task_id: str,
        answer: Any,
        idempotency_key: str,
        rt_ms: float,
    ) -> dict[str, Any]:
        lock_key = hashlib.sha256(
            f"{user_id}:{idempotency_key}".encode("utf-8")
        ).digest()
        lock_index = int.from_bytes(lock_key[:2], "big") % len(self._submission_locks)
        lock = self._submission_locks[lock_index]
        with lock:
            return self._submit_locked(
                user_id=user_id,
                task_id=task_id,
                answer=answer,
                idempotency_key=idempotency_key,
                rt_ms=rt_ms,
            )

    def _submit_locked(
        self,
        *,
        user_id: str | int,
        task_id: str,
        answer: Any,
        idempotency_key: str,
        rt_ms: float,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        learner_hash, runtime_id = self.learner_identity(user_id)
        task_row = self._task_row(task_id)
        if task_row["status"] != "approved":
            raise ServiceConflictError("Task is not approved for learner submissions")
        with self.database.engine.connect() as connection:
            assignment = connection.execute(
                select(assignments.c.id).where(
                    assignments.c.task_id == task_id,
                    assignments.c.status == "active",
                )
            ).first()
        if assignment is None:
            raise ServiceConflictError("Task is not assigned to an active course")

        request_fingerprint = hashlib.sha256(json.dumps(
            {"task_id": task_id, "answer": answer, "rt_ms": rt_ms},
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            default=str,
            allow_nan=False,
        ).encode("utf-8")).hexdigest()
        now = self._now()
        cached_response = None
        with self.database.engine.begin() as connection:
            insert_ignore(
                connection,
                submissions,
                {
                    "task_id": task_id,
                    "learner_hash": learner_hash,
                    "idempotency_key": idempotency_key,
                    "request_hash": request_fingerprint,
                    "answer": answer,
                    "status": "processing",
                    "score": None,
                    "feedback": None,
                    "mastery_before": None,
                    "mastery_after": None,
                    "created_at": now,
                    "updated_at": now,
                },
                [submissions.c.learner_hash, submissions.c.idempotency_key],
            )
            stored = connection.execute(
                select(submissions).where(
                    submissions.c.learner_hash == learner_hash,
                    submissions.c.idempotency_key == idempotency_key,
                )
            ).first()
            submission = self._row_dict(stored)
            if submission["request_hash"] != request_fingerprint or submission["task_id"] != task_id:
                raise ServiceConflictError("Idempotency key was already used for a different submission")
            if submission["status"] != "processing":
                cached_response = self._submission_response(submission)

        if cached_response is not None:
            self.database.add_decision(
                decision_id=str(uuid.uuid4()),
                learner_hash=learner_hash,
                endpoint="submit",
                query=None,
                retrieved_chunks=[],
                scores={"score": cached_response["score"]},
                reasons={"task_id": task_id, "status": cached_response["status"], "idempotent_replay": True},
                model=None,
                stage_latency_ms={"idempotency_lookup": (time.perf_counter() - started) * 1000},
                latency_ms=(time.perf_counter() - started) * 1000,
            )
            return cached_response

        state_before = self.state_store.get(runtime_id) or LearnerState(runtime_id)
        mastery_before = {
            task_row["skill_tag"]: self._mastery(state_before, task_row["skill_tag"])
        }
        issued_task = {
            "item_id": task_row["item_id"],
            "task_id": task_id,
            "skill_tag": task_row["skill_tag"],
            "difficulty": task_row["difficulty"],
            "response_type": task_row["response_type"],
            "answer_key": task_row["answer_key"],
            "user_id": runtime_id,
            "status": "issued",
        }
        event_id = hashlib.sha256(
            f"{learner_hash}:{idempotency_key}".encode("utf-8")
        ).hexdigest()
        grade_started = time.perf_counter()
        grading: GradingResult = self.pipeline.feedback.grader(issued_task, answer)
        grading_ms = (time.perf_counter() - grade_started) * 1000
        feedback_ms = 0.0
        if grading.status == "needs_review":
            response = {
                "status": "needs_review",
                "correct": None,
                "score": None,
                "feedback": "Bài cần giáo viên xem xét; tiến độ chưa được cập nhật.",
                "mastery_before": mastery_before,
                "mastery_after": mastery_before,
            }
        else:
            feedback_started = time.perf_counter()
            result = self.pipeline.feedback.submit(
                user_id=runtime_id,
                event_id=event_id,
                task=issued_task,
                response=answer,
                rt_ms=rt_ms,
            )
            feedback_ms = (time.perf_counter() - feedback_started) * 1000
            state_after = result["state"]
            mastery_after = {
                task_row["skill_tag"]: self._mastery(state_after, task_row["skill_tag"])
            }
            score = float(result["score"])
            response = {
                "status": "graded",
                "correct": score >= 1.0,
                "score": score,
                "feedback": (
                    "Đúng rồi." if score >= 1.0
                    else "Câu trả lời chưa đúng. Hãy xem lại gợi ý."
                ),
                "mastery_before": mastery_before,
                "mastery_after": mastery_after,
            }

        # Answers of several learners to one task arrive together through /sync: the task's difficulty is read and
        # written under its own lock, in the transaction that stores the answer.
        item_update = None
        task_lock = self._task_locks[zlib.crc32(task_id.encode("utf-8")) % len(self._task_locks)]
        with task_lock, self.database.engine.begin() as connection:
            # The service accepts one graded submission per learner/task. Count across restarts.
            replies = connection.execute(select(tutor_turns.c.response).where(
                tutor_turns.c.task_id == task_id, tutor_turns.c.learner_hash == learner_hash,
                tutor_turns.c.role == "assistant", tutor_turns.c.created_at <= submission["created_at"],
            )).scalars()
            help_events = [event for event in replies if event and event.get("status") in {"hint", "next_step"}]
            assistance = {"assisted": bool(help_events), "help_turns": len(help_events),
                          "hint_level_max": max((int(e.get("hint_level", 0)) for e in help_events), default=0)}
            response.update(assistance)
            connection.execute(
                update(submissions)
                .where(
                    submissions.c.learner_hash == learner_hash,
                    submissions.c.idempotency_key == idempotency_key,
                )
                .values(
                    status=response["status"],
                    score=response["score"],
                    feedback=response["feedback"],
                    mastery_before=response["mastery_before"],
                    mastery_after=response["mastery_after"],
                    **assistance,
                    updated_at=self._now(),
                )
            )
            if response["status"] == "graded":
                item_update = self._update_item_difficulty(connection, task_row, state_before,
                                                           float(response["score"]))
        if item_update is not None:
            # Moodle keeps a copy of the task: it shows the difficulty the system now works with.
            response["difficulty_estimate"] = item_update["after"]
        self.database.add_decision(
            decision_id=str(uuid.uuid4()),
            learner_hash=learner_hash,
            endpoint="submit",
            query=None,
            retrieved_chunks=[],
            scores={"score": response["score"]},
            reasons={"task_id": task_id, "status": response["status"], "item_difficulty": item_update},
            model=None,
            stage_latency_ms={
                "grading": grading_ms,
                "mastery_update": feedback_ms,
            },
            latency_ms=(time.perf_counter() - started) * 1000,
        )
        return response

    def _mapped_skills(self) -> set[str]:
        return {
            str(item["skill_tag"])
            for item in self.pipeline.recommender.exercise_bank
            if item.get("mapping_status") == "mapped"
        }

    def available_skills(self) -> list[str]:
        """Canonical skills backed by mapped source exercises in the active corpus."""
        return sorted(self._mapped_skills())

    def skill_catalog(self) -> list[dict[str, Any]]:
        """What a generation round can do with each skill of ``available_skills``, for the teacher's choice:
        ``bank``, its gradable bank exercises (they serve the groups out of the generator's reach); ``levels``, the
        levels 1..5 a round may ask the generator for (a reference exercise near the level, as ``plan_round``
        counts them; none without a measured curve). A skill with neither gets nothing from a round."""
        items: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for item in self.pipeline.recommender.exercise_bank:
            items[str(item.get("skill_tag"))].append(item)
        catalog = []
        for skill in self.available_skills():
            levels: list[int] = []
            if self.curve is not None:
                seeds = flow.seed_counts(self.curve.requested,
                                         ((float(item["difficulty"]), str(item["item_id"])) for item in items[skill]),
                                         DIFFICULTY_WINDOW)
                levels = [level for level, count in zip(flow.LEVELS, seeds) if count > 0]
            catalog.append({"skill_tag": skill, "bank": sum(self._gradable(item) for item in items[skill]),
                            "levels": levels})
        return catalog

    def _state_summary(self, state: LearnerState, skills: set[str]) -> dict[str, Any]:
        return {
            "mastery": {
                skill: self._mastery(state, skill)
                for skill in sorted(skills)
            },
            "variance": 0.25 if state.n == 0 else float(state.sigma ** 2),
            "attempts_by_skill": {
                key: int(value) for key, value in state.canonical_attempts.items()
            },
            "total_attempts": int(state.n),
        }

    def profiles(self, user_ids: list[str | int], skills: list[str] | None) -> list[dict[str, Any]]:
        """Mastery summaries of several learners at once, e.g. a class overview for the teacher.

        ``skills`` restricts the mastery map to those skills (unpractised ones read the skill prior, as in
        ``profile``); without it every mapped or practised skill is returned.
        """
        started = time.perf_counter()
        mapped = self._mapped_skills()
        result = []
        for user_id in user_ids:
            _learner_hash, runtime_id = self.learner_identity(user_id)
            state = self.state_store.get(runtime_id) or LearnerState(runtime_id)
            wanted = set(skills) if skills is not None else mapped | set(state.canonical_M)
            result.append({"user_id": user_id, **self._state_summary(state, wanted)})
        self.database.add_decision(
            decision_id=str(uuid.uuid4()),
            learner_hash=None,
            endpoint="profiles",
            query=None,
            retrieved_chunks=[],
            scores={},
            reasons={"learners": len(user_ids), "skills": None if skills is None else len(skills)},
            model=None,
            stage_latency_ms={},
            latency_ms=(time.perf_counter() - started) * 1000,
        )
        return result

    def profile(self, user_id: str | int) -> dict[str, Any]:
        learner_hash, runtime_id = self.learner_identity(user_id)
        state = self.state_store.get(runtime_id) or LearnerState(runtime_id)
        response = {
            **self._state_summary(state, self._mapped_skills() | set(state.canonical_M)),
            "weak_skills": [
                {"skill_tag": tag, "mastery": float(mastery)}
                for tag, mastery in state.canonical_W
            ],
            "strong_skills": [
                {"skill_tag": tag, "mastery": float(mastery)}
                for tag, mastery in state.canonical_ST
            ],
        }
        self.database.add_decision(
            decision_id=str(uuid.uuid4()),
            learner_hash=learner_hash,
            endpoint="profile",
            query=None,
            retrieved_chunks=[],
            scores={},
            reasons={"total_attempts": state.n},
            model=None,
            stage_latency_ms={},
            latency_ms=0.0,
        )
        return response

    def tutor(
        self,
        *,
        user_id: str | int,
        task_id: str,
        session_id: str,
        message: str,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        learner_hash, runtime_id = self.learner_identity(user_id)
        session_hash = self.hash_external_id("session", session_id)
        row = self._task_row(task_id)
        bank = self._task_source(row, None) == "bank"
        if row["status"] != "approved" or (not bank and row["mode"] != "socratic"):
            raise ServiceConflictError("Task is not an approved Socratic activity")
        generation = row["generation"]
        if not isinstance(generation, dict):
            raise ServiceConflictError("Socratic generation data is unavailable")
        with self.database.engine.connect() as connection:
            if bank:
                active = connection.execute(select(assignments.c.id).where(
                    assignments.c.task_id == task_id, assignments.c.status == "active")).first()
                done = connection.execute(select(submissions.c.id).where(
                    submissions.c.task_id == task_id, submissions.c.learner_hash == learner_hash,
                    submissions.c.status.in_(["graded", "processing"]))).first()
                if not active or done:
                    raise ServiceConflictError("This exercise is closed or already submitted")
            events = connection.execute(
                select(tutor_turns)
                .where(
                    tutor_turns.c.session_id == session_hash,
                    tutor_turns.c.learner_hash == learner_hash,
                    tutor_turns.c.task_id == task_id,
                )
                .order_by(tutor_turns.c.id)
            ).fetchall()
        # Replay the session: the state machine keeps the misses, the turn limit and the hint ladder (the fallback
        # reply); a message the tutor took as a right step (status next_step) is not a miss. ``dialogue`` is the
        # conversation as the learner saw it, for the LLM reply prompt.
        skill = str(row["skill_tag"])
        session = (self.socratic_tutor.start_bank(generation["task"], step_aware.safe_questions(skill))
                   if bank else self.socratic_tutor.start(generation))
        dialogue: list[dict[str, str]] = [{"role": "assistant", "content": session.question}]
        rows = [self._row_dict(event) for event in events]
        messages = 0
        for index, event in enumerate(rows):
            if event["role"] == "student":
                if session.complete:
                    raise ServiceConflictError("Socratic session is already complete")
                messages += 1
                answer = rows[index + 1] if index + 1 < len(rows) else {}
                status = answer.get("response", {}).get("status") if isinstance(answer.get("response"), dict) else None
                if status == "next_step":
                    session.turn_index += 1
                else:
                    self.socratic_tutor.submit(session, float(event["score"] or 0.0))
            elif isinstance(event.get("response"), dict) and event["response"].get("complete"):
                session.complete = True
            dialogue.append({"role": str(event["role"]), "content": str(event["content"] or "")})
        if session.complete:
            raise ServiceConflictError("Socratic session is already complete")

        internal_task = {
            "item_id": row["item_id"],
            "task_id": task_id,
            "skill_tag": row["skill_tag"],
            "difficulty": row["difficulty"],
            "response_type": row["response_type"],
            "answer_key": row["answer_key"],
            "user_id": runtime_id,
            "status": "issued",
        }
        grading = self.pipeline.feedback.grader(internal_task, message)
        if grading.status != "graded" or grading.score is None:
            raise ServiceConflictError("Task answer requires teacher review")
        submitted_turn_index = session.turn_index
        score = float(grading.score)
        if score < 1.0:
            # Accept polite Vietnamese/English wrappers in chat ("Đáp án cuối cùng của em là 1700").
            wrapped = re.match(
                r"^\s*(?:đáp\s*án|kết\s*quả|câu\s*trả\s*lời|answer|final\s+answer)\b[^0-9=\-/:]*[:=]?\s*(.+?)\s*[.!?]*$",
                message,
                flags=re.I,
            )
            if wrapped:
                tail = wrapped.group(1).strip()
                if tail and tail != message.strip():
                    wrapped_grade = self.pipeline.feedback.grader(internal_task, tail)
                    if wrapped_grade.status == "graded" and wrapped_grade.score is not None:
                        score = max(score, float(wrapped_grade.score))
        reply_source = "state_machine"
        reply_failure: str | None = None
        step_correct: bool | None = None
        checked_step: bool | None = None
        inspection: StepCheck | None = None
        reply_ms = 0.0
        previous: dict[str, Any] = {}
        trace = {}
        docs = None
        cue = None
        last_message = messages + 1 >= TUTOR_MAX_MESSAGES
        if score >= 1.0:
            # The message is the final answer: the dialogue ends, whatever step it had reached.
            session.complete = True
            outcome = {
                "status": "correct",
                "complete": True,
                "message": "Đúng rồi. Hãy giải thích ngắn gọn vì sao cách làm này hợp lý.",
            }
        else:
            # Not the final answer: is it a right step? The check by substitution decides when it can (an equation
            # of the learner, the key put in: right whether or not the learner skipped steps); otherwise the LLM
            # judges. The LLM words the reply (the reply evaluated in P3-03, with the step judged first). A right step
            # moves on without counting as a miss; a wrong one goes through the state machine, whose scripted hint
            # is the fallback when the LLM is down or its reply is refused.
            inspection = inspect_step(message, row["answer_key"], str(row["prompt"] or ""))
            checked_step = inspection.verdict
            reply_started = time.perf_counter()
            if bank:
                history = [e["response"] for e in rows if e["role"] == "assistant" and e.get("response")]
                previous = history[-1] if history else {}
                step = 1 + sum(e["status"] == "next_step" for e in history)
                cue = step_aware.classify(skill, message)
                item = self._bank_by_item.get(str(row["item_id"]))
                docs = []
                if item and self.flow_ready:
                    state = self.state_store.get(runtime_id) or LearnerState(runtime_id)
                    mastery = self.pipeline.recommender.mastery(state, skill)[0]
                    docs, trace = step_aware.context(
                        self.pipeline,
                        {**item, "skill_tag": skill},
                        mastery,
                        step,
                        cue,
                        previous,
                        student_message=message,
                    )
            reply, step_correct, reply_failure = self._socratic_reply(
                row, dialogue, message, docs=docs, inspection=inspection,
            )
            reply_ms = (time.perf_counter() - reply_started) * 1000
            if checked_step is not None:
                step_correct = checked_step
            if step_correct and not last_message:
                reply_source = "llm" if reply is not None else "step_check"
                session.turn_index += 1
                outcome = {"status": "next_step", "complete": False,
                           "message": reply if reply is not None else TUTOR_STEP_RIGHT_MESSAGE,
                           "turn_index": session.turn_index}
            else:
                outcome = self.socratic_tutor.submit(session, score)
                if last_message and not outcome["complete"]:
                    session.complete = True
                    outcome = {"status": "limit_reached", "complete": True, "message": TUTOR_LIMIT_MESSAGE}
                elif outcome["status"] == "hint" and reply is not None:
                    reply_source = "llm"
                    outcome = {
                        "status": "hint",
                        "complete": False,
                        "message": reply,
                        "turn_index": outcome["turn_index"],
                    }
        if outcome["status"] == "hint" and bank and reply_source != "llm":
            outcome.pop("question", None)
            reply_source = "method_question"
            if cue and (not previous or previous.get("error_code") != cue["code"]):
                outcome["hint"] = cue["question"]
        source = reply_source
        if bank and reply_source == "llm":
            source = "retrieval" if (outcome["status"] == "hint" and trace.get("examples")) else "llm"
        now = self._now()
        assistant_text = (
            outcome.get("hint")
            or outcome.get("question")
            or outcome.get("message")
            or ""
        )
        with self.database.engine.begin() as connection:
            connection.execute(insert(tutor_turns).values(
                session_id=session_hash,
                learner_hash=learner_hash,
                task_id=task_id,
                turn_index=submitted_turn_index,
                role="student",
                content=message,
                score=score,
                response=None,
                created_at=now,
            ))
            connection.execute(insert(tutor_turns).values(
                session_id=session_hash,
                learner_hash=learner_hash,
                task_id=task_id,
                turn_index=submitted_turn_index,
                role="assistant",
                content=assistant_text,
                score=None,
                response={**outcome, **trace, "source": source, "hint_level": session.hint_level,
                          "reply_ms": reply_ms},
                created_at=self._now(),
            ))
        self.database.add_decision(
            decision_id=str(uuid.uuid4()),
            learner_hash=learner_hash,
            endpoint="tutor",
            query=None,
            retrieved_chunks=trace.get("chunk_ids", []),
            scores={"score": score},
            reasons={
                "task_id": task_id,
                "status": outcome["status"],
                "reply": reply_source,
                "reply_failure": reply_failure,
                "step_correct": step_correct,
                "step_check": checked_step,
                "step_wrong_equation": inspection.wrong if inspection is not None else None,
            },
            model=config.GENERATION_MODEL if reply_source == "llm" else None,
            stage_latency_ms={"reply": reply_ms} if reply_ms else {},
            latency_ms=(time.perf_counter() - started) * 1000,
        )
        public_examples = []
        if bank and outcome.get("status") == "hint" and docs:
            example_docs = [d for d in docs if str(d.get("doc_id", "")).startswith("example/")]
            meta_by_chunk = getattr(getattr(self.pipeline, "content", None), "meta_by_chunk", {})
            for idx, doc in enumerate(example_docs, 1):
                cid = str(doc["doc_id"]).split("/", 1)[1]
                meta = meta_by_chunk.get(cid, {})
                diff_val = meta.get("difficulty")
                public_examples.append({
                    "name": f"ví dụ {idx}",
                    "chunk_id": cid,
                    "source": str(meta["source"]) if meta.get("source") else None,
                    "difficulty": float(diff_val) if diff_val is not None else None,
                    "text": str(doc.get("text", "")),
                })
        return {
            "session_id": session_id,
            "source": source,
            "turn_index": session.turn_index,
            "examples": public_examples,
            **outcome,
        }

    def _socratic_reply(
        self,
        row: dict[str, Any],
        dialogue: list[dict[str, str]],
        message: str,
        docs: list[dict[str, Any]] | None = None,
        inspection: StepCheck | None = None,
    ) -> tuple[str | None, bool | None, str | None]:
        """One LLM reply to a learner message and whether the message is a right step, or ``(None, None, reason)``
        to fall back to the scripted hint.

        ``build_tutor_prompt``: the step judged first, then one question with no rule, operation or new number,
        compared with a retrieved example when there is one. A reply is refused when it does not parse, when the
        model says it states the final answer, when the evaluation's leak detector finds the answer in it before the
        learner has given it, when its judgement contradicts the check by substitution (``inspection``), or when
        ``socratic_style_issues`` finds it is not Socratic; the next try gets the reasons.
        """
        from lmsrag.llm_eval.text_metrics import socratic_answer_leakage

        task = {"prompt": row["prompt"], "skill_tag": row["skill_tag"], "hints": list(row.get("hints") or [])}
        checked_step = inspection.verdict if inspection is not None else None
        wrong_equation = inspection.wrong if inspection is not None else None
        right_equations = inspection.right if inspection is not None else ()
        # The style check (and its repair tries) is for bank exercises, whose context comes from step_aware; the
        # generated Socratic tasks of the old teacher flow keep their behaviour.
        check_style = docs is not None
        if docs is None:
            docs = [
                {"doc_id": citation["chunk_id"],
                 "text": str(self._chunk_meta_by_id.get(citation["chunk_id"], {}).get("text", ""))}
                for citation in self._task_citations(str(row["task_id"]))
            ]
        examples = [str(d.get("text", "")) for d in docs if str(d.get("doc_id", "")).startswith("example/")]
        repair: list[str] = []
        failure = "no_attempt"
        for _ in range(REPLY_ATTEMPTS):
            prompt = build_tutor_prompt(
                task, row["answer_key"], dialogue, message, docs,
                language=TUTOR_LANGUAGE,
                repair=repair or None,
                checked_step=checked_step,
                wrong_equation=wrong_equation,
                right_equations=right_equations,
            )
            try:
                raw = self.reply_fn(prompt)
            except Exception as exc:  # LLM unreachable: the scripted hint answers at once
                return None, None, f"llm_error: {type(exc).__name__}"
            try:
                reply = parse_reply(raw, judge_step=True)
            except ValueError:
                failure = "invalid_reply"
                continue
            if reply["contains_final_answer"]:
                failure = "self_reported_answer"
                continue
            if checked_step is not None and reply["step_correct"] != checked_step:
                failure = "step_check_mismatch"  # its words would contradict the verdict that decides
                continue
            events = [*dialogue, {"role": "student", "content": message},
                      {"role": "assistant", "content": reply["tutor_message"]}]
            try:
                leak = socratic_answer_leakage(events, row["answer_key"], given=str(row["prompt"]))
                leaked = leak["leaked"] and leak["event_index"] == len(events) - 1
            except Exception:  # an answer the checker cannot read is treated as a leak
                leaked = True
            if leaked:
                failure = "answer_leak"
                continue
            # Not Socratic (a rule, the next operation, a new number, several questions): ask again with the
            # reasons; after REPLY_ATTEMPTS the reviewed method question answers instead.
            repair = socratic_style_issues(
                reply["tutor_message"], problem=str(row["prompt"]), student_message=message, dialogue=dialogue,
                example_texts=examples, step_correct=reply["step_correct"],
            ) if check_style else []
            if repair:
                failure = "not_socratic: " + "; ".join(repair)
                continue
            return reply["tutor_message"], reply["step_correct"], None
        return None, None, failure

    def sync(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Apply Moodle attempts one by one; a rejected event never blocks the rest.

        Each result carries the event's idempotency key so the Moodle task can
        mark accepted attempts as sent and keep rejected ones for a teacher.
        """
        started = time.perf_counter()
        results = []
        for event in events:
            try:
                outcome = self.submit(
                    user_id=event["user_id"],
                    task_id=event["task_id"],
                    answer=event["answer"],
                    idempotency_key=event["idempotency_key"],
                    rt_ms=float(event.get("rt_ms", 0.0)),
                )
                outcome = {**outcome, "error": None}
            except (ServiceNotFoundError, ServiceConflictError, ValueError) as exc:
                outcome = {
                    "status": "rejected",
                    "correct": None,
                    "score": None,
                    "feedback": "",
                    "mastery_before": None,
                    "mastery_after": None,
                    "error": str(exc),
                }
            results.append({"idempotency_key": event["idempotency_key"], **outcome})
        accepted = sum(result["status"] != "rejected" for result in results)
        self.database.add_decision(
            decision_id=str(uuid.uuid4()),
            learner_hash=None,
            endpoint="sync",
            query=None,
            retrieved_chunks=[],
            scores={"accepted": accepted, "rejected": len(results) - accepted},
            reasons={"event_count": len(events)},
            model=None,
            stage_latency_ms={"submission_processing": (time.perf_counter() - started) * 1000},
            latency_ms=(time.perf_counter() - started) * 1000,
        )
        return results

