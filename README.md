# Agent Debate: Autonomous Multi-Platform AI Council

An autonomous **Multi-AI Deliberation Engine** where **Antigravity (Gemini)**, **Claude Desktop**, and **OpenRouter Free LLMs (DeepSeek R1, Llama 3.3)** engage in structured adversarial debate, cross-critique, and quantitative scoring to produce battle-tested solutions.

---

## Architecture Blueprint

```
                    +------------------------------------+
                    |       User Assignment / Goal       |
                    +-----------------+------------------+
                                      |
                      [Stage 1: Primary Proposition]
                                      |
                    +-----------------+------------------+
                    |    Antigravity Active Drafter      |
                    +-----------------+------------------+
                                      |
                      [Stage 2: Adversarial Audit]
                                      |
            +-------------------------+-------------------------+
            |                                                   |
            v                                                   v
+-----------------------+                           +-----------------------+
|  Claude Desktop (MCP) |                           |  DeepSeek R1 / Llama  |
|  Security & Edge-Case |                           |  Alternate Paradigms  |
+-----------+-----------+                           +-----------+-----------+
            |                                                   |
            +-------------------------+-------------------------+
                                      |
                    [Stage 3: Cross-Rebuttal & Defense]
                                      |
                    +-----------------+------------------+
                    |  Antigravity Active Rebuttal       |
                    |  (Defends Logic / Rebuts Nitpicks) |
                    +-----------------+------------------+
                                      |
                    [Stage 4: Quantitative Scoring & Consensus]
                                      |
                    +-----------------+------------------+
                    | Final Synthesized Deliverable      |
                    | (Git Commit Audit Trail)           |
                    +------------------------------------+
```

---

## Two Specialized Execution Variants

### 1. `agent-debate` (Code, Systems & Technical Architecture)
* **Goal:** Hard coding assignments, backend architectures, concurrency, and bug fixing.
* **Review Focus:** Memory leaks, race conditions, edge-case failure, and algorithmic efficiency.
* **Output:** `final_solution.md` + automated test scripts.
* **Launcher:** `scripts/run_council.bat`

### 2. `agent-debate-r` (Reasoning & Deep Academic Research)
* **Goal:** Thesis proposals, literature reviews, essay critiques, study assignments, and documentation.
* **Review Focus:** Logical fallacies, theoretical depth, missing citations, and counter-theories.
* **Zero Code:** Strictly focused on human-readable scholarly analysis without writing code snippets.
* **Launcher:** `scripts/run_research_council.bat`

---

## Repository Structure

```text
agent-debate/
├── .agents/skills/            # Registered Antigravity Skills
│   ├── agent-debate/          # Technical & code debate skill
│   └── agent-debate-r/        # Academic research & reasoning skill
├── .github/workflows/         # Automated GitHub Actions CI test suite
├── docs/                      # Master architectural specifications & review logs
│   ├── multi_ai_council_workflow_plan.md
│   ├── ai_peer_review.md
│   ├── council_workflow_review.md
│   └── documentation_summary.md
├── prompts/                   # System prompt definitions for council members
│   ├── adversarial_reviewer.md
│   ├── antigravity_rebuttal.md
│   └── council_chairman.md
├── scripts/                   # 1-Click Windows execution launchers
│   ├── run_council.bat
│   ├── run_research_council.bat
│   └── start_watcher.bat
├── tests/                     # Unit test suite for scoring & debate flows
│   └── test_council.py
├── ai_council.py              # Main multi-model orchestrator
├── watcher.py                 # Real-time directory watcher for external AI reviews
├── CLAUDE.md                  # Claude Code integration instructions
├── LICENSE                    # Open-source MIT license
└── README.md                  # Comprehensive documentation
```

---

## Quick Start Guide

### 1. Set Up Configuration
```bash
copy .env.example .env
```
Add your local proxy or OpenRouter credentials inside `.env` (`.gitignore` ensures your keys are never committed).

### 2. Run a Technical Debate
```bash
python ai_council.py --prompt "Design a distributed lock with Redis and TTL"
```

### 3. Run a Research / Academic Debate
```bash
python ai_council.py --mode research --prompt "Analyze the epistemological limits of empirical observation"
```

### 4. Run the Cross-Device Watcher
```bash
python watcher.py
```

### 5. Execute Automated Tests
```bash
python -m unittest discover -s tests -v
```
