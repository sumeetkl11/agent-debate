# Multi-Platform AI Debate Council

An autonomous **Multi-AI Debate & Peer-Review Orchestrator** built to let multiple AI platforms (**Antigravity / Gemini**, **Claude Desktop**, and **OpenRouter Free LLMs** like DeepSeek R1 & Llama 3.3) critique, debate, score, and synthesize solutions together before producing a final verified output.

---

## Architecture Overview

1. **Stage 1 — Rotating Draft:** Primary drafter generates `initial_draft.md` and commits it to Git.
2. **Stage 2 — Adversarial Peer Review:** Peer models (via OpenRouter API or Claude Desktop MCP via `ai_peer_review.md`) find bugs, edge cases, and blind spots.
3. **Stage 3 — Quantitative Scoring (1–5):** Critiques are evaluated on *Technical Rigor (35%)*, *Impact (30%)*, *Feasibility (20%)*, and *Actionability (15%)*. Critiques scoring `>= 3.5` are accepted.
4. **Stage 4 — Consensus Synthesis:** Final solution is saved to `final_solution.md` with full Git commit audit trails.

---

## Project Files

| File | Purpose |
| :--- | :--- |
| `ai_council.py` | Main multi-model debate orchestrator (zero external dependencies required) |
| `watcher.py` | Real-time directory watcher that detects new/updated `.md` review files (e.g., from Claude Desktop) |
| `multi_ai_council_workflow_plan.md` | Full architecture specification, scoring math, and external AI prompts |
| `.env.example` | Template for OpenRouter / Omni-RAG API keys |
| `tests/test_council.py` | Unit tests for scoring, env parsing, and debate flow |

---

## Quick Start

### 1. Configure Environment
```bash
copy .env.example .env
```
Open `.env` and add your `OPENROUTER_API_KEY` (free tier works out of the box).

### 2. Run a Multi-AI Debate
```bash
python ai_council.py --prompt "Design a rate-limited REST API cache in Python"
```
Or pass a problem file:
```bash
python ai_council.py --file problem.txt --rounds 2
```

### 3. Run the Live Review Watcher (For Claude Desktop Cross-Device Sync)
```bash
python watcher.py
```
Whenever Claude Desktop (or any external AI) writes or updates a `.md` review file in this folder, `watcher.py` detects it immediately, logs the diff, and optionally auto-commits it to Git.

### 4. Run Unit Tests
```bash
python -m unittest discover -s tests -v
```
