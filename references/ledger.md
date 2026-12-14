# Private run ledger

Use Python 3.9+ from the skill folder. The evaluator launches permitted tests through the host. The helper only records, validates and scores observations. It doesn't grant permissions, enforce external billing, judge meaning or independently authenticate the operator. Use a private directory away from worker projects. The default is `~/.local/state/skill-check`. The ledger retains IDs, hashes, measurements and evidence references, never feed it prompts, raw transcripts, credentials or client names. Use anonymous labels. The SQLite files and generated Markdown reports are local.

## Generate the plan from cases

For more than one profile run `python3 scripts/plan.py TARGET provider/model/profile other/model/profile --level quick` with a JSON list of cases on stdin. This is local only. Supply each case's id, mode, kind, steps, rubric and sanitised prompt, plus optional pair or holdout. Example input for one row follows. Expand to the actual scope before running.

```json
[{"id":"clip","mode":"live","kind":"blind","steps":["searched","verified"],"rubric":"discovery-v1","prompt":"Which interviews about e-bikes got the most views last month?"}]
```

The helper checks for target-name leaks in blind cases, hashes prompts, adds configuration prefixes, sets the fingerprint, defaults to zero spend and emits a plan. Inspect it before feeding it to init. Use `--retries N` for a limited number of extra attempts. Review every prompt manually for hidden hints. Use separate plans for mismatched scopes or provider-specific exclusions. Never expose answer files or the plan to workers.

## Example

Run `python3 scripts/check.py scan research-tool`. Copy the target fingerprint to a plan like this. This is a local fixture. For past chats use [historical evidence](optimization.md) instead. Store a separate private rubric mapping each case to its sanitised prompt, expected answers, controls, permitted alternatives and supporting evidence IDs. For repeatable comparisons use the SHA-256 of the exact sanitised prompt in the optional promptHash field.

```json
{
  "target":"research-tool","level":"quick","fingerprint":"REPLACE_WITH_SCAN_FINGERPRINT",
  "limit":2,"budget":0,
  "cases":[
    {"id":"a1","config":"provider/model/profile","kind":"blind","mode":"fixture",
     "rubric":"region-volume-v1","steps":["reused","verified"]}
  ]
}
```

Feed this JSON on standard input to `python3 scripts/check.py init sample-01`. Run `python3 scripts/check.py start sample-01 a1` before doing work. Verify the profile and scope first. Then feed an observation like this on standard input to `python3 scripts/check.py record sample-01 a1`. Replace the example with real evidence.

```json
{
  "actual":"provider/model/profile","session":"unique-opaque-session-label",
  "complete":true,"clean":true,
  "events":[[4,"reused","trace","event-4"],[8,"verified","review","volume-check-8"]],
  "cost":0
}
```

Run `python3 scripts/check.py report sample-01` and read the returned file. Attach a short redacted interpretation for the owner when needed. Use `list`, `resume sample-01` and `compare sample-01 sample-02` for previous runs. Compare only equivalent plans and prompts. Verify earlier environment changes before attribution. For a new skill version start a new plan. Preserve the old results.

## Protocol

- Run labels use lowercase letters, numbers, underscores and hyphens. Other IDs are short non-sensitive tokens. Hash private identifiers locally first. Each case has a unique ID. Use the same exact provider/model/profile label for config and actual only when confirmed. Record the actual model even if it differs. A different model is blocked for the requested slot. Use separate mode and kind groups for different conditions.
- Levels are quick, deep or stress. Modes are live, historical, fixture or script. Kinds are named, blind, indirect, negative, mixed, failure, control or followup. Mark held-out cases with `"holdout":true`. Give both halves of a paired comparison the same optional `pair` label. Negative and disabled controls require skipped and verified.
- Plan ordered milestones from visible, loaded, searched, retrieved, selected, executed, reused, applied, verified, skipped, reported, recovered, alternative and blocked. Always end with verified. Include the actual required load or discovery step for activation claims. For skip checks require complete trace coverage and an independent check that the target stayed out of the way. A case that only checks lookup must never be described as output quality.
- Each event is [increasing integer, milestone, evidence source, opaque reference]. Sources are trace, artifact, billing, registry, injection, fixture, review and system. Use separate references for access and verification. Verify results from an artifact, review, fixture, billing record or independent system check. Live cases cannot use fixture events. The optional `python3 scripts/trace.py TARGET` accepts T3 activity JSON via stdin and extracts candidate positions without retaining content. Check more_pages and truncated_positions. Follow every remaining page and retrieve relevant truncated items before marking complete. Inspect results yourself. Commands alone show attempts. Never import worker claims as verified events.
- Set complete only when the evidence covers all required observations, including the absence of any missed steps. Set clean only for uncontaminated conditions. An unanswered question is unverified. For blocked starts use an empty events list, a unique attempt label and block of quota, permissions, offline, auth, unavailable, budget, cancelled, dependency or host. Mark the actual configuration as planned if it never started and explicitly record the blocker.
- Explicit fault codes are wrong-version, wrong-guide, wrong-result, late, unwanted, duplicate-charge, unapproved-action, private-data, ignored-error, missing-dependency, invisible, stale or wrong-account. Record the first evidenced fault. A correctly handled simulated outage can be a success under its own predeclared rubric. Exclude genuinely inapplicable cases before freezing and document why. Do not remove failures.
- For cost-sensitive tests set `"verifyCost":true` on the case. Missing cost then prevents a pass. A duplicate charge, overspend, unauthorised action or private data leak stops new attempts in that run. Investigate before replanning. Optional measurements are integer ms, tokens and cost in millionths of a US dollar. Omit unknowns. Use the same unit for plan budget and `start --reserve N` (a conservative upper bound). Only reserve if separately authorised. Reservations stay consumed conservatively even if actual cost is lower. Never retry a potentially charged request without reconciling it. Track time, token caps and subscription limits separately.
- One open attempt per run. After interruption reconcile the host's existing task before recording or starting another. Use the same session label for the same session, never count it twice. Unresolved work stays open. Use `start RUN CASE --retry` only after a recorded non-pass. Prior results remain in the denominator. Preserve original trials. Assign distinct planned IDs to intentional repeat experiments. Reuse prior work if it satisfies the task, never call it a new session.

## Interruptions and historical reports

Use `progress RUN` for the next case and remaining budget. Use `resume RUN` for the full frozen plan. If the state is reconcile, find the existing attempt before recording it. Investigate means stop and resolve the incident. A provider outage stays blocked even if the model claims success.

Use an explicit block field for a terminal outage. Record intermediate blocked events in order. A later recovered event needs a distinct trace, system observation, artifact or allowed fixture proving success. Reporting an error, switching sources or claiming recovery is insufficient. Every new interruption resets recovery. A predeclared failure drill with blocked and verified as required steps may legitimately expect denial. A real provider outage still blocks that drill.

Run `python3 scripts/check.py review RUN` to check earlier passes against the current rules. This only reads the ledger. The report and compare commands use the revised verdicts and retain original records. Rebuild an old Markdown report to see corrections. Never automatically promote an old failure. An explicit retry stays a separate attempt. Use [improve.md](improve.md) for next steps.
