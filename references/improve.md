# Improvement loop

## 1. Pin down what broke

Record a sanitised reproduction before changing anything. Keep the user's real task and an independent outcome check. For example, “the guide was read” tests access, while “the repaired calculation matches the manually checked result” tests usefulness. Keep the check for both.

| Symptom | First experiment | What should change |
|---|---|---|
| Missing even by name | Check the exact installed copy, permission, effective skill list and a clean session | Correct version becomes readable |
| Named succeeds, ordinary request misses | Compare current description against one small revision, holding other instructions fixed | Improved blind selection without more unwanted activations |
| Wrong tool or guide | Log the shortlist, validate the ID, inspect returned content and check for ambiguity | Right resource is usable before work starts |
| Correct skill, poor output | Test the critical instruction or helper against a minimal fixture | End product passes the same independent rubric |
| Triggering on unrelated tasks | Add close negative cases and narrow the proven overlap | Fewer false triggers without losing positive coverage |
| Cost or delay | Measure repeated requests, warm and cold access, result size and bill | Equal output with lower measured overhead |
| Provider outage | Preserve the evidence and remaining scope | Only a verified recovery clears the block |

Don't fix a provider outage with prompt changes. Follow the owner's restrictions on manual-only changes. Preserve vendor files. Use a private backup, reversible patch and disposable trial. Verify hashes before deployment or rollback. Avoid installing always-on hooks.

## 2. Compare honestly

Keep one unchanged baseline. Match prompt, input, environment, provider, mode, profile and rubric. Alternate execution order where practical. If comparing skill enabled vs disabled, isolate both environments. Avoid disabling real global settings. Never tell a blind worker which version it is testing.

Use `python3 scripts/check.py compare OLD NEW`. Only matched failed-to-passed cases count as gains. List regressions, lost coverage and incompatible cases separately. Time, token and cost changes are after minus before on matching first-pass successes only. Positive deltas mean higher usage. Compare like for like. Avoid averaging missing measurements as zeros. Measure the user-visible result separately from bookkeeping speed.

## 3. Decide whether to keep it

Repeat the original failure, a near miss, an unrelated control and previously unseen examples. Check affected providers and older workflows. Holdout prompts must stay separate from tuning. Once examined for a fix, replace them before claiming another independent test. Keep new regressions visible even if total accuracy went up. Revert the change if a critical safety or correctness check regresses. Stop after two unsuccessful measured corrections of the same cause and explain the remaining limitation.

A request to improve a skill permits work on that skill within scope. It does not permit live purchases, external actions, edits to unrelated instructions or permanent permission changes.
