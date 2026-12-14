#!/usr/bin/env python3
"""Offline synthetic read detection and control checks. No agents or API calls."""
import argparse
import json
import sys
import time
sys.dont_write_bytecode = True
from trace import extract
from check import score


def run(count):
    start = time.perf_counter()
    hits = missed = false_matches = bad_controls = 0
    control = dict(config="local", kind="negative", mode="fixture", steps=["skipped", "verified"])
    for i in range(count):
        name = f"demo-{i}"
        body = f"# Guide {i}\nCheck the example → {i * 7}."
        newline = "\r\n" if i % 2 else "\n"
        entry = f"---\nname: {name}\n---\n{body}".replace("\n", newline)
        heading = f"# Skill: {name}\n\n" if i % 3 else ""
        payload = f'<skill_content name="{name}">\n{heading}{body}\n</skill_content>'
        tool = dict(toolName="skill", input=dict(name=name), output=payload)
        event = dict(type="dynamic_tool", position=i, status="completed", text=json.dumps(tool))
        invalid = [
            dict(event, status="failed"), dict(event, textTruncated=True),
            dict(event, visibility="inherited"), dict(event, type="assistant_message"),
            dict(event, text=json.dumps(dict(tool, output=payload.replace(body, body[:-1])))),
            dict(event, text=json.dumps(dict(tool, isError=True))),
            dict(event, text=json.dumps(dict(tool, input=dict(name=name+"-other")))),
        ]
        for index, item in enumerate([event]+invalid):
            matched = any(r["candidate"] == "body-match" for r in extract([item], name, entry))
            if index == 0:
                hits += matched
                missed += not matched
            else:
                false_matches += matched
        for step in ("loaded", "skipped"):
            events = [[i, step, "trace", "event"], [i+1, "verified", "review", "answer"]]
            status, _ = score(control, dict(events=events, actual="local", complete=True, clean=True))
            bad_controls += (status == "passed") != (step == "skipped")
    return dict(mode="synthetic", liveSessions=0, samples=count, checks=count*10,
                validReads=count, invalidEvents=7*count, controlDecisions=2*count, hits=hits, missed=missed,
                falseMatches=false_matches, incorrectControls=bad_controls,
                seconds=round(time.perf_counter()-start, 4))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=2000)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("samples must be positive")
    result = run(args.samples)
    print(json.dumps(result, indent=2))
    sys.exit(int(any(result[key] for key in ("missed", "falseMatches", "incorrectControls"))))
