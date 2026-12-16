"""Request and response models for the Moodle-facing REST API."""
from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, StringConstraints, model_validator

ExternalId = StrictStr | StrictInt


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RecommendRequest(APIModel):
    user_id: ExternalId
    skill_tag: str | None = Field(default=None, min_length=1, max_length=200)
    k: int = Field(default=5, ge=1, le=50)


ZpdBand = Literal["in", "near", "stretch", "easy", "hard"]


class RecommendationReason(APIModel):
    mastery: float
    p_hat: float
    zpd_score: float
    zpd_band: ZpdBand
    cf_score: float | None = None
    cold_start: bool


class Citation(APIModel):
    chunk_id: str
    source: str


class RecommendedTask(APIModel):
    item_id: str
    skill_tag: str
    prompt: str
    difficulty: float
    response_type: str
    score: float
    reason: RecommendationReason
    citations: list[Citation]


class RecommendResponse(APIModel):
    recommendations: list[RecommendedTask]


class GenerateRequest(APIModel):
    teacher_id: ExternalId
    course_id: ExternalId
    skill_tag: str = Field(min_length=1, max_length=200)
    difficulty: float = Field(ge=0.0, le=1.0)
    count: int = Field(default=1, ge=1, le=10)
    mode: Literal["practice", "socratic"] = "practice"
    subject: str = Field(default="Mathematics", min_length=1, max_length=100)
    grade: str | None = Field(default=None, min_length=1, max_length=100)


class TaskCitation(APIModel):
    """A retrieved chunk the task is grounded on (Layer 3). ``text`` is a short excerpt for the
    teacher's review; worked examples carry their solution, so a learner page shows only the
    source and topic."""
    chunk_id: str
    doc_id: str
    source: str
    topic_label: str | None = None
    content_type: str | None = None
    text: str = ""


TaskSource = Literal["bank", "generated"]


class TaskPublic(APIModel):
    task_id: str
    item_id: str
    skill_tag: str
    difficulty: float
    # bank: an exercise of the bank in the class pool; generated: written by the LLM (or the teacher). A generated
    # task's difficulty_estimate starts at the generator curve and moves with every graded answer (Tầng 6).
    source: TaskSource = "generated"
    difficulty_estimate: float | None = None
    answers: int = 0
    prompt: str
    response_type: str
    hints: list[str]
    personalization_reason: str
    supporting_doc_ids: list[str]
    tutor_turn: dict[str, Any] | None = None
    # hidden: a bank exercise the teacher took out of the class pool (review action hide; show puts it back)
    # closed: a bank exercise whose topic was closed by the teacher
    status: Literal["draft", "needs_review", "approved", "rejected", "hidden", "closed"]
    mode: Literal["practice", "socratic"] = "practice"
    citations: list[TaskCitation] = Field(default_factory=list)


class TaskResponse(APIModel):
    task: TaskPublic


class RecommendationSelection(APIModel):
    user_id: ExternalId
    course_id: ExternalId
    view_id: str = Field(min_length=16, max_length=64)
    task_id: str = Field(min_length=1, max_length=64)


class RankTasksRequest(APIModel):
    """Rank tasks of a course (approved, assigned) for one learner with the Layer 4 hybrid score."""
    user_id: ExternalId
    course_id: ExternalId | None = None
    view_id: str | None = Field(default=None, min_length=16, max_length=64)
    task_ids: list[Annotated[str, StringConstraints(min_length=1, max_length=64)]] = Field(
        min_length=1, max_length=2000,
    )
    k: int = Field(default=3, ge=1, le=2000)


class TaskRankReason(APIModel):
    """Why a task got its place. v2 orders by p_hat alone, so its CF, semantic and profile terms are null."""
    source: TaskSource = "generated"
    mastery: float
    mastery_source: str
    delta: float
    zpd_score: float
    zpd_band: ZpdBand
    p_hat: float
    cf_score: float | None = None
    semantic_score: float | None = None
    profile_score: float | None = None
    cold_start: bool


class RankedTask(APIModel):
    task_id: str
    skill_tag: str
    difficulty: float
    score: float
    reason: TaskRankReason


class RankTasksResponse(APIModel):
    ranked: list[RankedTask]
    skipped: list[str]


class ProfilesRequest(APIModel):
    user_ids: list[ExternalId] = Field(min_length=1, max_length=500)
    skills: list[Annotated[str, StringConstraints(min_length=1, max_length=200)]] | None = Field(
        default=None, max_length=200,
    )


class LearnerSummary(APIModel):
    user_id: ExternalId
    mastery: dict[str, float]
    attempts_by_skill: dict[str, int]
    total_attempts: int
    variance: float


class ProfilesResponse(APIModel):
    profiles: list[LearnerSummary]


class TopicRequest(APIModel):
    teacher_id: ExternalId
    course_id: ExternalId
    skill_tag: str = Field(min_length=1, max_length=200)


class TopicResponse(APIModel):
    tasks: list[TaskPublic]
    closed_ids: list[str]


class RoundPlanRequest(APIModel):
    """A generation round for one skill of a course (lmsrag.service.flow): the class is the learners listed."""
    course_id: ExternalId
    skill_tag: str = Field(min_length=1, max_length=200)
    user_ids: list[ExternalId] = Field(min_length=1, max_length=500)
    tasks_per_group: int = Field(default=5, ge=1, le=10)


