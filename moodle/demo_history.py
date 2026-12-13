"""Give the learners of the local demo course (TOAN-DEMO) a history that differs from one learner to the next.

- hs01-hs03 (strong): answer hard exercises, almost all right;
- hs04-hs06 (medium): answer middle exercises, about two in three right;
- hs07-hs09 (weak): answer easy exercises, mostly wrong;
- hs10: no history, a new learner.

Skills: Percent-Of and Unit-Rate, 12 answers each (the class overview and the recommendations show the three levels),
and junyi:statistics, 10 of its 12 bank exercises. A generation round on junyi:statistics then splits the class into
three clean groups: the weak learners and the new one are served by the bank (out of the generator's reach), the
medium ones get a level 2 task and the strong ones level 4 tasks (planned on the live service, 12/12/2026). Percent-Of
and Unit-Rate are no good for that: their banks are large, so only the new learner lacks tasks.

The answers go through Moodle (``local/aitutor/cli/replay_answers.php``, the practice page's path) and the service
grades them, so attempts, mastery and every page are those of real answers. Only the choice of answer is scripted: a
right answer is the bank exercise's key, read from the service database (local demo only); a wrong one is the key
changed. Run it once on a course without history: the attempt keys make a second run send nothing new.

    python moodle/demo_history.py          # the demo stack must be up: bash moodle/dev.sh up
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

MOODLE_DB = "moodle-docker-db-1"
MOODLE_WEB = "moodle-docker-webserver-1"
SERVICE_DB = "deploy-db-1"
COURSE = "TOAN-DEMO"
SKILLS = {"Percent-Of": 12, "Unit-Rate": 12, "junyi:statistics": 10}   # answers per learner
# Right answers per skill, in the order of SKILLS; a level and the learner's place in it.
LEARNERS = {
    "hs01": ("strong", 0, (12, 12, 10)), "hs02": ("strong", 1, (11, 11, 9)), "hs03": ("strong", 2, (11, 10, 9)),
    "hs04": ("medium", 0, (8, 8, 7)), "hs05": ("medium", 1, (7, 8, 6)), "hs06": ("medium", 2, (7, 7, 6)),
    "hs07": ("weak", 0, (3, 4, 2)), "hs08": ("weak", 1, (3, 3, 2)), "hs09": ("weak", 2, (2, 3, 2)),
}
# Part of a skill's exercises (sorted by difficulty) each level answers, when the bank is large.
SEGMENTS = {"weak": (0.0, 0.3), "medium": (0.35, 0.65), "strong": (0.7, 1.0)}


def query(container: str, sql: str, service: bool = False) -> object:
    """One JSON value from psql in a container."""
    if service:
        command = ["docker", "exec", "-e", f"Q={sql}", container, "sh", "-c",
                   'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "$Q"']
    else:
        command = ["docker", "exec", container, "psql", "-U", "moodle", "-d", "moodle", "-tAc", sql]
    out = subprocess.run(command, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()
    return json.loads(out) if out else None


def pattern(n: int, right: int) -> list[bool]:
    """n answers with ``right`` right ones; the wrong ones spread over the first four fifths (learning shows)."""
    answers = [True] * n
    wrong = n - right
    for k in range(wrong):
        answers[int((k + 0.5) * n / wrong * 0.8)] = False
    return answers


def pick(tasks: list[dict], level: str, place: int, n: int) -> list[dict]:
    """The exercises one learner answers: the whole bank's matching part when it is small, else n of the level's
    segment, spread out and shifted by the learner's place so learners of one level answer different ones."""
    if len(tasks) <= n + 2:  # junyi:statistics: 12 exercises, 10 answers
        start = {"weak": 0, "medium": (len(tasks) - n) // 2, "strong": len(tasks) - n}[level]
        return tasks[start:start + n]
    lo, hi = SEGMENTS[level]
    segment = tasks[int(lo * len(tasks)):int(hi * len(tasks))]
    step = max(1, len(segment) // n)
    chosen = [segment[(place + k * step) % len(segment)] for k in range(n)]
    return sorted(chosen, key=lambda task: task["difficulty"])


def wrong_answer(key: str) -> str:
    value = float(key)
    wrong = value + 1 if value == int(value) else round(value * 1.2, 4)
    if wrong == value:
        wrong = value + 1
    return str(int(wrong)) if wrong == int(wrong) else str(wrong)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print the plan, send nothing")
    args = parser.parse_args()

    course = query(MOODLE_DB, f"select id from m_course where shortname = '{COURSE}'")
    if course is None:
        raise SystemExit(f"No course {COURSE}: run bash moodle/dev.sh up first")
    names = ", ".join(f"'{name}'" for name in LEARNERS)
    done = query(MOODLE_DB, f"select count(*) from m_local_aitutor_attempt a join m_user u on u.id = a.userid "
                            f"where a.courseid = {course} and u.username in ({names})")
    if done:
        print(f"Note: these learners already have {done} attempt(s) in {COURSE}; the new answers come on top.")
    skills = ", ".join(f"'{skill}'" for skill in SKILLS)
    local = query(MOODLE_DB, "select json_agg(json_build_object('taskid', taskid, 'skill', skilltag)) from "
                             f"m_local_aitutor_task where courseid = {course} and taskid like 'bank-%' "
                             f"and status = 'approved' and skilltag in ({skills})") or []
    ids = ", ".join(f"'{task['taskid']}'" for task in local)
    keys = {row["id"]: row for row in query(
        SERVICE_DB, "select json_agg(json_build_object('id', t.task_id, 'key', t.answer_key, "
                    "'difficulty', coalesce(d.estimate, t.difficulty))) from tasks t "
                    f"left join task_difficulty d using (task_id) where t.task_id in ({ids})", service=True) or []}
    by_skill: dict[str, list[dict]] = {skill: [] for skill in SKILLS}
    for task in local:
        row = keys.get(task["taskid"])
        if row is not None and row["key"] is not None:
            by_skill[task["skill"]].append({"taskid": task["taskid"], "key": str(row["key"]),
                                            "difficulty": float(row["difficulty"])})
    for skill, tasks in by_skill.items():
        tasks.sort(key=lambda task: (task["difficulty"], task["taskid"]))
        if len(tasks) < SKILLS[skill]:
            raise SystemExit(f"{skill}: {len(tasks)} bank exercise(s) in the class pool; run a generation round on "
                             "it once as the teacher (a class without history gets bank exercises only)")

    answers = []
    for username, (level, place, rights) in LEARNERS.items():
        summary = []
        for (skill, n), right in zip(SKILLS.items(), rights):
            for task, ok in zip(pick(by_skill[skill], level, place, n), pattern(n, right)):
                seed = int(hashlib.sha256(f"{username}:{task['taskid']}".encode()).hexdigest()[:8], 16)
                answers.append({"username": username, "taskid": task["taskid"],
                                "answer": task["key"] if ok else wrong_answer(task["key"]),
                                "rtms": 25000 + seed % 95000, "key": f"demo-{username}-{task['taskid']}"})
            summary.append(f"{skill} {right}/{n}")
        print(f"{username} ({level}): " + ", ".join(summary))
    print(f"hs10: no history; {len(answers)} answers in all")
    if args.dry_run:
        return
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "demo_answers.json"
        path.write_text(json.dumps(answers), encoding="utf-8")
        subprocess.run(["docker", "cp", str(path), f"{MOODLE_WEB}:/tmp/demo_answers.json"], check=True)
    subprocess.run(["docker", "exec", MOODLE_WEB, "php", "public/local/aitutor/cli/replay_answers.php",
                    "--file=/tmp/demo_answers.json"], check=True)
    subprocess.run(["docker", "exec", MOODLE_WEB, "rm", "-f", "/tmp/demo_answers.json"], check=True)


if __name__ == "__main__":
    main()
