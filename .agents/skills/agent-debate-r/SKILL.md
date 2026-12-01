---
name: agent-debate-r
description: Specialized autonomous AI council variant dedicated exclusively to deep academic research, conceptual reasoning, assignment problem-solving, documentation, and thesis/proposal drafting without code writing. Pairs Gemini 4 Hydrogen (Antigravity) with OpenAI (`ddgw/gpt-5.4-mini`) for structured analysis and Anthropic (`kiro/claude-sonnet-4.5`) for dialectical critique on separate provider loads. ONLY activate when the user explicitly asks for research debate, academic council, reasoning debate, literature synthesis, or runs agent-debate-r / ai-debate-r. NEVER activate automatically for standard queries to preserve context tokens.
---

# Agent Debate R (3-Provider Academic & Research Council) Skill

The **Agent Debate R** (`.r` = **Reasoning & Research**) skill coordinates a non-coding academic panel across **three distinct model providers with isolated loads**:

---

## Academic Specialist Roster

| Seat | Model & Provider | Separate Load | Academic Role |
| :--- | :--- | :--- | :--- |
| **Seat 1 (Lead Scholar)** | **Gemini 4 Hydrogen** *(IDE)* / `antigravity/gemini-3.8-flash-high` *(CLI)* | Antigravity | Theoretical synthesis, literature integration, final scholarly consensus |
| **Seat 2 (Primary Analyst)** | **`ddgw/gpt-5.4-mini`** *(OpenAI via DuckDuckGo)* | DuckDuckGo | Clear structured thesis drafting, concise arguments, comparative outlines |
| **Seat 3 (Dialectical Critic)** | **`kiro/claude-sonnet-4.5`** *(Anthropic via Kiro)* | Kiro | Deep counter-theories, logical fallacy checks, ethical & methodological nuance |

---

## How to Trigger
- Command: *"Run research debate on this topic"*
- CLI: `python ai_council.py --mode research --prompt "Your research topic"`
- Script: `scripts\run_research_council.bat`
