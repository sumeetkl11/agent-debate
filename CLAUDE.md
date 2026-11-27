# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Multi-Platform AI Debate Council** — An autonomous orchestrator that runs rotating multi-model debate rounds using OpenRouter free-tier LLMs (Gemini, DeepSeek R1, Llama 3.3) and optional external reviewers (Claude Desktop via MCP). Produces `final_solution.md` with full Git audit trail.

## Common Commands

```bash
# 1. Configure environment (first time only)
copy .env.example .env
# Edit .env and add OPENROUTER_API_KEY

# 2. Run a multi-AI debate (CLI)
python ai_council.py --prompt "Design a rate-limited REST API cache in Python"
python ai_council.py --file problem.txt --rounds 2

# 3. Run live review watcher (for Claude Desktop cross-device sync)
python watcher.py

# 4. Run unit tests
python -m unittest discover -s tests -v
```

## Architecture & Key Components

### Core Files
| File | Role |
|------|------|
| `ai_council.py` | Main orchestrator: debate rounds, rotating drafter, quantitative scoring, Git commits |
| `watcher.py` | Real-time directory poller for external `.md` review files (Claude Desktop MCP) |
| `tests/test_council.py` | Unit tests for scoring math, env parsing, and end-to-end mocked debate flow |

### Debate Flow (4 Stages)
1. **Stage 1 — Rotating Draft:** Designated model generates `initial_draft.md` (Round 1 drafter rotates per `config.models` order)
2. **Stage 2 — Adversarial Review:** Other models critique; optional external `ai_peer_review.md` included on Round 1
3. **Stage 3 — Quantitative Scoring (1–5):** Each critique scored on:
   - Rigor (35%): verifiable bug/flaw
   - Impact (30%): value of fix
   - Feasibility (20%): realistic to implement
   - Actionability (15%): concrete solution included
   - **Thresholds:** ≥3.5 = Accepted, 2.5–3.4 = Contested, <2.5 = Rejected
4. **Stage 4 — Consensus Synthesis:** Drafter synthesizes accepted/contested critiques → `final_solution.md`

### Configuration (`.env`)
| Variable | Purpose |
|----------|---------|
| `OPENROUTER_API_KEY` | **Required** — Free tier key from openrouter.ai |
| `OMNIRAG_API_KEY` / `OMNIRAG_BASE_URL` | Optional fallback provider |
| `WORKSPACE_DIR` | Project directory (default: repo root) |
| `MODEL_DRAFTER` / `MODEL_CRITIC_1` / `MODEL_CRITIC_2` | OpenRouter model slugs |
| `MODEL_FALLBACK` | Fallback when primary fails |
| `MAX_DEBATE_ROUNDS` | Default: 2 |
| `SCORE_THRESHOLD` | Accept threshold (default: 3.5) |
| `GIT_AUTO_COMMIT` | Auto-commit debate artifacts (default: true) |

### Git Integration
- Auto-commits on each stage if `.git` exists and `GIT_AUTO_COMMIT=true`
- Commit format: `[Draft] Round 1 by {model}`, `[Watcher] Detected new review: {file}`, `[Consensus] Final solution across N rounds`
- Author: `{model} <ai-council@local>` for traceability

### External AI Review (Claude Desktop)
1. Configure Filesystem MCP in `claude_desktop_config.json` pointing to this workspace
2. Provide the "Universal Reviewer Prompt" from `multi_ai_council_workflow_plan.md` (Section 8)
3. Claude writes `ai_peer_review.md` → `watcher.py` detects it → auto-commits → `ai_council.py` includes it in Round 1 scoring

## Testing
```bash
# Run all tests
python -m unittest discover -s tests -v

# Single test class
python -m unittest tests.test_council.TestCouncilScoringAndParsing -v
```

Tests cover:
- Weighted score calculation & clamping (1–5 bounds)
- Classification thresholds (Accepted/Contested/Rejected)
- JSON parsing with markdown fences & garbage fallback
- `.env` loading & environment injection
- Watcher snapshot ignores generated outputs (`final_solution.md`, etc.)
- End-to-end mocked debate flow with external review file

## Key Implementation Details

### Zero External Dependencies
`ai_council.py` uses only stdlib (`urllib`, `json`, `subprocess`, `dataclasses`, `pathlib`, `argparse`). No `requests`, `httpx`, or `pydantic`.

### API Call Resilience (`call_with_fallback`)
1. Tries primary model on OpenRouter with exponential backoff (429, 502, 503, 504)
2. Falls back to `MODEL_FALLBACK` on OpenRouter
3. Falls back to Omni-RAG endpoint if configured
4. Raises original error if all exhausted

### Score Parsing Robustness
`parse_score_json()` extracts first `{...}` block via regex, handles markdown code fences, returns neutral 3.0 on any parse failure.

### Watcher Exclusions
`IGNORED_FILES = {"council_debate_log.md", "final_solution.md", "initial_draft.md"}` — only tracks external peer review files.

## Documentation Files (Reference)
- `multi_ai_council_workflow_plan.md` — Full architecture spec, scoring math, universal reviewer prompt
- `ai_peer_review.md` — Example/expected review output format
- `documentation_summary.md` — High-level documentation summary
- `council_workflow_review.md` — Documentation quality review