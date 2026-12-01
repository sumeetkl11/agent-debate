---
name: agent-debate
description: Autonomous multi-platform AI debate, peer-review council, and consensus workflow combining Gemini 4 Hydrogen (Antigravity) with two distinct external providers — Anthropic (`kiro/claude-sonnet-4.5`) and OpenAI (`ddgw/gpt-5.4-mini`) — using task-based conditional routing and separate provider load. ONLY activate when the user explicitly asks for an AI debate, council review, or runs the agent-debate command. NEVER activate automatically for standard queries to preserve context tokens.
---

# Agent Debate (3-Provider Conditional Specialist Council) Skill

The **Agent Debate** skill runs an adversarial multi-platform council using **three distinct model families on separate provider loads** (never two Claude models):

---

## 3-Model Conditional Specialist Roster (Separate Load & Distinct Providers)

| Seat | Model & Provider | Separate Load | Best At (Specialty) | Activation Condition |
| :--- | :--- | :--- | :--- | :--- |
| **Seat 1 (Lead)** | **Gemini 4 Hydrogen** *(IDE)* / `antigravity/gemini-3.8-flash-high` *(CLI)* | Antigravity | Architecture planning, long-context orchestration, rebuttal & final synthesis | Always active as Lead Debater & Synthesizer |
| **Seat 2 (Code)** | **`kiro/claude-sonnet-4.5`** *(Anthropic via Kiro)* | Kiro | Complex algorithms, concurrency/locking, security auditing, multi-file engineering | Primary Drafter/Auditor when task involves **coding, debugging, architecture, security, or APIs** |
| **Seat 3 (Fast QA)** | **`ddgw/gpt-5.4-mini`** *(OpenAI via DuckDuckGo)* | DuckDuckGo | Crisp logical verification, avoiding over-engineering, documentation, fast edge-case checks | Primary Drafter when task involves **research/docs/comparisons**, and fast cross-verifier during **coding** |

---

## Conditional Routing Rules (`route_task_by_condition`)

- **Coding / Systems / Security Condition:**  
  `Gemini 4 Hydrogen` + `kiro/claude-sonnet-4.5` (Deep Code) + `ddgw/gpt-5.4-mini` (Fast Sanity Verifier)
- **Research / Analysis / Documentation Condition:**  
  `Gemini 4 Hydrogen` + `ddgw/gpt-5.4-mini` (Structured Analysis) + `kiro/claude-sonnet-4.5` (Deep Counter-Critique)

Verify which route triggers without spending tokens:
```bash
python ai_council.py --route-only --prompt "Your prompt here"
```

---

## How to Trigger
- Command: *"Run agent debate on this code"*
- CLI: `python ai_council.py --prompt "..."` (uses conditional routing automatically on OmniRoute)
- Script: `scripts\run_council.bat`
