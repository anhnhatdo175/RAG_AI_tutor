"""Exploratory class experiments on simulated learners (C6, C6b). All numbers they write are simulation results.

    python -m lmsrag.sim.classes --world final                                   # C6, section class_groups
    python -m lmsrag.sim.classes --world tune --section class_flow --tune-item   # C6b: choose item_elo on world 2027
    python -m lmsrag.sim.classes --world final --section class_flow              # C6b
    python -m lmsrag.sim.classes --world final --section class_calibration       # C6c
    ... --junyi-targets reports/tables/a6_sim_calibration.csv                    # machines that cannot read the parquet

C6 (section ``class_groups``, 10/12/2026, after H6, not pre-registered). The service generates tasks for a class at
the level the teacher picks, then ranks the approved tasks for each learner by p_hat (Chương 3). Proposal B lets the
system suggest the levels: per learner the difficulty d* at which p_hat = 0.7, the class cut into G groups, K tasks per
group, the teacher approves, and each learner then gets the approved task with p_hat nearest 0.7. How much ZPD hit rate
does generating per group lose against generating per learner, how much does it gain over one level for the whole
class, and how much rests on the generator keeping the requested difficulty?

C6b (section ``class_flow``, 10/12/2026, after C6, not pre-registered): the flow proposed from C6. (a) Bank first: the
class pool starts with the whole bank and a session generates only for the learners who lack tasks. (b) Tầng 6 also
updates the system's difficulty of a task from the answers to it. (c) How often to generate. (d), added after the
trial run on world 2027: the system knows the generator's mean difficulty curve (``generator_curve`` below).

C6c (section ``class_calibration``, 11/12/2026, after C6b, not pre-registered): a calibration phase at cold start. The
first ``calibration.turns`` answers of a learner go to the task with p_hat nearest ``calibration.target`` (0.5, where
an answer tells the most about theta), the rest to the task nearest 0.7. Does a better theta_hat later pay for the
calibration turns spent outside the ZPD?

World. The H6 world (items, true parameters, learners, learning rules) plus generated items: for every skill a grid of
requested difficulties with ``copies`` items per point, typed answers (g = 0.02, s = 0.05), a_i ~ LogNormal(0, 0.3)
from a stream of their own. Their public ``difficulty`` is the requested one: the system believes the generator, as
the service does (the generator writes the target into the task). Their true difficulty is the requested one
(``exact``) or what qwen3:8b did on the human difficulty sheet (``observed``: mean rating = intercept + slope x
requested level on the raters' rubric, fitted on ``d_difficulty_eval``, 100 tasks, mean of two raters; put on bank
levels through ``scale``; true level = that + N(0, resid_sd) bank levels, clipped to [1, 5]), mapped to b by the
world's own difficulty -> b map. Level <-> difficulty: piecewise linear through the median bank difficulty of each
level. Generated items leave mu_k, the learners and the mastery reference item unchanged.

``scale`` (fixed 11/12/2026, ``lmsrag.service.flow.rubric_scale``): the raters' 1-5 rubric is absolute and the bank's
levels are quintiles of the corpus, so a rating is not a bank level (a level-5 bank exercise rates about 3.1).
rating = scale.intercept + scale.slope x bank level, fitted on the P1-06 bank exercises (Khan, GSM8K). Without
``scale`` the rating is read as a bank level, as C6 and C6b did before the fix.

``kind: curve`` (added 11/12/2026): the generator the service runs, qwen3-32b with C3 prompts (H7 v2). Its mean bank
level per requested level 1..5 is ``bank_level`` of ``lmsrag/data/service/generator_curves.json`` (judge ratings put on
the human scale, then on bank levels), piecewise linear in between; the spread per level is the sd of those ratings
(rubric points, read as bank levels as for ``observed``).

Classes. ``class_size`` consecutive learners form a class and practise one skill for ``turns`` turns in sessions of
``session_turns``. ``class_skill: majority_unmastered`` draws the skill with the seed among the skills that fewer than
half of the class have mastered before turn 1 (true parameters, set-up only, as H6's ``uniform_unmastered``); learners
who have mastered it stay in the class, as they would in a real one. A session starts with the policy's plan (the
teacher's generation round); then every learner answers ``session_turns`` tasks chosen among those the plan made
available to it.

System side (every policy but ``fixed`` and the references): the learner model of ProposedPolicy (P2-08) with the
parameters H6 used, updated online: theta_hat by Elo, b_hat = scale * logit(difficulty), p_hat = sigmoid(theta_hat -
b_hat), d*(theta_hat) solves p_hat = target. A learner gets the available task with p_hat nearest target, plus
repeat_penalty per earlier showing of it to that learner (ProposedPolicy's choice rule). b_hat lives in one table per
class (``Beliefs``), so every pool of the class sees the same value.

Policies (``policies`` of a section):

- ``fixed``: H6's baseline, a random level-3 bank item;
- ``bank``: the system picks from the whole bank of the skill, nothing generated (H6's proposed, on classes);
- ``groups``: each session the class is sorted by theta_hat and cut into ``groups`` groups of equal size; per group K
  tasks at d*(median theta_hat of the group), or at ``difficulty`` when the spec sets one (a level the teacher picks
  without data). ``source: bank``: the K bank items nearest d* (a variant of a bank item is as hard as the item);
  ``source: gen``: K new generated items at the grid point nearest d*. Every task of the class pool is open to every
  learner of the class (the service ranks all approved tasks of a course);
- ``individual``: K generated tasks per learner per session at its own d*. ``pool: class`` puts them in the class pool
  like the other policies (learners asking for the same grid point get the same copies: the system cannot tell copies
  of one grid point apart); ``pool: own`` keeps them for that learner only.

Options of ``groups`` (C6b; all off by default, so C6 is unchanged):

- ``pool_bank: true``: the class pool starts with every bank item of the skill;
- ``trigger: gap``: a round generates only for the learners with fewer than ``session_turns`` unseen tasks whose p_hat
  is in ``zpd_band``; they are sorted by theta_hat and cut into min(groups, ceil(lacking x groups / class size))
  groups, so a few lacking learners make one group;
- ``item_update``: after each answer the task's b_hat moves by Elo on the item side, b_hat -= max(k_min, k0 / (1 +
  n_i)) (y - p_hat), n_i the answers to it so far in the class (``bank`` takes this option too). ``generated``: only
  generated tasks; ``all``: every task. ``item_elo: {k0, k_min}`` of the section, chosen on world 2027 with
  ``--tune-item`` (highest mean ZPD hit rate over the three rules and ``item_tuning.policies``; ties: first in grid
  order);
- ``generator_curve: true`` (added after the C6b trial run on world 2027): the system knows the generator's mean true
  difficulty at each requested grid point (``generator_curves``; what H7d would measure, here without measurement
  error). A group asks for the grid point whose mean true difficulty is nearest d*, a new task starts from that mean
  rather than from the request, and a group gets nothing when no grid point comes within ``curve_tolerance`` of d*
  (the bank has to serve it);
- ``session_turns``, ``tasks_per_group``: per-policy values of the section's settings.

Option of ``bank``, ``groups`` and ``individual`` (C6c; off by default): ``calibration: {turns, target}``, the choice
rule aims at ``target`` instead of 0.7 for a learner's first ``turns`` answers. Generation rounds keep d* at 0.7.

References, not policies: ``oracle`` (true P nearest 0.7 among the bank, or the bank plus one exact item per grid
point). Metrics per learner as in ``run.py``, plus ``believed_hit_rate`` (share of turns whose task the system's p_hat
put in ``zpd_band``), ``generated_per_class`` (generated tasks the teacher approves per class over all turns),
``generation_rounds`` (sessions with at least one generated task; this and the previous one are the same for every
learner of a class), ``zpd_hit_late`` (ZPD hit rate over the turns from ``late_from``, default 10, on: turns 11-50 of
50) and ``p_error_late`` (mean |p_hat - true P| of the task given, over the same turns). Learners of a class share tasks, so the intervals resample classes, not learners. ``compare`` pairs are paired
by class; a list in place of the second policy means the one of the list with the highest mean ZPD hit rate under
that learning rule (chosen after the run, so in favour of that side).
Tables: ``reports/tables/<output>{suffix}.csv`` and ``<output>_vs{suffix}.csv``, ``output`` set per section.
"""
from __future__ import annotations

