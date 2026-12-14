![Skill Check — Find, use, verify](assets/skill-check.svg)

**Does your AI agent actually use the skills you install?** Skill Check helps you test that with everyday prompts, inspect what the agent did and verify the result.

[Download Skill Check v1.0.0](https://github.com/IndexedInflation/skill-check/releases/download/v1.0.0/skill-check.zip) · [Release notes](https://github.com/IndexedInflation/skill-check/releases/tag/v1.0.0) · [MIT licence](LICENSE)

## Try it

Ask your agent to run a check on a skill you already have.

> Run Skill Check on my PDF skill. Check the installation first. Then test whether an agent uses it without being told its name. No paid calls.

For example, a fresh agent might receive “Which invoice has the earliest due date?” alongside two sample PDFs. Skill Check looks for evidence that the agent opened the right skill, used it before answering and picked the right invoice. A correct guess alone doesn't establish skill use.

## Install

Download the ZIP above. Extract it and move the **skill-check** folder into your agent's skills directory. The file directly inside the folder should be [SKILL.md](SKILL.md). Start a fresh chat.

For agents that read the shared skills folder, you can also install with Git on macOS or Linux.

```sh
mkdir -p "$HOME/.agents/skills"
git clone --depth 1 --branch v1.0.0 https://github.com/IndexedInflation/skill-check.git "$HOME/.agents/skills/skill-check"
```

For Claude Code, use `~/.claude/skills/skill-check` as the destination instead. Choose one location your agent reads. If you already have a copy, check for local changes before replacing it.

The helpers use Python 3.9+ and the standard library. No package installation or API key is needed for the local self-test.

```sh
cd "$HOME/.agents/skills/skill-check"
python3 -B scripts/selftest.py
```

## What you can check

| Ask your agent | What you learn |
| --- | --- |
| “Check whether my agents can see this skill.” | Which copy is installed, whether files are missing and which supported tools list it. |
| “Why did the agent ignore this skill in my last chat?” | Where the evidence stops, from discovery through execution. |
| “Test it with real prompts and unrelated tasks.” | Whether the agent uses it when helpful and skips it when irrelevant. |
| “Compare this update with the previous version.” | Which matched cases improved, regressed or lost coverage, plus timing, usage and cost when measured. |

**How it works.** The host agent designs the cases, runs permitted sessions and checks the evidence. The Python helpers validate the plan, score observations and save local reports. Live tests require a host that can start independent sessions and expose enough evidence. Direct inventory checks are included for Codex, OpenCode and Muse. Other hosts can be checked using their own skill lists.

**What counts as a pass.** Missing evidence stays unverified. An unresolved interruption stays blocked. Retries stay separate from first attempts. A local self-test checks the tester itself. It cannot establish that a particular model will choose your skill.

## Privacy and cost

Start with local checks. The default is one worker and no new billable calls. Live model sessions can consume provider allowances. Spending limits in the report do not control an external provider's billing.

Local reports and run records live in `~/.local/state/skill-check/`. Keep them private. Use fictional inputs and anonymous labels. Review evidence before sharing it. Provider inventory commands can start the relevant provider's CLI. Live prompts follow that provider's data policies.

## Guides

[Testing procedure](references/testing.md) · [Design test cases](references/cases.md) · [Record and resume runs](references/ledger.md) · [Improve a skill](references/improve.md)
