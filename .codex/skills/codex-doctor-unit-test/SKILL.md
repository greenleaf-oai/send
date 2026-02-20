---
name: codex-doctor-unit-test
description: Run the unit-test Codex Doctor report (JSON + HTML) evaluating AGENTS.md and PLANS.md quality using deterministic checks plus in-session Codex evaluation.
---

# LLM Codex Doctor Unit Test

Follow the runbook in `INSTRUCTIONS.md`. All checks run against the current working directory. Each run writes to `.codex-doctor-unit-test/<timestamp>/` and updates `.codex-doctor-unit-test/latest.json`. Keep execution deterministic (filesystem scanning + local command execution only). All LLM evaluation happens in-session and must output strict JSON via the provided prompts.

## Quick Start

1) Collect evidence:
   - `python .codex/skills/codex-doctor-unit-test/bin/collect_evidence.py`
2) Run deterministic checks:
   - `python .codex/skills/codex-doctor-unit-test/bin/deterministic_rules.py`
3) Run LLM checks using prompts in `prompts/` and store `.codex-doctor-unit-test/<timestamp>/llm_results.json`.
4) If execute mode is requested, build a plan, get confirmation, run:
   - `python .codex/skills/codex-doctor-unit-test/bin/run_plan.py --plan .codex-doctor-unit-test/<timestamp>/plan.json`
5) Generate the report:
   - `python .codex/skills/codex-doctor-unit-test/bin/scoring.py --mode read-only|execute`

Outputs (per run, under `.codex-doctor-unit-test/<timestamp>/`):
- `report.json`
- `report.html`
- `logs/*` (execute mode)