import argparse
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd

from ..datasets.build import REPO, load_config
from .baselines import FixedLevelPolicy
from .env import SimEnv
from .model import RULES, World, build_world, item_difficulty, junyi_targets
from .policies import DEFAULTS as PROPOSED_DEFAULTS
from .run import METRICS as RUN_METRICS
from .run import bootstrap_index, summarise

LABEL = "Kết quả mô phỏng (thăm dò)"
METRICS = RUN_METRICS + ["believed_hit_rate", "generated_per_class", "generation_rounds", "zpd_hit_late",
                         "p_error_late"]
LATE_FROM = 10             # the late metrics count turns from this index on (0-based): turns 11-50 of 50
LEVELS = np.arange(1.0, 6.0)
KINDS = ("fixed", "bank", "groups", "individual", "oracle")
CLASS_SKILL = ("uniform", "majority_unmastered")
TRIGGERS = ("always", "gap")
ITEM_UPDATES = ("none", "generated", "all")
NOT_INHERITED = ("policies", "references", "compare", "output", "item_tuning")


def section(cfg: dict, name: str) -> dict:
    """Experiment section ``name`` of the config. ``base: <section>`` inherits every key of that section but its
    policies, references, comparisons, output name and tuning grid."""
    sec = dict(cfg[name])
    base = sec.pop("base", None)
    if base is None:
        return sec
    merged = {k: v for k, v in section(cfg, base).items() if k not in NOT_INHERITED}
    merged.update(sec)
    return merged


# ---------------------------------------------------------------- generated items
def level_medians(bank: pd.DataFrame) -> np.ndarray:
    """Median bank ``difficulty`` of levels 1..5: the scale on which the raters judged generated tasks."""
    med = bank.groupby("difficulty_level")["difficulty"].median().reindex(range(1, 6)).to_numpy(dtype="float64")
    if np.isnan(med).any() or not np.all(np.diff(med) > 0):
        raise ValueError(f"level medians must exist and rise with the level, got {med}")
    return med


def to_level(difficulty, medians: np.ndarray) -> np.ndarray:
    return np.interp(np.asarray(difficulty, dtype="float64"), medians, LEVELS)


def to_difficulty(level, medians: np.ndarray) -> np.ndarray:
    return np.interp(np.asarray(level, dtype="float64"), LEVELS, medians)


def grid_points(grid: dict) -> np.ndarray:
    lo, hi, step = float(grid["low"]), float(grid["high"]), float(grid["step"])
    return np.round(np.arange(lo, hi + step / 2, step), 6)


