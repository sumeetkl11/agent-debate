---
name: agent-debate-r
description: Specialized autonomous AI council variant dedicated exclusively to deep academic research, conceptual reasoning, assignment problem-solving, documentation, and thesis/proposal drafting without code writing. ONLY activate when the user explicitly asks for research debate, academic council, reasoning debate, literature synthesis, or runs agent-debate-r / ai-debate-r. NEVER activate automatically for standard queries to preserve context tokens.
---

# Agent Debate R (Reasoning & Research Council) Skill

The **Agent Debate R** (`.r` = **Reasoning & Research**) skill coordinates a multi-model adversarial deliberation panel specialized strictly for **academic study, deep analytical reasoning, proposal drafting, assignment solving, and comprehensive documentation**—with zero coding distraction.

---

## When to Use This Skill
- The user explicitly asks: *"Run research debate on this topic"*, *"Start AI Council R"*, or *"Debate this thesis/proposal"*.
- The user needs deep analysis of papers, study assignments, literature synthesis, or complex decision proposals.
- **DO NOT** trigger for coding tasks or casual conversation.

---

## Core Capabilities & Research Persona

1. **Academic Drafter (Round 1):**
   - Formulates structured research arguments, comprehensive outlines, literature reviews, or thesis proposals with clear methodology and rationale.
   - Saved to: `research_draft.md`.

2. **Adversarial Peer Reviewers (Round 2):**
   - Panel models (Claude, DeepSeek R1, Llama 3) attack logical fallacies, ungrounded assertions, missing citations, ethical blind spots, and counter-theories.
   - Evaluates critiques on a 1–5 Academic Rigor matrix:
     - **Conceptual Rigor (35%):** Depth of theoretical foundation.
     - **Evidence & Nuance (30%):** Consideration of counter-evidence.
     - **Clarity & Cohesion (20%):** Academic writing quality.
     - **Actionability (15%):** Concrete recommendations provided.

3. **Consensus Synthesis (Round 3):**
   - Synthesizes accepted critiques into a cohesive, publication-grade academic document (`final_research_paper.md` or `final_proposal.md`).

---

## How to Execute the Research Debate

### Method 1: Interactive Windows Research Launcher
```cmd
scripts\run_research_council.bat
```

### Method 2: Command Line (Research Mode)
```bash
# Pass research topic or academic question
python ai_council.py --mode research --prompt "Analyze the socio-economic impacts of universal basic income with counter-arguments"

# Or pass a document / thesis draft file
python ai_council.py --mode research --file assignment.md --rounds 2
```

---

## Directory Reference
- Workspace: `D:\codes\agent debate`
- GitHub Repo: [https://github.com/sumeetkl11/agent-debate](https://github.com/sumeetkl11/agent-debate)
- Orchestrator: `ai_council.py` (`--mode research`)
