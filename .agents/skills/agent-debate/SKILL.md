---
name: agent-debate
description: Autonomous multi-platform AI debate, peer-review council, and consensus workflow between Antigravity, Claude Desktop, and OpenRouter free LLMs (Gemini, DeepSeek R1, Llama 3.3). ONLY activate when the user explicitly asks for an AI debate, council review, or runs the agent-debate command (e.g., 'start debate', 'run agent debate', 'ai council', 'debate this with claude'). NEVER activate automatically for standard coding, planning, or conversational queries to preserve context tokens.
---

# Agent Debate (AI Council) Skill

The **Agent Debate** skill coordinates a multi-platform adversarial council where different AI models (Antigravity/Gemini, Claude Desktop via MCP, DeepSeek R1, and Llama 3.3 via OpenRouter) critique, debate, score, and synthesize complex code and assignments into production-grade outputs.

---

## When to Use This Skill
- The user explicitly asks: *"Run agent debate on this problem"*, *"Start AI council"*, or *"Debate this code with Claude"*.
- The user wants a second or third AI opinion on complex architecture or tricky bug fixes.
- **DO NOT** trigger for standard daily coding, refactoring, or chat tasks (prevents token consumption).

---

## Core Capabilities & Workflow

1. **Rotating Drafter Architecture:**
   - Rounds alternate the primary drafting model so no single model's biases dominate.
   - Initial draft is saved to `initial_draft.md`.

2. **Adversarial Peer Review:**
   - Peer models evaluate the draft for edge cases, performance bottlenecks, and security gaps.
   - External reviews (from Claude Desktop on laptop) are saved as `ai_peer_review.md`.

3. **Quantitative 1–5 Scoring Matrix:**
   - Each critique is evaluated on 4 criteria:
     $$\text{Score} = (\text{Rigor} \times 0.35) + (\text{Impact} \times 0.30) + (\text{Feasibility} \times 0.20) + (\text{Actionability} \times 0.15)$$
   - **Thresholds:**
     - $\ge 3.5$: **Accepted** (must be incorporated)
     - $2.5 - 3.4$: **Contested** (trade-offs debated)
     - $< 2.5$: **Rejected** (dismissed with technical rationale)

4. **Consensus Synthesis & Git Audit Trail:**
   - Council Chairman synthesizes all approved feedback into `final_solution.md`.
   - Every stage is automatically committed to Git with authorship attribution.

---

## How to Execute the Debate

### Method 1: Interactive Windows Launcher (Fastest)
Run the launcher in the workspace:
```cmd
scripts\run_council.bat
```

### Method 2: Command Line Execution
```bash
# Pass inline problem prompt
python ai_council.py --prompt "Design a thread-safe LRU cache with TTL in Python"

# Or pass a problem file with custom rounds
python ai_council.py --file problem.md --rounds 2
```

### Method 3: Cross-Device Watcher (Claude Desktop Sync)
When working with Claude Desktop on a laptop over a shared folder:
```cmd
scripts\start_watcher.bat
```
`watcher.py` continuously monitors for any `ai_peer_review.md` written by Claude, logs changes, and auto-commits to Git.

---

## Directory Reference
- Workspace: `D:\codes\agent debate`
- GitHub Repo: [https://github.com/sumeetkl11/agent-debate](https://github.com/sumeetkl11/agent-debate)
- Orchestrator: `ai_council.py`
- Watcher: `watcher.py`
- Configuration: `.env` (copy from `.env.example`)