def true_difficulty(requested: np.ndarray, z: np.ndarray, spec: dict, medians: np.ndarray) -> np.ndarray:
    """``kind: exact``: the requested difficulty. ``kind: curve``: a measured mean bank level and spread per requested
    level 1..5, piecewise linear in between. Otherwise the level model of the module docstring."""
    kind = spec.get("kind", "level_model")
    if kind == "exact":
        return np.asarray(requested, dtype="float64").copy()
    if kind == "curve":
        mean, sd = (np.asarray(spec[key], dtype="float64") for key in ("bank_level", "sd"))
        if mean.shape != (5,) or sd.shape != (5,) or (sd < 0).any():
            raise ValueError("a curve generator needs bank_level and sd for requested levels 1..5, sd >= 0")
        req = to_level(requested, medians)
        level = np.interp(req, LEVELS, mean) + np.interp(req, LEVELS, sd) * z
        return to_difficulty(np.clip(level, 1.0, 5.0), medians)
    level = float(spec["intercept"]) + float(spec["slope"]) * to_level(requested, medians)  # mean rating
    scale = spec.get("scale")
    if scale is not None:  # rubric -> bank level; the spread below is in bank levels either way
        level = (level - float(scale["intercept"])) / float(scale["slope"])
    level = level + float(spec["resid_sd"]) * z
    return to_difficulty(np.clip(level, 1.0, 5.0), medians)


def augment_world(world: World, bank: pd.DataFrame, grid: dict, generators: dict, seed: int) -> World:
    """The world plus generated items for every skill and generator. ``bank`` is the whole exercise bank, which fixes
    the difficulty -> b map exactly as ``build_world`` does. Bank rows keep their positions; mu_k is not refitted.
    Every generator gets the same a_i and the same noise draws (common random numbers)."""
    points, copies = grid_points(grid), int(grid["copies"])
    medians = level_medians(bank)
    skills = list(world.skills.index)
    n = len(skills) * len(points) * copies
    rng = np.random.default_rng([int(seed), 61])
    a = rng.lognormal(0.0, float(world.params.get("discrimination_log_sd", 0.3)), size=n)
    z = rng.standard_normal(n)
    skill = np.repeat(np.array(skills, dtype=object), len(points) * copies)
    requested = np.tile(np.repeat(points, copies), len(skills))
    copy = np.tile(np.arange(copies), len(skills) * len(points))
    ref = bank[["p_correct_hist", "difficulty"]].reset_index(drop=True)
    p_clip = tuple(world.params.get("p_clip", (0.01, 0.99)))
    guess = float(world.params.get("guess", {}).get("default", 0.02))
    frames = [world.items.assign(generated=False)]
    for name, spec in generators.items():
        d_true = true_difficulty(requested, z, spec or {}, medians)
        b = item_difficulty(pd.concat([ref, pd.DataFrame({"p_correct_hist": np.nan, "difficulty": d_true})],
                                      ignore_index=True), p_clip)[len(ref):]
        frames.append(pd.DataFrame({
            "item_id": [f"gen:{name}:{k}:{d:.2f}:{c}" for k, d, c in zip(skill, requested, copy)],
            "skill_tag": skill, "source": "generated", "difficulty": requested,
            "difficulty_level": np.rint(to_level(requested, medians)).astype(int), "difficulty_reliable": False,
            "answer_type": "number", "generated": True, "generator": name, "grid_copy": copy,
            "true_difficulty": d_true, "skill_idx": world.skills.loc[skill, "skill_idx"].to_numpy(),
            "a": a, "b": b, "g": guess, "s": float(world.params.get("slip", 0.05))}))
    items = pd.concat(frames, ignore_index=True)
    return World(items=items, skills=world.skills, params=world.params, seed=world.seed)


def generator_curves(world: World, grid: dict) -> dict[str, np.ndarray]:
    """generator -> mean true difficulty of its items at each grid point (over skills and copies)."""
    points = grid_points(grid)
    g = world.items[world.items["generated"].eq(True)] if "generated" in world.items.columns else world.items.iloc[:0]
    out = {}
    for name, rows in g.groupby("generator"):
        mean = rows.groupby("difficulty")["true_difficulty"].mean()
        out[name] = mean.reindex(points).to_numpy(dtype="float64")
    return out


def curve_point(d: float, points: np.ndarray, actual: np.ndarray, tolerance: float) -> int | None:
    """Grid point whose mean true difficulty is nearest ``d``; None when none is within ``tolerance``."""
    gap = np.abs(np.asarray(actual) - d)
    g = int(np.argmin(gap))
    return g if gap[g] <= tolerance else None


def generated_ids(world: World, generator: str, grid: dict) -> dict[str, np.ndarray]:
    """skill -> (grid points, copies) array of the generator's item ids."""
    points, copies = grid_points(grid), int(grid["copies"])
    if "generator" not in world.items.columns:
        raise ValueError("the world has no generated items: call augment_world first")
    g = world.items[world.items["generator"] == generator]
    if g.empty:
        raise ValueError(f"the world has no items of generator {generator!r}")
    out = {}
    for k, rows in g.groupby("skill_tag"):
        rows = rows.sort_values(["difficulty", "grid_copy"], kind="mergesort")
        out[k] = rows["item_id"].to_numpy(dtype=object).reshape(len(points), copies)
    return out


# ---------------------------------------------------------------- classes and the system's learner model
def mastered_at_start(env: SimEnv, seed: int, threshold: float) -> np.ndarray:
    """(learners, skills in ``env.skills`` order): mastered before turn 1 (sigmoid(a_m (theta - b_m)) >= threshold on
    the median bank item). True parameters, used only to set up the classes."""
    env.reset(seed)
    med = [env.median_item(k) for k in env.skills]
    return np.array([[env.true_mastery(u, m) >= threshold for m in med] for u in range(env.n_learners)])


