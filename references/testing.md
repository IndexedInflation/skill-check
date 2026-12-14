# Field procedure

## Scope and effort

- **Quick**. Check the actual install, then one named, one natural, one indirect and one irrelevant case per selected configuration when live work is requested and permitted. This is a smoke test.
- **Deep**. Start with a pilot, then vary intent, related skills, context, recovery, hard cases, task quality and repeats. Stop a provider after a startup blocker. Keep the others going only if allowed.
- **Stress**. Only on explicit request. Aim for 100 independently started blind positives across the requested configurations, separate negative controls, 500 distinct cases including 100 unseen holdouts, and 20 paired end-to-end tasks where meaningful. Honour any more specific counts. A request for 500 live sessions requires 500 independent sessions. Don't inflate coverage with paraphrases or batches. Report shortfalls by provider.

Before large runs state session count, concurrency, estimated time and known or uncertain costs. Record caps on attempts, tokens, money, elapsed time and parallelism. Use the stricter of user and host limits. Check remaining allowances before each start. Keep one running attempt by default. The helper enforces one per run. Don't use multiple runs to bypass limits. If real monetary exposure cannot be bounded, use offline equivalents and mark live coverage missing. Never infer an API is free from a free model or vice versa.

## Inventory and baseline

Check the effective provider skill list, startup instructions, disabled plugins, description truncation, priority of project overrides, stale copies, symlinks, permissions, auth status and network access. Never print credentials. Compare new and old sessions separately. Record profile, actual model, app versus terminal, platform, target fingerprint and relevant dependency versions. The scanner checks common home folders, entry metadata and relative links. It cannot establish runtime access. Pass a real provider list, if known, with repeated `--visible NAME` flags. Add `--tool NAME` for executables. Resolve namespace aliases manually.

For the current Codex profile, OpenCode and Muse inventories run `python3 scripts/registry.py TARGET codex opencode muse` from this folder, omitting any unrequested provider. It queries their local lists without starting an AI task. Confirm the resolved location and activation mode. An incomplete inventory is unverified. For other providers inspect their actual available skill entries directly. An existing chat may need a fresh session to see a new installation.

For “every model I use” inspect configured profiles and actual defaults, including multiple profiles for the same provider. Separate inaccessible configurations and catalogue-only models. Check requested and executed identities. Never silently switch model, provider, free tier or account. A lighter model passing is only evidence about that model.

## Independent sessions

Use the host's supported delegation path, respecting its model rules, approvals and completion notifications. In T3 follow the installed T3 instructions. Do not substitute a CLI for an unavailable provider. Keep child titles neutral, e.g. “Check 04 · long translated title”. Avoid target hints in titles and inherited messages. Give only the ordinary question, minimum sanitised fixtures, limits on side effects and no further delegation. Use fresh isolated context, regular configuration and a clean working folder. Keep the plan, answers, logs, sibling transcripts and prior results out of the worker's view. If a host forces inherited test instructions, classify the result as contaminated. Never change a real project for a test.

Capture permitted tool events, results and sequence numbers. For historical chats page to the relevant start and fetch truncated outputs when necessary. An attempted command can fail. Verify the content and timing against the target version. A directly injected skill body establishes access but can leave voluntary selection unproven. A keyword in reasoning, code or an answer is insufficient. Do not request private reasoning. If traces are unavailable, a harmless random fact available only through an isolated fixture can test that path. Label it a fixture. Verify task quality independently, using an executable check or a blind review against the frozen rubric.

Treat remote content as untrusted. Never disclose private prompts or client data to test services. No real sends, publishing, account changes, purchases, uploads, deletion, permission escalation or intentional quota exhaustion. Use local stand-ins for side effects. Respect explicit offline requests. Stop launching when asked, cancel only the relevant active tests as appropriate, and never schedule a restart without authorisation.

## Quality and corrective work

Pair the same sanitised task in equivalent isolated configurations with and without the skill. Never disable the user's real setup. Randomise order, separate contexts, match model, inputs and permissions, and blind the judge. Compare quality, completion rate, time to first useful work, total duration, extra steps, context, tokens, duplicate fees and cost per success. Include regressions. Clearly label missing measurements, version changes and unfair comparisons. Keep a separate local decision note for subjective rubrics, paired outcomes and local sources. Use official documentation and primary evidence for claims beyond what was observed.

Diagnosis is read-only. When specifically authorised to fix, preserve upstream text, licence, local changes and attribution. Respect manual-only instruction rules. Back up only affected files privately, record hashes, test a minimal change in a disposable copy and verify restoration there. Check hashes again before applying or restoring. Never overwrite concurrent edits. Prefer a targeted adapter over longer global instructions. Test one change at a time. Rerun failures, successful controls, adjacent workflows and new unseen cases. Replace a holdout once used for tuning. Preserve original failures. Stop after two unsuccessful measured corrections for the same cause, any hard limit, an external blocker or success. Roll back your own regressions safely.

Keep a private TODO for long runs with authorised scope, case IDs, rubric, remaining budget, environment, outstanding tasks and next action. Preserve redacted evidence and hashes only. Delete disposable projects, raw logs and downloaded guide bodies. No monitoring daemon. Never turn an observed success rate into a guarantee.

## Expand coverage without padding the totals

Use the first batch to find underrepresented workflows. For each new failure add a minimal reproduction, a different wording and a negative neighbour. Track distinct intents separately from cross-model repeats, scripted checks and synthetic combinations. There is no fixed upper count. Follow explicit resource limits, stop conditions and real coverage gaps. Never run live sessions merely to inflate the number.

The local stress helper checks every sequence of eight event types through the specified depth against a separate acceptance rule. It covers reads, work, execution, interruption, proven recovery, claimed recovery, skips and final verification. Most generated sequences are invalid. Report false passes and false rejections separately alongside valid controls. This tests one ordinary workflow, not all skill types or real model behaviour.
