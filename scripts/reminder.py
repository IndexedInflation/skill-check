#!/usr/bin/env python3
"""Prepare a frozen prompt or review paired reminder trials locally. Never starts workers."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
import sqlite3
import sys

sys.dont_write_bytecode = True
import check
from plan import REMINDER
from reads import classify


def prepare(case, original):
    check.require(isinstance(original, str) and original.strip(), "missing prompt")
    check.require(not original.rstrip().endswith(REMINDER.strip()), "already assisted")
    prompt = original + (REMINDER if case.get("reminder") else "")
    check.require(check.digest(prompt) == case.get("promptHash"), "prompt differs from frozen plan")
    return prompt


def first_attempts(db, cfg):
    first = {}
    for row in check.review_history(cfg, check.rows(db)):
        first.setdefault(row["id"], row)
    return first


def result(case, row):
    if not row or not row["finished"] or row.get("original"):
        return "unknown"
    obs = json.loads(row["evidence"])
    if not obs["clean"] or not obs["complete"] or obs["actual"] != case["config"] or obs.get("block"):
        return "unknown"
    if case["kind"] == "negative":
        if row["reason"] == "unwanted":
            return "unwanted"
        return "skip" if row["verdict"] == "passed" else "unknown"
    return classify(case, obs, row.get("session"))


def compare(plain, assisted, prompts):
    a, b = check.load(plain), check.load(assisted)
    check.require(isinstance(prompts, dict), "expected original prompts keyed by case ID")
    check.require(a["target"] == b["target"] and a["fingerprint"] == b["fingerprint"],
                  "target or version changed")
    other = {c["id"]: c for c in b["cases"]}
    check.require({c["id"] for c in a["cases"]} == set(other) == set(prompts),
                  "case coverage differs")
    old, new = first_attempts(plain, a), first_attempts(assisted, b)
    seen = set()
    groups = defaultdict(Counter)
    for case in a["cases"]:
        key = case["id"]
        variant = other[key]
        check.require(case["kind"] in {"blind", "indirect", "negative"}
                      and not case.get("reminder") and variant.get("reminder") is True
                      and case["mode"] in {"live", "historical"}
                      and (case["kind"] == "negative" or "loaded" in case["steps"]),
                      "requires natural read tests or negatives and a separate reminder plan")
        expected = dict(case, reminder=True, promptHash=variant["promptHash"])
        check.require(expected == variant, "case conditions differ")
        prepare(case, prompts[key])
        prepare(variant, prompts[key])
        pair = (old.get(key), new.get(key))
        for row in pair:
            if row and row["finished"]:
                check.require(row["session"] and row["session"] not in seen, "reused session")
                seen.add(row["session"])
        x, y = (result(case, r) for r in pair)
        group = groups[(case["config"], case["mode"], case.get("holdout", False))]
        group["planned"] += 1
        group["plannedNegatives" if case["kind"] == "negative" else "plannedPositives"] += 1
        if "unknown" in (x, y):
            group["unknownPairs"] += 1
            continue
        if case["kind"] == "negative":
            group["negativePairs"] += 1
            group["plainUnwanted"] += int(x == "unwanted")
            group["assistedUnwanted"] += int(y == "unwanted")
        else:
            group["positivePairs"] += 1
            group["plainReads"] += int(x == "read")
            group["assistedReads"] += int(y == "read")
            group["gained"] += int(x != "read" and y == "read")
            group["lost"] += int(x == "read" and y != "read")
            for side, row, outcome in zip(("plain", "assisted"), pair, (x, y)):
                events = json.loads(row["evidence"])["events"]
                steps = [e[1] for e in events]
                interrupted = outcome == "read" and "blocked" in steps[:steps.index("loaded")]
                group[side+"ReadsAfterInterruption"] += int(interrupted)
                group[side+"TaskPasses"] += int(row["verdict"] == "passed")
    return [dict(config=c, mode=m, holdout=h, **counts)
            for (c, m, h), counts in sorted(groups.items())]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["prompt", "compare"])
    cli.add_argument("run")
    cli.add_argument("case_or_assisted_run")
    args = cli.parse_args()
    try:
        data = json.load(sys.stdin)
        with closing(check.open_db(args.run)) as db:
            if args.action == "prompt":
                case = next(c for c in check.load(db)["cases"] if c["id"] == args.case_or_assisted_run)
                print(prepare(case, data), end="")
            else:
                with closing(check.open_db(args.case_or_assisted_run)) as second:
                    print(json.dumps(compare(db, second, data), indent=2))
    except (StopIteration, KeyError, TypeError, OSError, sqlite3.Error, json.JSONDecodeError):
        sys.exit("Invalid run, case or input")
    except ValueError as exc:
        sys.exit(str(exc))