def make_classes(skills: list[str], n_learners: int, class_size: int, seed: int, mastered: np.ndarray | None = None,
                 max_share: float = 0.5) -> tuple[list[tuple[str, np.ndarray]], int]:
    """Consecutive learners form a class (learners are drawn independently, so this is a random split) and practise
    one skill drawn with ``seed``: uniformly over ``skills``, or, given ``mastered``, over the skills fewer than
    ``max_share`` of the class have mastered. A remainder smaller than a class is left out. Returns the classes and the
    number of classes with no such skill (they draw from all skills)."""
    n_classes = int(n_learners) // int(class_size)
    if n_classes < 1:
        raise ValueError("n_learners must hold at least one class")
    rng = np.random.default_rng([int(seed), 17])
    out, fallback = [], 0
    for c in range(n_classes):
        members = np.arange(c * class_size, (c + 1) * class_size)
        ok = np.ones(len(skills), dtype=bool) if mastered is None else mastered[members].mean(axis=0) < max_share
        if not ok.any():
            ok[:], fallback = True, fallback + 1
        out.append((skills[int(rng.choice(np.flatnonzero(ok)))], members))
    return out, fallback


class LearnerModel:
    """ProposedPolicy's learner model (P2-08), online: after the same answers ``theta`` equals
    ``ProposedPolicy.theta_hat`` on that history."""

    def __init__(self, **params):
        unknown = set(params) - set(PROPOSED_DEFAULTS)
        if unknown:
            raise ValueError(f"unknown learner model parameters: {sorted(unknown)}")
        self.p = {**PROPOSED_DEFAULTS, **params}

    def b_hat(self, difficulty) -> np.ndarray:
        d = np.clip(np.asarray(difficulty, dtype="float64"), 0.02, 0.98)
        return self.p["scale"] * np.log(d / (1 - d))

    def update(self, theta: float, n_answers: int, b: float, correct: int) -> float:
        p = 1.0 / (1.0 + math.exp(-(theta - b)))
        return theta + max(self.p["k_min"], self.p["k0"] / (1.0 + n_answers)) * (float(correct) - p)

    def d_star(self, theta: float, low: float, high: float) -> float:
        """Difficulty at which p_hat = target, within [low, high]."""
        t = self.p["target"]
        return float(np.clip(1.0 / (1.0 + math.exp(-(theta - math.log(t / (1 - t))) / self.p["scale"])), low, high))


class Beliefs:
    """The system's b_hat of every task a class has met, with the answers to it; one table per class, so an update is
    seen by every pool of the class. A task keeps the ``updatable`` flag it was first added with."""

    def __init__(self, capacity: int = 64):
        self.ids: list[str] = []
        self.index: dict[str, int] = {}
        self.b = np.empty(max(int(capacity), 1))
        self.n = np.zeros(len(self.b))
        self.updatable = np.zeros(len(self.b), dtype=bool)

    def add(self, ids, b, updatable: bool = False) -> list[int]:
        out = []
        for item, bi in zip(ids, b):
            item = str(item)
            k = self.index.get(item)
            if k is None:
                k = len(self.ids)
                if k == len(self.b):
                    self.b = np.concatenate([self.b, np.empty(k)])
                    self.n = np.concatenate([self.n, np.zeros(k)])
                    self.updatable = np.concatenate([self.updatable, np.zeros(k, dtype=bool)])
                self.ids.append(item)
                self.index[item] = k
                self.b[k], self.n[k], self.updatable[k] = float(bi), 0.0, bool(updatable)
            out.append(k)
        return out

    def update(self, k: int, correct: int, p_hat: float, k0: float, k_min: float) -> None:
        """Elo on the item side: a right answer makes the task look easier."""
        if self.updatable[k]:
            self.b[k] -= max(k_min, k0 / (1.0 + self.n[k])) * (float(correct) - p_hat)
            self.n[k] += 1


class Pool:
    """Tasks open to some learners (indices into ``Beliefs``), in the order they were added, and each learner's
    showings of each task."""

    def __init__(self, beliefs: Beliefs, n_members: int, capacity: int = 16):
        self.beliefs = beliefs
        self.idx = np.empty(max(int(capacity), 1), dtype=np.int64)
        self.size = 0
        self._in: set[int] = set()
        self.counts = np.zeros((int(n_members), len(self.idx)))

    @property
    def ids(self) -> list[str]:
        return [self.beliefs.ids[k] for k in self.idx[:self.size]]

    def add(self, ids, b, updatable: bool = False) -> None:
        for k in self.beliefs.add(ids, b, updatable):
            if k in self._in:
                continue
            if self.size == len(self.idx):
                self.idx = np.concatenate([self.idx, np.empty(self.size, dtype=np.int64)])
                self.counts = np.concatenate([self.counts, np.zeros_like(self.counts)], axis=1)
            self.idx[self.size] = k
            self.size += 1
            self._in.add(k)

    def choose(self, row: int, theta: float, target: float, penalty: float) -> int:
        """Index (in ``Beliefs``) of the task with p_hat nearest ``target`` plus ``penalty`` per earlier showing to this
        learner; ties: the earlier added."""
        s = self.size
        if s == 0:
            raise ValueError("empty pool")
        b = self.beliefs.b[self.idx[:s]]
        score = np.abs(1.0 / (1.0 + np.exp(-(theta - b))) - target) + penalty * self.counts[row, :s]
        j = int(np.argmin(score))
        self.counts[row, j] += 1
        return int(self.idx[j])

    def available(self, theta: np.ndarray, lo: float, hi: float) -> np.ndarray:
        """Per member: tasks it has not seen whose p_hat is in [lo, hi]."""
        theta = np.asarray(theta, dtype="float64")
        s = self.size
        if s == 0:
            return np.zeros(len(theta), dtype=int)
        p = 1.0 / (1.0 + np.exp(-(theta[:, None] - self.beliefs.b[self.idx[:s]][None, :])))
        return (((p >= lo) & (p <= hi)) & (self.counts[:len(theta), :s] == 0)).sum(axis=1)


