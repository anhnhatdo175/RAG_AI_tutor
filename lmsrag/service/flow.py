r"""The class flow of the service (Chương 2): the generation round and the item-side difficulty update, as C6b ran them.

Every parameter here is configuration. The flow values come from the simulation (``configs/sim.yaml``, section
``class_flow``; simulation card, "Hàm ý cho luồng"). The generator's difficulty curve comes from H7 v2.

- **Class pool.** The skill's bank exercises that the service grades on its own (a numeric answer), plus the approved
  generated tasks of the course.
- **Vòng sinh.** One round per session, for the whole class.
  - A learner *lacks* tasks when fewer than ``NEED`` unseen pool tasks have p_hat in the ZPD band.
  - The lacking learners, ordered by d*, are cut into min(``GROUPS``, ceil(lacking x ``GROUPS`` / class size)) groups
    of equal size (``sim.classes.plan_groups``, trigger ``gap``).
  - Each group asks for the level whose *measured* mean difficulty is nearest the median d* of its learners.
  - Only levels the skill can be seeded at count. The generator rewrites a reference exercise of the skill lying
    within ``models_v2.DIFFICULTY_WINDOW`` of the requested difficulty (``seed_counts``). A request asks for at most
    one task per *template* of such exercises (``seed_template``: the Khan exercises of one problem type differ only
    in their numbers), and a batch rewrites a different template for each task. On the demo Moodle (10/12/2026) five
    Area-Rectangle tasks came from four exercises of one template and were nearly the same. The simulation had no
    such limit.
  - A group asks for nothing when no level comes within ``CURVE_TOLERANCE``: the bank serves it.
  - Groups with the same outcome (the same level, or the bank) are merged into one entry (the simulation does not
    merge them).
  - A skill without any gradable bank exercise has nothing to serve a group out of reach. That group gets tasks at
    the nearest level it can be seeded at (``no_bank``). With no such level it gets nothing (``no_source``).
  - Each request is ``TASKS_PER_GROUP`` tasks, which the teacher approves.
- **d\*.** The difficulty at which a learner's calibrated p_hat (P2-03 ``+item``) meets the target 0.7, on a task
  without answer history (e = 1 - d).
- **A new generated task** starts from the curve's mean difficulty at the requested level, not from the request.
- **Tầng 6, item side.** After each graded answer to a generated task,
  logit(e) += K_n (y - p_hat) / c_e, with K_n = max(k_min, k0 / (1 + n)).
  - c_e is the item coefficient of p_hat, so the task's own term of the p_hat logit moves by K_n (y - p_hat). This is
    the Elo step of C6b, which updated b_hat in the units of p_hat's logit.
  - k0 1.0 and k_min 0.3 were chosen on world 2027.

``python -m lmsrag.service.flow curves`` writes ``lmsrag/data/service/generator_curves.json`` and
``reports/tables/llm_v2/d_llm_generator_curve.csv``. Their inputs:

- ``qwen3-32b``: the condition-C3 records of H7 v2 (``d_llm_records.csv``). C3 is the service's own way of asking
  (the request is the reference exercise's difficulty), so the curve is read against the reference's level. The
  judge's rating is put on the human scale with the line fitted on the 133 generated check tasks rated by both
  people (``d_v2_instruments_items.csv``).
- ``qwen3-8b``: the line fitted on the human difficulty sheet (``configs/sim.yaml``, generator ``observed``; the curve
  C6b simulated).

**Two scales** (fixed 11/12/2026). A rating is on the raters' 1-5 rubric, which is absolute (steps, abstraction, for
a middle-school learner); the bank's levels 1-5 are quintiles of the corpus. A level-5 bank exercise rates only about
3.1 on the rubric, so a rated level is not a bank level. Until 11/12/2026 the service read the rating as a bank level,
which put every task of qwen3-32b near level 2 and kept the generator out of reach of the upper levels. The rating is
now put on bank levels through the line of the bank exercises the P1-06 raters scored (``rubric_scale``: Khan and
GSM8K, the sources of the bank; rating = intercept + slope x level), stored in the curve file as ``rubric_to_bank``.
The table also gives two other readings of the same curve, as a sensitivity check: the judge's own line on those bank
exercises, and the judge's rating of the very reference exercise each C3 task rewrote.

The service reads the curve of its own ``GENERATION_MODEL``. When that model has no curve, rounds generate nothing
and the bank serves every group: a generator's curve must be measured before it is used.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np

from lmsrag import config

GROUPS = 3               # class_groups / class_flow: groups = 3
TASKS_PER_GROUP = 5      # tasks_per_group (K)
NEED = 5                 # session_turns: a learner needs this many unseen in-band tasks for one session
CURVE_TOLERANCE = 0.10   # class_flow: curve_tolerance
ITEM_K0 = 1.0            # class_flow: item_elo, chosen on world 2027 (c6b_class_flow_item_tuning_tune.csv)
ITEM_K_MIN = 0.3
LEVELS = (1, 2, 3, 4, 5)
D_CLIP = (0.02, 0.98)    # models_v2.E_CLIP: d* and a task's estimate stay inside it
CURVES_PATH = Path(__file__).resolve().parents[1] / "data" / "service" / "generator_curves.json"
JUDGE_TO_HUMAN_SHEET = "reports/tables/llm_v2/d_v2_instruments_items.csv"  # also holds the P1-06 bank ratings
RUBRIC_SOURCES = ("khan", "gsm8k")   # the exercise bank's sources (the P1-06 sample also has MATH, not in the bank)
IDENTITY_SCALE = (0.0, 1.0)          # ratings already on bank levels (tests)


def _logit(p: float) -> float:
    p = min(max(float(p), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def model_key(model: str) -> str:
    """``qwen/qwen3-32b`` (OpenRouter) and ``qwen3:32b`` (Ollama) both read the curve ``qwen3-32b``."""
    return str(model).strip().lower().rsplit("/", 1)[-1].replace(":", "-")


# ---------------------------------------------------------------- level <-> difficulty
def level_medians(bank: Iterable[dict[str, Any]]) -> np.ndarray:
    """Median bank difficulty of each level 1..5, over distinct exercises (the simulation's ``level_medians``)."""
    by_level: dict[int, dict[str, float]] = {level: {} for level in LEVELS}
    for item in bank:
        level = int(item["difficulty_level"])
        if level in by_level:
            by_level[level][str(item["item_id"])] = float(item["difficulty"])
    missing = [level for level, items in by_level.items() if not items]
    if missing:
        raise ValueError(f"the bank has no exercise at level(s) {missing}")
    return np.array([float(np.median(list(by_level[level].values()))) for level in LEVELS])


def level_to_difficulty(level: float, medians: Sequence[float]) -> float:
    """Piecewise linear through the level medians (``sim.classes.to_difficulty``), clipped to levels 1..5."""
    return float(np.interp(float(level), np.array(LEVELS, dtype=float), np.asarray(medians, dtype=float)))


def rubric_to_level(rating: float, scale: Sequence[float]) -> float:
    """Bank level of a rating on the raters' rubric: the inverse of rating = intercept + slope x level (``scale``),
    clipped to levels 1..5."""
    intercept, slope = (float(value) for value in scale)
    if slope <= 0:
        raise ValueError("the rubric must rise with the bank level (slope > 0)")
    return float(min(max((float(rating) - intercept) / slope, LEVELS[0]), LEVELS[-1]))


# ---------------------------------------------------------------- the generator's curve
@dataclass(frozen=True)
class GeneratorCurve:
    """Mean rated level of a generator's tasks per requested level, that rating on bank levels, and both on the bank's
    difficulty scale."""

    model: str
    rated_level: tuple[float, ...]   # per requested level 1..5, on the raters' rubric
    requested: tuple[float, ...]     # difficulty the service asks for at each level (the level's bank median)
    expected: tuple[float, ...]      # difficulty the generator's tasks have on average at that level
    bank_level: tuple[float, ...] = ()  # rated_level put on bank levels (``rubric_to_level``)

    @classmethod
    def from_levels(cls, model: str, rated_level: Sequence[float], medians: Sequence[float],
                    scale: Sequence[float]) -> "GeneratorCurve":
        """``scale``: (intercept, slope) of the rubric on bank levels (``rubric_to_bank`` of the curve file)."""
        if len(rated_level) != len(LEVELS) or len(medians) != len(LEVELS):
            raise ValueError("a curve has one rated level and one median per level 1..5")
        bank_level = tuple(rubric_to_level(value, scale) for value in rated_level)
        return cls(
            model=model,
            rated_level=tuple(float(value) for value in rated_level),
            requested=tuple(float(value) for value in medians),
            expected=tuple(level_to_difficulty(value, medians) for value in bank_level),
            bank_level=bank_level,
        )

    def point(self, d_star: float, tolerance: float = CURVE_TOLERANCE,
              levels: Iterable[int] | None = None) -> int | None:
        """Index of the level whose expected difficulty is nearest ``d_star`` (ties: the lower level), or None when
        none comes within ``tolerance`` (``sim.classes.curve_point``). ``levels``: the levels allowed (all if None)."""
        allowed = set(LEVELS if levels is None else levels)
        gaps = np.array([abs(value - float(d_star)) if LEVELS[i] in allowed else math.inf
                         for i, value in enumerate(self.expected)])
        index = int(np.argmin(gaps))
        return index if math.isfinite(gaps[index]) and gaps[index] <= tolerance + 1e-12 else None

    def expected_at(self, requested_difficulty: float) -> float:
        """Expected difficulty of a task asked for at any difficulty: the curve read between its levels."""
        return float(np.interp(float(requested_difficulty), np.asarray(self.requested), np.asarray(self.expected)))


def seed_template(item_id: str) -> str:
    """The template of a bank exercise. Khan exercises of one problem type differ only in their numbers:
    ``khan:<slug>:<type>:<n>#q`` -> ``khan:<slug>:<type>`` (the last part is the instance). Any other exercise
    (GSM8K) is its own template."""
    base = str(item_id).split("#", 1)[0]
    parts = base.split(":")
    return ":".join(parts[:-1]) if parts[0] == "khan" and len(parts) >= 3 else base


def seed_counts(requested: Sequence[float], items: Iterable[tuple[float, str]], window: float) -> tuple[int, ...]:
    """Per level 1..5: the templates (``seed_template``) of the skill's exercises lying within ``window`` of the
    level's requested difficulty; ``items`` are (difficulty, item id). The generator rewrites one exercise
    (``models_v2.V2Pipeline.prepare_activity``), a batch a different template for each task."""
    values = [(float(difficulty), seed_template(item_id)) for difficulty, item_id in items]
    return tuple(len({template for value, template in values if abs(value - float(target)) <= window + 1e-12})
                 for target in requested)


def load_curves(path: Path = CURVES_PATH) -> dict[str, list[float]]:
    """``model key -> rated level per requested level 1..5``; empty when the file does not exist."""
    path = Path(path)
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    curves = {}
    for key, entry in raw.get("curves", {}).items():
        levels = [float(value) for value in entry["rated_level"]]
        if len(levels) != len(LEVELS) or not all(math.isfinite(value) for value in levels):
            raise ValueError(f"{path.name}: curve {key!r} needs five finite rated levels")
        curves[str(key)] = levels
    return curves


def load_scale(path: Path = CURVES_PATH) -> tuple[float, float]:
    """(intercept, slope) of the rubric on bank levels, ``rubric_to_bank`` of the curve file."""
    path = Path(path)
    entry = json.loads(path.read_text(encoding="utf-8")).get("rubric_to_bank")
    if entry is None:  # a file written before 11/12/2026 read ratings as bank levels
        raise ValueError(f"{path.name} has no rubric_to_bank: rebuild it with python -m lmsrag.service.flow curves")
    return float(entry["intercept"]), float(entry["slope"])


def curve_for(model: str, medians: Sequence[float], path: Path = CURVES_PATH) -> GeneratorCurve | None:
    levels = load_curves(path).get(model_key(model))
    if levels is None:
        return None
    return GeneratorCurve.from_levels(model_key(model), levels, medians, load_scale(path))


# ---------------------------------------------------------------- d* and the item update
def d_star(mastery: float, attempts: int, coef: Sequence[float], target: float = 0.7) -> float:
    """Difficulty at which ``models_v2.calibrated_p_hat`` meets ``target`` on a task with e = 1 - d, clipped."""
    c0, c_m, c_e, c_n, c_se = (float(value) for value in coef)
    if c_e <= 0:
        raise ValueError("p_hat must rise with the task's success rate (c_e > 0)")
    mastery = min(max(float(mastery), 1e-4), 1 - 1e-4)
    se = math.sqrt(mastery * (1 - mastery) / (int(attempts) + 1))
    rest = c0 + c_m * _logit(mastery) + c_n * math.log1p(int(attempts)) + c_se * se
    e = _sigmoid((_logit(target) - rest) / c_e)
    return min(max(1.0 - e, D_CLIP[0]), D_CLIP[1])


def item_step(difficulty: float, answers: int, correct: float, p_hat: float, c_e: float,
              k0: float = ITEM_K0, k_min: float = ITEM_K_MIN) -> float:
    """The task's difficulty after one more answer: Elo on the item side in the units of p_hat's logit."""
    k = max(float(k_min), float(k0) / (1.0 + int(answers)))
    logit_e = _logit(1.0 - float(difficulty)) + k * (float(correct) - float(p_hat)) / float(c_e)
    return min(max(1.0 - _sigmoid(logit_e), D_CLIP[0]), D_CLIP[1])


# ---------------------------------------------------------------- the round
def plan_groups(learners: Sequence[dict[str, Any]], class_size: int, groups: int = GROUPS,
                need: int = NEED) -> list[list[dict[str, Any]]]:
    """The lacking learners (``available < need``) ordered by d* (ties: id), cut into
    min(groups, ceil(lacking x groups / class size)) groups of equal size."""
    lacking = sorted((row for row in learners if int(row["available"]) < need),
                     key=lambda row: (float(row["d_star"]), str(row["id"])))
    if not lacking:
        return []
    g = min(int(groups), math.ceil(len(lacking) * int(groups) / max(int(class_size), 1)))
    return [[lacking[i] for i in chunk] for chunk in np.array_split(np.arange(len(lacking)), g) if len(chunk)]


def plan_requests(groups: list[list[dict[str, Any]]], curve: GeneratorCurve | None,
                  tasks_per_group: int = TASKS_PER_GROUP, tolerance: float = CURVE_TOLERANCE,
                  bank_tasks: int = 1, seeds: Sequence[int] | None = None) -> list[dict[str, Any]]:
    """One entry per decision: the level asked for, or the bank when the curve does not reach the group's median d*.
    Groups with the same decision (the same level, or the bank for the same reason) become one entry.

    ``seeds``: reference exercises per level 1..5 (``seed_counts``; no limit if None). Only levels with one are asked
    for, and a request asks for at most that many tasks.

    ``bank_tasks``: gradable bank exercises in the class pool. When there are none (32 of the 79 canonical skills have
    no exercise with a numeric key), nothing would serve a group out of the generator's reach. It gets tasks at the
    nearest seedable level instead (reason ``no_bank``; the simulation always had a bank). With no seedable level
    either, it gets nothing (action ``none``, reason ``no_source``)."""
    allowed = tuple(LEVELS if seeds is None else (level for level, n in zip(LEVELS, seeds) if n > 0))
    planned: list[dict[str, Any]] = []
    by_key: dict[Any, dict[str, Any]] = {}
    for members in groups:
        d_stars = [float(row["d_star"]) for row in members]
        target = float(np.median(d_stars))
        index, reason = None, "no_curve"
        if curve is not None:
            index, reason = curve.point(target, tolerance, allowed), "in_reach"
            if index is None and bank_tasks > 0:
                reason = "out_of_reach"
            elif index is None:
                index, reason = curve.point(target, math.inf, allowed), "no_bank"
                if index is None:
                    reason = "no_source"
        key = ("level", LEVELS[index]) if index is not None else ("bank", reason)
        if key in by_key:  # the same decision as an earlier group: one entry
            by_key[key]["_d"].extend(d_stars)
            if reason == "in_reach":  # the level reaches some of its learners
                by_key[key]["reason"] = reason
            continue
        entry = {"_d": d_stars, "level": None, "requested_difficulty": None, "expected_difficulty": None,
                 "action": "none" if reason == "no_source" else "bank", "count": 0, "reason": reason}
        if index is not None:
            count = int(tasks_per_group) if seeds is None else min(int(tasks_per_group), int(seeds[index]))
            entry.update(level=LEVELS[index], requested_difficulty=round(curve.requested[index], 4),
                         expected_difficulty=round(curve.expected[index], 4), action="generate", count=count)
        by_key[key] = entry
        planned.append(entry)
    for entry in planned:
        d_stars = entry.pop("_d")
        entry["learners"] = len(d_stars)
        entry["d_star"] = round(float(np.median(d_stars)), 4)
    return planned


# ---------------------------------------------------------------- building the curve file
def judge_to_human(items_csv: Path) -> tuple[float, float]:
    """(intercept, slope) of the mean human rating on the judge's rating, generated check tasks."""
    import pandas as pd

    items = pd.read_csv(items_csv)
    rows = items[(items["check"] == "difficulty") & (items["kind"] == "generated")]
    rows = rows.dropna(subset=["judge_rating", "rater_1", "rater_2"])
    slope, intercept = np.polyfit(rows["judge_rating"].astype(float),
                                  (rows["rater_1"].astype(float) + rows["rater_2"].astype(float)) / 2, 1)
    return float(intercept), float(slope)


def _bank_ratings(items_csv: Path, sources: Sequence[str] = RUBRIC_SOURCES):
    """The P1-06 bank exercises of ``sources`` with their level, mean human rating and judge rating."""
    import pandas as pd

    items = pd.read_csv(items_csv)
    rows = items[(items["check"] == "difficulty") & (items["kind"] == "bank") & items["source"].isin(sources)]
    rows = rows.dropna(subset=["bank_level", "rater_1", "rater_2"]).copy()
    rows["human"] = (rows["rater_1"].astype(float) + rows["rater_2"].astype(float)) / 2
    return rows


def rubric_scale(items_csv: Path, sources: Sequence[str] = RUBRIC_SOURCES) -> tuple[float, float, int]:
    """(intercept, slope, n): the mean rating the P1-06 raters gave the bank exercises of ``sources``, on their bank
    level. Inverted by ``rubric_to_level``."""
    rows = _bank_ratings(items_csv, sources)
    slope, intercept = np.polyfit(rows["bank_level"].astype(float), rows["human"], 1)
    return float(intercept), float(slope), int(len(rows))


def curve_rows(records_csv: Path, items_csv: Path, condition: str = "C3") -> tuple[list[dict[str, Any]], dict]:
    """Per requested level: number of tasks, mean rated level (human scale) of ``condition``'s tasks, and the judge's
    mean rating of the tasks and of the reference exercises they rewrote (``yardstick_judge``)."""
    import pandas as pd

    intercept, slope = judge_to_human(items_csv)
    records = pd.read_csv(records_csv)
    rated = records[(records["condition"] == condition) & records["difficulty_judge"].notna()
                    & records["requested_level"].notna()].copy()
    rated["human"] = intercept + slope * rated["difficulty_judge"].astype(float)
    rows = []
    for level in LEVELS:
        group = rated[rated["requested_level"].astype(int) == level]
        if group.empty:
            raise ValueError(f"no rated {condition} task at requested level {level}")
        rows.append({"requested_level": level, "n": int(len(group)), "rated_level": round(float(group["human"].mean()), 3),
                     "sd": round(float(group["human"].std(ddof=1)), 3),
                     "judge": float(group["difficulty_judge"].mean()),
                     "yardstick_judge": float(group["yardstick_judge"].mean())})
    yard = rated.dropna(subset=["yardstick_judge"])
    ref_slope, ref_intercept = np.polyfit(yard["requested_level"].astype(float), yard["yardstick_judge"].astype(float), 1)
    meta = {"judge_to_human": {"intercept": round(intercept, 3), "slope": round(slope, 3),
                               "fitted_on": f"{JUDGE_TO_HUMAN_SHEET}: generated difficulty checks, mean of two raters"},
            "reference_line": (float(ref_intercept), float(ref_slope))}
    return rows, meta


def build_curves(records_csv: Path, items_csv: Path, sim_config: Path, out: Path = CURVES_PATH,
                 table: Path | None = None) -> Path:
    import pandas as pd
    import yaml

    rows, meta = curve_rows(records_csv, items_csv)
    reference_line = meta.pop("reference_line")
    scale_intercept, scale_slope, scale_n = rubric_scale(items_csv)
    scale = (round(scale_intercept, 3), round(scale_slope, 3))
    observed = yaml.safe_load(Path(sim_config).read_text(encoding="utf-8"))["class_groups"]["generators"]["observed"]
    sim_scale = observed.get("scale") or {}
    if (sim_scale.get("intercept"), sim_scale.get("slope")) != scale:  # the simulation must read ratings the same way
        raise ValueError(f"{Path(sim_config).name}: generators.observed.scale must be "
                         f"{{intercept: {scale[0]}, slope: {scale[1]}}}, got {sim_scale or None}")
    small = [round(float(observed["intercept"]) + float(observed["slope"]) * level, 3) for level in LEVELS]
    bank_rows = _bank_ratings(items_csv).dropna(subset=["judge_rating"])
    judge_slope, judge_intercept = np.polyfit(bank_rows["bank_level"].astype(float),
                                              bank_rows["judge_rating"].astype(float), 1)
    for row in rows:  # the same curve on bank levels: the primary reading, then the two sensitivity readings
        row["bank_level"] = round(rubric_to_level(row["rated_level"], scale), 3)
        row["bank_level_judge"] = round(rubric_to_level(row["judge"], (judge_intercept, judge_slope)), 3)
        row["bank_level_ref"] = round(rubric_to_level(row["judge"], reference_line), 3)
    payload = {
        "note": "Mean rated difficulty level (raters' 1-5 rubric, human scale) of a generator's tasks per requested "
                "level 1-5, and that rating on the bank's levels. Written by python -m lmsrag.service.flow curves; "
                "read by the service's generation round.",
        "rubric_to_bank": {
            "intercept": scale[0], "slope": scale[1], "n": scale_n,
            "fitted_on": f"{JUDGE_TO_HUMAN_SHEET}: the P1-06 bank exercises of {' and '.join(RUBRIC_SOURCES)}, mean of "
                         "two raters; rating = intercept + slope x bank level",
        },
        "curves": {
            "qwen3-32b": {
                "rated_level": [row["rated_level"] for row in rows],
                "bank_level": [row["bank_level"] for row in rows],
                "n": [row["n"] for row in rows],
                "source": "H7 v2, condition C3 (practice and socratic), requested level = the reference exercise's "
                          "level; judge rating on the human scale",
                **meta,
            },
            "qwen3-8b": {
                "rated_level": small,
                "bank_level": [round(rubric_to_level(value, scale), 3) for value in small],
                "source": "configs/sim.yaml class_groups.generators.observed: rated = "
                          f"{observed['intercept']} + {observed['slope']} x requested level (d_difficulty_eval, "
                          "100 tasks, mean of two raters)",
            },
        },
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if table is not None:
        frame = pd.DataFrame(rows).assign(model="qwen3-32b")
        frame = pd.concat([frame, pd.DataFrame({"requested_level": list(LEVELS), "rated_level": small,
                                                "bank_level": payload["curves"]["qwen3-8b"]["bank_level"],
                                                "model": "qwen3-8b"})], ignore_index=True)
        frame["bank_level_identity"] = frame["rated_level"].clip(LEVELS[0], LEVELS[-1])  # the reading before the fix
        frame["n"] = frame["n"].astype("Int64")
        table.parent.mkdir(parents=True, exist_ok=True)
        frame[["model", "requested_level", "n", "rated_level", "sd", "bank_level", "bank_level_judge",
               "bank_level_ref", "bank_level_identity"]].to_csv(table, index=False)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("curves", help="write lmsrag/data/service/generator_curves.json")
    c.add_argument("--records", type=Path,
                   default=config.ART / "v2" / "llm_runs_v2" / "d_llm_records.csv")
    c.add_argument("--items", type=Path, default=config.REPO / JUDGE_TO_HUMAN_SHEET)
    c.add_argument("--sim-config", type=Path, default=config.REPO / "configs" / "sim.yaml")
    c.add_argument("--table", type=Path, default=config.REPO / "reports" / "tables" / "llm_v2" / "d_llm_generator_curve.csv")
    args = ap.parse_args(argv)
    path = build_curves(args.records, args.items, args.sim_config, table=args.table)
    for key, entry in json.loads(path.read_text(encoding="utf-8"))["curves"].items():
        print(f"{key}: per requested level 1-5, rated {entry['rated_level']}, on bank levels {entry['bank_level']}")
    print(f"wrote {path} and {args.table}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
