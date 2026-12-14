"""First-attempt reads are distinct from execution and final answer quality."""
from availability import exclusion
from collections import Counter, defaultdict


def label(case):
    if not case.get("reminder"):
        return case["kind"]
    return "assisted-natural" if case["kind"] == "blind" else "assisted-" + case["kind"]


def classify(case, observation, session_hash=None):
    """Count only investigator-confirmed target reads before relevant work."""
    if case.get("mode")=="historical" and exclusion(case, observation, session_hash):
        return "unknown"
    if (not observation.get("clean") or not observation.get("complete")
            or observation.get("actual") != case["config"] or observation.get("block")
            or observation.get("fault") in {"wrong-version", "stale"}):
        return "unknown"
    events = observation.get("events", [])
    if not events:
        return "unknown"
    work_started = False
    loaded = False
    late = False
    for _, step, source, _ in events:
        if step == "loaded":
            if source != "trace":
                return "unknown"
            if not loaded:
                late = work_started or observation.get("fault") == "late"
            loaded = True
        elif step in {"applied", "executed", "reused", "verified"}:
            work_started = True
        elif step == "skipped":
            return "unknown"
    if loaded:
        return "late" if late else "read"
    return "miss" if work_started else "unknown"


def section(cases, first, observations):
    groups = defaultdict(Counter)
    interrupted = Counter()
    for case in cases:
        if case["mode"] not in {"live", "historical"} or "loaded" not in case["steps"]:
            continue
        if case["kind"] in {"negative", "control", "failure"}:
            continue
        row = first.get(case["id"])
        result = "unknown"
        if row and row["finished"] and not row.get("original"):
            result = classify(case, observations[row["number"]], row.get("session"))
        group = (case["config"], case["mode"], label(case),
                 "holdout" if case.get("holdout") else "baseline")
        groups[group][result] += 1
        if result == "read":
            for event in observations[row["number"]]["events"]:
                if event[1] == "loaded":
                    break
                if event[1] == "blocked":
                    interrupted[group] += 1
                    break
    if not groups:
        return []
    lines = ["", "## Skill reads before work", "",
             "First attempts requiring a read. Historical read rates exclude unknowns. Unknown includes pending cases. A read alone cannot pass the task.",
             "", "|Configuration|Mode|Kind|Set|Read / planned|Missed|Late|Unknown|Reads after interruption|",
             "|---|---|---|---|---|---|---|---|---|"]
    for group, counts in sorted(groups.items()):
        total = sum(counts.values()) - (counts["unknown"] if group[1]=="historical" else 0)
        fraction = f"{counts['read']}/{total}" if total else "—"
        lines.append("|" + "|".join([*group, fraction,
                                    *(str(counts[key]) for key in ("miss", "late", "unknown"))]) + "|")
        lines[-1] += str(interrupted[group]) + "|"
    return lines