def plan_groups(theta: np.ndarray, members: np.ndarray, groups: int, trigger: str = "always",
                available: np.ndarray | None = None, need: int = 0) -> list[np.ndarray]:
    """Positions (in the class) of the learners of each group a generation round serves. ``always``: the whole class
    sorted by theta_hat (ties: learner id) and cut into ``groups`` groups of equal size. ``gap``: only the learners
    with fewer than ``need`` available tasks, cut into min(groups, ceil(lacking x groups / class size)) groups."""
    if trigger == "always":
        return [c for c in np.array_split(np.lexsort((members, theta)), int(groups)) if len(c)]
    theta, members = np.asarray(theta), np.asarray(members)
    lacking = np.flatnonzero(np.asarray(available) < need)
    if not len(lacking):
        return []
    g = min(int(groups), math.ceil(len(lacking) * int(groups) / len(theta)))
    order = lacking[np.lexsort((members[lacking], theta[lacking]))]
    return [c for c in np.array_split(order, g) if len(c)]


# ---------------------------------------------------------------- one policy, one seed, one learning rule
def policy_turns(policy: dict, cl: dict) -> tuple[int, int]:
    """(session_turns, tasks_per_group) of a policy: its own values, else the section's."""
    return (int(policy.get("session_turns", cl["session_turns"])),
            int(policy.get("tasks_per_group", cl["tasks_per_group"])))


def policy_options(policy: dict, cl: dict) -> dict:
    """The policy's options, checked."""
    kind = policy["kind"]
    if kind not in KINDS:
        raise ValueError(f"unknown policy kind {kind!r}, expected one of {KINDS}")
    pool = policy.get("pool", "class")
    if pool not in ("class", "own"):
        raise ValueError(f"unknown pool {pool!r}, expected class or own")
    trigger = policy.get("trigger", "always")
    if trigger not in TRIGGERS or (trigger == "gap" and kind != "groups"):
        raise ValueError(f"trigger {trigger!r}: expected one of {TRIGGERS}, and gap needs kind groups")
    item_update = policy.get("item_update", "none")
    if item_update not in ITEM_UPDATES:
        raise ValueError(f"unknown item_update {item_update!r}, expected one of {ITEM_UPDATES}")
    if item_update != "none" and kind not in ("bank", "groups"):
        raise ValueError("item_update needs one class pool: kind bank or groups")
    if item_update != "none" and not cl.get("item_elo"):
        raise ValueError("item_update needs item_elo {k0, k_min} in the section")
    pool_bank = bool(policy.get("pool_bank", False))
    if pool_bank and kind != "groups":
        raise ValueError("pool_bank is an option of kind groups (kind bank already holds the bank)")
    curve = bool(policy.get("generator_curve", False))
    if curve and (kind != "groups" or policy.get("source") != "gen" or "difficulty" in policy):
        raise ValueError("generator_curve is an option of kind groups with source gen and no fixed difficulty")
    if curve and cl.get("curve_tolerance") is None:
        raise ValueError("generator_curve needs curve_tolerance in the section")
    cal_turns, cal_target = 0, None
    if policy.get("calibration") is not None:
        if kind in ("fixed", "oracle"):
            raise ValueError("calibration needs the system's choice: kind bank, groups or individual")
        cal_turns, cal_target = int(policy["calibration"]["turns"]), float(policy["calibration"]["target"])
        if cal_turns < 0 or not 0.0 < cal_target < 1.0:
            raise ValueError("calibration needs turns >= 0 and 0 < target < 1")
    session, k_tasks = policy_turns(policy, cl)
    return {"kind": kind, "own": kind == "individual" and pool == "own", "trigger": trigger,
            "item_update": item_update, "pool_bank": pool_bank, "curve": curve, "session": session,
            "k_tasks": k_tasks, "cal_turns": cal_turns, "cal_target": cal_target}


def copies_needed(policy: dict, cl: dict) -> int:
    """Most generated items a policy can ask for at one grid point within one class (or one learner)."""
    if policy.get("source") != "gen" or policy["kind"] not in ("groups", "individual"):
        return 0
    session, k_tasks = policy_turns(policy, cl)
    sessions = math.ceil(int(cl["turns"]) / session)
    return sessions * k_tasks * (int(policy["groups"]) if policy["kind"] == "groups" else 1)


