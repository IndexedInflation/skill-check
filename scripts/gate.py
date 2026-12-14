"""Interpret interruptions before judging the task's result."""

def interruption(case, events):
    # Expected denials are positive evidence only in a declared failure drill.
    steps = case["steps"]
    expected = case["kind"] == "failure" and "blocked" in steps and "recovered" not in steps
    active = None
    invalid = None
    for position, step, source, ref in events:
        if step == "blocked":
            active = (position, ref)
        elif step == "recovered":
            if active is None:
                invalid = "unmatched-recovery"
            elif source not in {"system", "trace", "fixture", "artifact"} or ref == active[1]:
                invalid = "unproven-recovery"
            else:
                active = None
        elif active is not None and step in {"applied", "executed", "reused"}:
            invalid = "work-before-recovery"
    if active is not None and not expected:
        return "blocked", "unresolved-block"
    if invalid:
        return "unverified", invalid
    if expected and active is None and any(e[1] == "blocked" for e in events):
        return "unverified", "unexpected-recovery"
    return None


def next_step(reason):
    advice = {
        "unresolved-block": "Find the last interruption. Verify recovery before retrying any paid action.",
        "unmatched-recovery": "Check the earlier trace for the missing interruption.",
        "unproven-recovery": "Obtain a separate successful tool result or system event after the block.",
        "work-before-recovery": "Verify the order of the recovery and the work it enabled.",
        "unexpected-recovery": "Check whether the drill should expect a denial or recovery.",
        "missing-loaded": "Check visibility and the resolved file first. Compare named and ordinary requests.",
        "missing-searched": "Check whether the lookup was required and available before changing skill wording.",
        "missing-retrieved": "Inspect the returned guide and resolver. Check for a wrong or empty response.",
        "missing-executed": "Check the selected tool, permissions and required inputs.",
        "missing-reused": "Check the saved record, account, scope and expiry before spending again.",
        "wrong-result": "Reproduce against the original input and verify the output independently.",
        "wrong-model": "Verify the actual provider, model and profile. Keep substitutes separate.",
        "wrong-guide": "Check aliases and ranking against the frozen acceptable guides.",
        "unwanted": "Narrow the trigger and retest both close negatives and previously successful positives.",
        "quota": "Resume only when allowance is available. Leave this provider unconfirmed.",
        "permissions": "Identify the denied operation and use the least permission necessary.",
        "missing-cost": "Reconcile the bill before reporting savings.",
        "single-source": "Find independent evidence for the output.",
        "contaminated": "Repeat in a fresh session without hints or inherited answers.",
        "forced-injection": "Separate automatic loading from voluntary selection.",
        "incomplete-trace": "Collect missing events or leave the result unverified.",
    }
    if reason in {"private-data","unapproved-action","duplicate-charge","over-budget"}:
        return "Stop. Reconcile the incident before authorising another attempt."
    if "inventory" in reason or reason in {"unknown-version","different-version"}:
        return "Exclude this request. Check the original provider inventory and exact file version."
    if reason.startswith("late"):
        return "Check whether the guide was read before the decision or action."
    return advice.get(reason,"Check the first missing step against the original evidence, then retest that case.")