class RoundRequest(RoundPlanRequest):
    teacher_id: ExternalId
    mode: Literal["practice", "socratic"] = "practice"
    subject: str = Field(default="Mathematics", min_length=1, max_length=100)


class RoundGroup(APIModel):
    learners: int
    d_star: float
    action: Literal["generate", "bank", "none"]
    reason: Literal["in_reach", "out_of_reach", "no_curve", "no_bank", "no_source"]
    level: int | None = None
    requested_difficulty: float | None = None
    expected_difficulty: float | None = None
    count: int


class GeneratorCurvePublic(APIModel):
    model: str
    levels: list[int]
    requested: list[float]
    expected: list[float]


class RoundPlan(APIModel):
    skill_tag: str
    generator: str
    curve: GeneratorCurvePublic | None
    band: list[float]
    need: int
    class_size: int
    lacking: int
    pool_bank: int
    pool_generated: int
    seeds_per_level: list[int]  # reference exercises per level 1..5 the generator can rewrite (empty: no curve)
    groups: list[RoundGroup]
    to_generate: int


class RoundPlanResponse(APIModel):
    plan: RoundPlan


class GenerateResponse(APIModel):
    tasks: list[TaskPublic]


class RoundResponse(APIModel):
    """The plan, then every bank task of the class pool for the skill and the tasks generated in this round."""
    plan: RoundPlan
    tasks: list[TaskPublic]


class TaskEdit(APIModel):
    prompt: str | None = Field(default=None, min_length=1, max_length=10000)
    hints: list[str] | None = Field(default=None, max_length=10)
    personalization_reason: str | None = Field(default=None, max_length=2000)
    answer_key: str | None = Field(default=None, max_length=2000)


class ReviewRequest(APIModel):
    # approve, edit, reject: a generated task waiting for review; hide, show: a bank exercise of the class pool
    action: Literal["approve", "edit", "reject", "hide", "show"]
    edit: TaskEdit | None = None

    @model_validator(mode="after")
    def validate_edit(self) -> "ReviewRequest":
        if self.action == "edit" and self.edit is None:
            raise ValueError("edit details are required when action is edit")
        if self.action != "edit" and self.edit is not None:
            raise ValueError("edit details are only valid when action is edit")
        return self


class ReviewResponse(APIModel):
    task: TaskPublic


class DeleteTaskResponse(APIModel):
    deleted: str


class ReviewDetailsResponse(APIModel):
    answer_key: str | None


class SubmitRequest(APIModel):
    user_id: ExternalId
    task_id: str = Field(min_length=1, max_length=64)
    answer: Any
    idempotency_key: str = Field(min_length=1, max_length=200)
    rt_ms: float = Field(default=0.0, ge=0.0)


class SubmitResponse(APIModel):
    assisted: bool | None = None
    help_turns: int | None = None
    hint_level_max: int | None = None
    status: Literal["graded", "needs_review", "processing"]
    correct: bool | None
    score: float | None
    feedback: str
    mastery_before: dict[str, float] | None = None
    mastery_after: dict[str, float] | None = None
    # A generated task's difficulty estimate after this answer (item-side Elo); None for a bank exercise.
    difficulty_estimate: float | None = None


class ProfileResponse(APIModel):
    mastery: dict[str, float]
    variance: float
    attempts_by_skill: dict[str, int]
    weak_skills: list[dict[str, Any]]
    strong_skills: list[dict[str, Any]]
    total_attempts: int


class TutorRequest(APIModel):
    user_id: ExternalId
    task_id: str = Field(min_length=1, max_length=64)
    session_id: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=4000)


class TutorExample(APIModel):
    """A retrieved outside worked example returned alongside a Socratic hint for learner comparison."""
    name: str
    chunk_id: str
    source: str | None = None
    difficulty: float | None = None
    text: str


class TutorResponse(APIModel):
    source: str | None = None
    session_id: str
    status: str
    complete: bool
    turn_index: int
    question: str | None = None
    hint: str | None = None
    message: str | None = None
    examples: list[TutorExample] = Field(default_factory=list)


class SyncEvent(APIModel):
    user_id: ExternalId
    task_id: str = Field(min_length=1, max_length=64)
    answer: Any
    idempotency_key: str = Field(min_length=1, max_length=200)
    rt_ms: float = Field(default=0.0, ge=0.0)


class SyncRequest(APIModel):
    events: list[SyncEvent] = Field(max_length=500)


class SyncResult(APIModel):
    assisted: bool | None = None
    help_turns: int | None = None
    hint_level_max: int | None = None
    idempotency_key: str
    status: Literal["graded", "needs_review", "processing", "rejected"]
    correct: bool | None
    score: float | None
    feedback: str
    mastery_before: dict[str, float] | None = None
    mastery_after: dict[str, float] | None = None
    difficulty_estimate: float | None = None
    error: str | None = None


class SyncResponse(APIModel):
    accepted: int
    rejected: int
    results: list[SyncResult]


class HealthResponse(APIModel):
    status: Literal["ok"]
    models: str  # "v2" (final-config models) or "v1" (SERVICE_MODELS=v1)


class SkillInfo(APIModel):
    skill_tag: str
    bank: int  # gradable bank exercises (numeric key): they serve the groups out of the generator's reach
    levels: list[int]  # levels 1..5 a round may ask the generator for; empty without a measured curve


class SkillsResponse(APIModel):
    skills: list[str]
    catalog: list[SkillInfo] = Field(default_factory=list)  # one entry per skill of ``skills``, same order