def simulate(env: SimEnv, policy: dict, seed: int, classes, bank: dict[str, pd.DataFrame], gen: dict,
             model: LearnerModel, cl: dict, curves: dict | None = None) -> dict[str, np.ndarray]:
    """Per-learner metrics (NaN for learners outside the classes). ``bank``: skill -> public bank rows sorted by
    item_id; ``gen``: generator -> ``generated_ids``; ``curves``: generator -> ``generator_curves`` (needed by
    ``generator_curve``)."""
    o = policy_options(policy, cl)
    kind, own, session, k_tasks = o["kind"], o["own"], o["session"], o["k_tasks"]
    cal_turns, cal_target = o["cal_turns"], o["cal_target"]
    env.reset(seed)
    turns = int(cl["turns"])
    late = int(cl.get("late_from", LATE_FROM))
    if not 0 <= late < turns:
        raise ValueError(f"late_from must be in [0, turns); got {late} with {turns} turns")
    lo, hi = (float(x) for x in cl.get("zpd_band", (0.6, 0.8)))
    thr = float(cl.get("mastery_threshold", 0.95))
    points = grid_points(cl["grid"])
    g_lo, g_hi = float(points[0]), float(points[-1])
    target, penalty = float(model.p["target"]), float(model.p["repeat_penalty"])
    source = policy.get("source", "bank")
    ids_gen = gen[policy["generator"]] if source == "gen" else None
    fixed_d = float(policy["difficulty"]) if "difficulty" in policy else None
    actual = None
    if o["curve"]:
        if not curves or policy["generator"] not in curves:
            raise ValueError(f"generator_curve needs the curve of generator {policy['generator']!r}")
        actual, tolerance = curves[policy["generator"]], float(cl["curve_tolerance"])
    updating = o["item_update"] != "none"
    upd_gen, upd_bank = o["item_update"] in ("generated", "all"), o["item_update"] == "all"
    k0 = k_min = 0.0
    if updating:
        k0, k_min = float(cl["item_elo"]["k0"]), float(cl["item_elo"]["k_min"])
    fixed = None
    if kind == "fixed":
        fixed = FixedLevelPolicy(int(cl.get("fixed_level", 3)))
        fixed.reset(seed)
    sessions = math.ceil(turns / session)
    out = {m: np.full(env.n_learners, np.nan) for m in METRICS}
    for skill, members in classes:
        cand = bank[skill]
        d_bank = cand["difficulty"].to_numpy(dtype="float64")
        b_bank = model.b_hat(d_bank)
        ids_bank = cand["item_id"].to_numpy(dtype=object)
        b_of = dict(zip(ids_bank, b_bank))
        m_item = env.median_item(skill)
        m = len(members)
        theta = np.full(m, float(model.p["theta0"]))
        n_ans = np.zeros(m, dtype=int)
        start = np.array([env.true_theta(u, skill) for u in members])
        mastered = np.array([env.true_mastery(u, m_item) >= thr for u in members])
        at_start = mastered.astype(float)
        ttm = np.where(mastered, 0.0, float(turns))
        hits, believed = np.zeros(m), np.zeros(m)
        hits_late, err_late = np.zeros(m), np.zeros(m)
        used: dict = {}
        beliefs = Beliefs()
        n_generated, rounds = 0, 0

        def from_source(d: float, key) -> tuple[list[str], np.ndarray, bool]:
            if source == "bank":
                order = np.lexsort((ids_bank, np.abs(d_bank - d)))[:k_tasks]
                return list(ids_bank[order]), b_bank[order], False
            if actual is None:
                g, prior = int(np.argmin(np.abs(points - d))), None
            else:
                g = curve_point(d, points, actual, tolerance)
                if g is None:  # the generator cannot make this level: the bank has to serve the group
                    return [], np.empty(0), True
                prior = float(actual[g])
            n_used = used.get((key, g), 0)
            used[(key, g)] = n_used + k_tasks
            b0 = float(model.b_hat(points[g] if prior is None else prior))
            return list(ids_gen[skill][g][n_used:n_used + k_tasks]), np.full(k_tasks, b0), True

        pools: list[Pool] = []
        if kind == "bank":
            pools = [Pool(beliefs, m, len(ids_bank))]
            pools[0].add(ids_bank, b_bank, upd_bank)
        elif kind == "groups":
            pools = [Pool(beliefs, m, int(policy["groups"]) * k_tasks * sessions
                          + (len(ids_bank) if o["pool_bank"] else 0))]
            if o["pool_bank"]:
                pools[0].add(ids_bank, b_bank, upd_bank)
        elif own:
            pools = [Pool(beliefs, 1, k_tasks * sessions) for _ in range(m)]
        elif kind == "individual":
            pools = [Pool(beliefs, m, 4 * k_tasks * sessions)]
        elif kind == "oracle":
            o_ids, o_b = ids_bank, b_bank
            if source == "gen":
                o_ids = np.concatenate([ids_bank, np.array([ids_gen[skill][g][0] for g in range(len(points))],
                                                           dtype=object)])
                o_b = np.concatenate([b_bank, model.b_hat(points)])

        for t0 in range(0, turns, session):
            # the teacher's generation round
            requested = 0
            if kind == "groups":
                avail = pools[0].available(theta, lo, hi) if o["trigger"] == "gap" else None
                for chunk in plan_groups(theta, members, int(policy["groups"]), o["trigger"], avail, session):
                    d = fixed_d if fixed_d is not None else model.d_star(float(np.median(theta[chunk])), g_lo, g_hi)
                    ids, b, generated = from_source(d, "class")
                    pools[0].add(ids, b, upd_gen if generated else upd_bank)
                    requested += len(ids) if generated else 0
            elif kind == "individual":
                for j in range(m):
                    ids, b, generated = from_source(model.d_star(float(theta[j]), g_lo, g_hi), j)
                    pools[j if own else 0].add(ids, b)
                    requested += len(ids) if generated else 0
            n_generated += requested
            rounds += requested > 0
            # every learner's turns of the session
            for j, u in enumerate(members):
                for t in range(t0, min(t0 + session, turns)):
                    k = None
                    if kind == "fixed":
                        item = fixed.choose(env.observe(u), cand)
                        b_item = float(b_of[item])
                    elif kind == "oracle":
                        i = int(np.argmin(np.abs(env.true_p_many(u, o_ids) - target)))
                        item, b_item = str(o_ids[i]), float(o_b[i])
                    else:
                        aim = cal_target if n_ans[j] < cal_turns else target
                        k = (pools[j] if own else pools[0]).choose(0 if own else j, float(theta[j]), aim, penalty)
                        item, b_item = beliefs.ids[k], float(beliefs.b[k])
                    p = env.true_p(u, item)
                    p_hat = 1.0 / (1.0 + math.exp(-(theta[j] - b_item)))
                    hits[j] += lo <= p <= hi
                    believed[j] += lo <= p_hat <= hi
                    if t >= late:
                        hits_late[j] += lo <= p <= hi
                        err_late[j] += abs(p_hat - p)
                    y = env.step(u, item)
                    theta[j] = model.update(float(theta[j]), int(n_ans[j]), b_item, y)
                    n_ans[j] += 1
                    if updating and k is not None:
                        beliefs.update(k, y, p_hat, k0, k_min)
                    if not mastered[j] and env.true_mastery(u, m_item) >= thr:
                        mastered[j], ttm[j] = True, float(t + 1)
        out["zpd_hit_rate"][members] = hits / turns
        out["believed_hit_rate"][members] = believed / turns
        out["mastery_gain"][members] = np.array([env.true_theta(u, skill) for u in members]) - start
        out["turns_to_mastery"][members] = ttm
        out["not_mastered"][members] = (~mastered).astype(float)
        out["mastered_at_start"][members] = at_start
        out["generated_per_class"][members] = float(n_generated)
        out["generation_rounds"][members] = float(rounds)
        out["zpd_hit_late"][members] = hits_late / (turns - late)
        out["p_error_late"][members] = err_late / (turns - late)
    return out


