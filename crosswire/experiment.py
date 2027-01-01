"""One training pass, then three paired policies with no evaluation updates."""

import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from check_puzzle import check

from .creator import feature, update
from .editor import chance, select
from .player import play
from .utils.exceptions import PuzzleValidationError


def save(path, data):
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8"
    )


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def score(plays):
    scores = {p["persona"]: p["words_solved"] for p in plays}
    return dict(
        scores=scores,
        in_band=sum(5 <= n <= 6 for n in scores.values()),
        distance=sum(max(0, 5 - n, n - 6) for n in scores.values()),
        quit=[p["persona"] for p in plays if p["gave_up"]],
    )


def train(state, words, plays, prior):
    by_id = {w["id"]: w for w in words}
    attempts = Counter(
        feature(p["persona"], by_id[m["word"]]) for p in plays for m in p["attempts"]
    )
    before = {k: chance(state, k, prior) for k in attempts}
    update(state, words, plays)
    delta = {k: [round(before[k], 4), round(chance(state, k, prior), 4)] for k in attempts}
    key = max(delta, key=lambda k: abs(delta[k][1] - delta[k][0]))
    who, kind, scope = key.split("/")
    low, high = delta[key]
    place = "within" if scope == "home" else "outside"
    explanation = (
        f"{who.replace('_', ' ').capitalize()} · {kind} clues {place} specialty. "
        f"Estimated success moved from {low:.0%} to {high:.0%} after {attempts[key]} attempts. "
        f"Future boards now count each such clue as {high:.2f} expected solves before quitting."
    )
    return dict(
        rate_before_after=delta,
        attempt_counts=dict(attempts),
        not_reached=24 - sum(attempts.values()),
        largest_change=explanation,
    )


def evaluate(dataset, params, out):
    days = list(dataset)
    if len(days) != 8 or sorted(set(days)) != days:
        raise ValueError("Use eight distinct chronological dates")
    out.mkdir(parents=True, exist_ok=True)
    state, log, rows, boards, audits = {}, [], [], [], {}
    for i, day in enumerate(days):
        training = i < 5
        name = f"round-{i + 1}" if training else f"final-{i - 4}"
        options, audit = select(dataset[day], day, state, params)
        audits[day] = audit
        results = {}
        for policy in ["learned"] if training else ["neutral", "fixed", "learned"]:
            grid, words = options[policy]
            plays = play(words, dataset[day])
            public = [{k: v for k, v in w.items() if k not in ("tier", "proper")} for w in words]
            puzzle = dict(puzzle_id=name, news_date=day, grid=grid, words=public, plays=plays)
            errors = check(puzzle)
            if errors:
                raise PuzzleValidationError(str(errors))
            prefix = "" if policy == "learned" else policy + "-"
            save(out / f"{prefix}{name}.json", puzzle)
            results[policy] = score(plays)
            print(day, policy, *results[policy]["scores"].values(), flush=True)
        if training:
            change = train(state, words, plays, params.learning.bayesian)
            log.append(
                dict(
                    round=i + 1,
                    day=day,
                    **results["learned"],
                    **change,
                    headlines=audit["choices"]["learned"]["headlines"],
                    selection=audit,
                )
            )
            if i == 4:
                frozen = digest(state)
                save(out / "policy.json", state)
                save(out / "improvement.json", log)
        else:
            if digest(state) != frozen:
                raise RuntimeError("Policy changed during evaluation")
            rows.append(dict(day=day, results=results, selection=audit))
            boards.append(puzzle)
    metrics = {}
    for k in ("neutral", "fixed", "learned"):
        r = [item["results"][k] for item in rows]
        metrics[k] = dict(
            in_band=sum(x["in_band"] for x in r),
            mean_distance=round(sum(x["distance"] for x in r) / 9, 3),
            quits=sum(len(x["quit"]) for x in r),
        )
    comparison = dict(
        metrics=metrics,
        days=rows,
        policy_sha256=frozen,
        input_sha256=digest(dataset),
        settings=params.model_dump(mode="json"),
    )
    save(out / "comparison.json", comparison)
    print(json.dumps(metrics, indent=2))
    return dict(log=log, comparison=comparison, puzzles=boards)


def verify(out):
    checker = Path(__file__).resolve().parents[1] / "check_puzzle.py"
    files = [out / f"final-{i}.json" for i in (1, 2, 3)]
    subprocess.run([sys.executable, str(checker), *map(str, files)], check=True)