# ---------------------------------------------------------------- experiment
def tasks_per_session(policy: dict, cl: dict) -> float:
    """Tasks the teacher approves per class and session under the policy (design; the most, for ``trigger: gap``)."""
    _, k = policy_turns(policy, cl)
    return {"groups": int(policy.get("groups", 0)) * k, "individual": int(cl["class_size"]) * k,
            "fixed": 0, "bank": 0}.get(policy["kind"], np.nan)


def class_means(values: np.ndarray, n_classes: int, class_size: int) -> np.ndarray:
    """(seeds, learners) -> (seeds, classes): classes are consecutive learners (``make_classes``)."""
    return values[:, :n_classes * class_size].reshape(values.shape[0], n_classes, class_size).mean(axis=2)


def run(world: World, cfg: dict, name: str = "class_groups") -> tuple[pd.DataFrame, pd.DataFrame]:
    cl = section(cfg, name)
    n, size = int(cl["n_learners"]), int(cl["class_size"])
    seeds = [int(s) for s in cl["seeds"]]
    policies = {**cl["policies"], **cl.get("references", {})}
    for pname, pol in policies.items():
        policy_options(pol, cl)
        need = copies_needed(pol, cl)
        if need > int(cl["grid"]["copies"]):
            raise ValueError(f"{pname} can ask for {need} items at one grid point; grid.copies is {cl['grid']['copies']}")
    mode = cl.get("class_skill", "majority_unmastered")
    if mode not in CLASS_SKILL:
        raise ValueError(f"unknown class_skill {mode!r}, expected one of {CLASS_SKILL}")
    thr = float(cl.get("mastery_threshold", 0.95))
    model = LearnerModel(**(cfg["closed_loop"].get("proposed_params") or {}))
    catalog = world.catalog()
    bank_rows = catalog[catalog["source"] != "generated"]
    bank = {k: g.sort_values("item_id", kind="mergesort").reset_index(drop=True)
            for k, g in bank_rows.groupby("skill_tag")}
    gen = {gname: generated_ids(world, gname, cl["grid"]) for gname in cl["generators"]}
    curves = generator_curves(world, cl["grid"])
    rules = cfg.get("learning_rules", RULES)
    classes = {}
    env = SimEnv.from_config(world, cfg, rules[0], n)
    for s in seeds:  # the learners of a seed do not depend on the rule: one class split per seed
        mastered = mastered_at_start(env, s, thr) if mode == "majority_unmastered" else None
        classes[s], fallback = make_classes(env.skills, n, size, s, mastered)
        if fallback:
            print(f"  seed {s}: {fallback} classes have mastered every skill; they draw from all skills")
    n_classes = len(classes[seeds[0]])
    idx = bootstrap_index(len(seeds), n_classes, int(cl.get("n_resamples", 1000)), int(cfg["world_seed"]))
    rows, diffs = [], []
    for rule in rules:
        env = SimEnv.from_config(world, cfg, rule, n)
        res = {}
        for pname, pol in policies.items():
            t0 = time.time()
            per = [simulate(env, pol, s, classes[s], bank, gen, model, cl, curves) for s in seeds]
            res[pname] = {m: class_means(np.stack([r[m] for r in per]), n_classes, size) for m in METRICS}
            print(f"  {rule:4s} {pname:26s} {time.time() - t0:6.1f} s")
            session, k_tasks = policy_turns(pol, cl)
            for m in METRICS:
                s = summarise(res[pname][m], idx)
                rows.append({"label": LABEL, "rule": rule, "policy": pname,
                             "kind": "reference" if pol["kind"] == "oracle" else "policy", "metric": m,
                             "mean": s["mean"], "sd_seeds": s["sd_seeds"], "ci_low": s["ci_low"],
                             "ci_high": s["ci_high"], "tasks_per_session": tasks_per_session(pol, cl),
                             "n_classes": n_classes, "class_size": size, "class_skill": mode, "n_seeds": len(seeds),
                             "turns": int(cl["turns"]), "session_turns": session, "tasks_per_group": k_tasks,
                             "world_seed": world.seed})
        for a, against in cl.get("compare", []):
            b = best_of(against, res)
            for m in METRICS:
                s = summarise(res[a][m] - res[b][m], idx)
                boot = s["boot"]
                diffs.append({"label": LABEL, "rule": rule, "policy": a, "vs": b,
                              "vs_best_of": "" if isinstance(against, str) else ",".join(against), "metric": m,
                              "diff": s["mean"], "sd_seeds": s["sd_seeds"], "ci_low": s["ci_low"],
                              "ci_high": s["ci_high"],
                              "p_boot": min(1.0, 2 * min((boot <= 0).mean(), (boot >= 0).mean())),
                              "n_classes": n_classes, "n_seeds": len(seeds), "world_seed": world.seed})
    return pd.DataFrame(rows), pd.DataFrame(diffs)


def best_of(against, res: dict) -> str:
    """A policy name, or the one of a list with the highest mean ZPD hit rate (the first on a tie)."""
    if isinstance(against, str):
        return against
    return max(against, key=lambda name: float(res[name]["zpd_hit_rate"].mean()))


def tune_item(world: World, cfg: dict, name: str) -> pd.DataFrame:
    """Every (k0, k_min) of ``item_tuning`` on ``item_tuning.policies`` and seeds: mean ZPD hit rate per rule and
    policy. Run it on world_seed + 1 only."""
    cl = section(cfg, name)
    spec = cl["item_tuning"]
    rows = []
    for k0 in spec["k0"]:
        for k_min in spec["k_min"]:
            sub = {**cl, "item_elo": {"k0": float(k0), "k_min": float(k_min)}, "seeds": list(spec["seeds"]),
                   "policies": {p: cl["policies"][p] for p in spec["policies"]}, "references": {}, "compare": []}
            table, _ = run(world, {**cfg, name: sub}, name)
            hit = table[table["metric"] == "zpd_hit_rate"]
            rows += [{"k0": float(k0), "k_min": float(k_min), "rule": r.rule, "policy": r.policy,
                      "zpd_hit_rate": r.mean} for r in hit.itertuples()]
    return pd.DataFrame(rows)


def best_item_elo(tuning: pd.DataFrame) -> tuple[float, float]:
    """(k0, k_min) with the highest mean ZPD hit rate over rules and policies; ties: first in grid order."""
    means = tuning.groupby(["k0", "k_min"], sort=False)["zpd_hit_rate"].mean()
    k0, k_min = means.idxmax()
    return float(k0), float(k_min)


def load(cfg: dict, seed: int, targets_csv: Path | None) -> tuple[World, pd.DataFrame, str]:
    """The H6 world and the whole bank. ``targets_csv``: the per-skill Junyi accuracy of ``a6_sim_calibration.csv``
    instead of the parquet log (for machines that cannot load pyarrow); its rates carry 6 decimals."""
    bank = pd.read_json(REPO / cfg["items"], lines=True)
    min_n = int(cfg.get("min_junyi_responses", 200))
    if targets_csv is None:
        junyi = pd.read_parquet(REPO / cfg["junyi"], columns=["skill_tag", "correct", "split"])
        targets, origin = junyi_targets(junyi, min_n), str(cfg["junyi"])
    else:
        t = pd.read_csv(targets_csv).set_index("skill_tag")
        targets, origin = t.loc[t["junyi_n"] >= min_n, ["junyi_rate", "junyi_n"]], str(targets_csv)
    return build_world(bank, targets, cfg, seed), bank, origin


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", type=Path, default=REPO / "configs" / "sim.yaml")
    ap.add_argument("--world", choices=["tune", "final"], required=True)
    ap.add_argument("--section", default="class_groups",
                    help="class_groups (C6), class_flow (C6b) or class_calibration (C6c)")
    ap.add_argument("--tune-item", action="store_true", help="choose the section's item_elo (needs --world tune)")
    ap.add_argument("--junyi-targets", type=Path, help="per-skill Junyi accuracy table instead of the parquet log")
    ap.add_argument("--n-learners", type=int, help="override the section's n_learners (quick runs)")
    ap.add_argument("--seeds", help="comma-separated, override the section's seeds (quick runs)")
    ap.add_argument("--tables", type=Path, default=REPO / "reports" / "tables")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    final = args.world == "final"
    if args.tune_item and final:
        raise SystemExit("--tune-item runs on --world tune only")
    if args.n_learners:
        cfg[args.section]["n_learners"] = args.n_learners
    if args.seeds:
        cfg[args.section]["seeds"] = [int(s) for s in args.seeds.split(",")]
    cl = section(cfg, args.section)
    t0 = time.time()
    seed = int(cfg["world_seed"]) + (0 if final else 1)
    world, bank, origin = load(cfg, seed, args.junyi_targets)
    if args.junyi_targets is not None and final:
        ref = pd.read_csv(args.junyi_targets).set_index("skill_tag")
        if "mu" in ref.columns:  # a6_sim_calibration.csv holds mu_k of the final world built from the parquet log
            gap = (world.skills["mu"] - ref.loc[world.skills.index, "mu"]).abs().max()
            print(f"mu_k against {args.junyi_targets.name}: max |difference| {gap:.2g}")
    world = augment_world(world, bank, cl["grid"], cl["generators"], seed)
    cfg = {**cfg, "world_seed": seed}
    n_gen = int(world.items["generated"].sum())
    print(f"world {seed}: {len(world.items) - n_gen} bank items + {n_gen} generated, {len(world.skills)} skills; "
          f"Junyi targets from {origin}")
    quick = bool(args.n_learners or args.seeds)
    suffix = ("" if final else "_tune") + ("_quick" if quick else "")
    prefix = cl.get("output", "c6_class_groups")
    args.tables.mkdir(parents=True, exist_ok=True)
    if args.tune_item:
        tuning = tune_item(world, cfg, args.section)
        tuning.to_csv(args.tables / f"{prefix}_item_tuning{suffix}.csv", index=False, float_format="%.5g")
        means = tuning.groupby(["k0", "k_min"], sort=False)["zpd_hit_rate"].mean()
        print(means.round(4).to_string())
        k0, k_min = best_item_elo(tuning)
        print(f"best item_elo: k0 {k0:g}, k_min {k_min:g}; done in {time.time() - t0:.0f} s")
        return 0
    table, diffs = run(world, cfg, args.section)
    table.assign(junyi_targets=origin).to_csv(args.tables / f"{prefix}{suffix}.csv", index=False, float_format="%.5g")
    diffs.to_csv(args.tables / f"{prefix}_vs{suffix}.csv", index=False, float_format="%.5g")
    show = table[table["metric"].isin(["zpd_hit_rate", "believed_hit_rate", "mastery_gain", "generated_per_class"])]
    print(show.pivot_table(index=["rule", "policy"], columns="metric", values="mean", sort=False).round(3).to_string())
    print(f"done in {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
