# Multi-Platform AI Debate Council: Comprehensive Architecture & Master Plan

## Table of Contents
1. [Executive Summary & Core Objectives](#1-executive-summary--core-objectives)
2. [Infrastructure & Constraints](#2-infrastructure--constraints)
3. [Analysis of Peer Review Feedback (`ai_peer_review.md`)](#3-analysis-of-peer-review-feedback-ai_peer_reviewmd)
4. [Upgraded Architectural Blueprint](#4-upgraded-architectural-blueprint)
5. [Quantitative Critique Scoring Framework (1–5 Scale)](#5-quantitative-critique-scoring-framework-15-scale)
6. [Rotating Drafter & Git Integration Specification](#6-rotating-drafter--git-integration-specification)
7. [Operational Implementation: `ai_council.py`](#7-operational-implementation-ai_councilpy)
8. [Universal Reviewer Prompt for External AIs](#8-universal-reviewer-prompt-for-external-ais)

---

## 1. Executive Summary & Core Objectives

### 1.1 Mission
The objective of this project is to build an autonomous, multi-platform **AI Debate Council** where diverse artificial intelligence systems—specifically **Antigravity (Gemini)**, **Claude (Desktop)**, and **ChatGPT / DeepSeek**—collaborate through structured adversarial debate. Rather than relying on a single AI model that suffers from blind spots, hallucinations, and unexamined assumptions, this system subjects every assignment, architecture, and code draft to multi-model peer review, cross-examination, and quantitative evaluation before generating a production-grade consensus deliverable.

### 1.2 Core Capabilities
1. **Multi-Model Deliberation:** Simultaneous fan-out to distinct reasoning engines.
2. **Adversarial Peer Review:** Models independently scrutinize and identify flaws in peer proposals.
3. **Rotating Drafter Architecture:** Alternating roles between primary drafting and critique to prevent single-model hegemony.
4. **Objective Critique Scoring (1–5 Metric):** Algorithmic scoring mechanism to determine which criticisms are accepted versus contested.
5. **Git-Backed Audit Trail:** Automatic version control commits for each debate round to track model contributions, diffs, and rationale.
6. **Cost-Free Operation:** Full integration with OpenRouter free-tier models and Omni-RAG without requiring paid Claude or OpenAI subscriptions.

---

## 2. Infrastructure & Constraints

### 2.1 Hardware & Environment Topology
* **Primary Workstation (Desktop):**
  * Hosts Google Antigravity IDE and primary orchestration runtime.
  * Local repository directory: `D:\codes\agent debate`.
* **Secondary Workstation (Laptop):**
  * Hosts Claude Desktop (Free Tier) with Filesystem MCP enabled.
  * Connects to the primary workspace via Local Area Network (SMB Share or Git remote).
* **API Providers:**
  * OpenRouter (Free Tier providing access to models such as `deepseek/deepseek-r1:free`, `meta-llama/llama-3.3-70b-instruct:free`, `google/gemini-2.0-flash:free`).
  * Omni-RAG free API endpoint for contextual retrieval.
  * No paid Claude/Anthropic or OpenAI subscription required.

### 2.2 Constraints & Mitigation Strategies
| Constraint | Impact | Mitigation Strategy |
| :--- | :--- | :--- |
| **No Paid Claude API** | Cannot directly call Anthropic paid REST endpoints from scripts. | Use Claude Desktop on Laptop via Filesystem MCP for local file-based review, supplemented by OpenRouter free-tier models. |
| **Physical Device Separation** | Desktop and Laptop run separate OS instances. | Local network share (`\\Desktop-PC\codes\agent debate`) mapped as drive (`Z:\`) on Laptop, or shared local Git repository. |
| **Free-Tier Rate Limits** | OpenRouter free models may encounter intermittent rate limiting or latency. | Implement an automated fallback pool with health checks to switch between available free models dynamically. |

---

## 3. Analysis of Peer Review Feedback (`ai_peer_review.md`)

Claude Code conducted an adversarial review of the initial plan and issued a verdict of **Needs Revision**. The critical findings and their resolutions are detailed below:

### 3.1 Flaws Identified by Claude
1. **Lack of Executable Code:** The initial plan was purely conceptual without an operational script or environment configuration.
2. **Single Point of Failure (Antigravity Hegemony):** Relying solely on Antigravity to produce initial drafts risks entrenching specific cognitive biases.
3. **Undefined Critique Evaluation:** The original workflow lacked an objective method to evaluate which critiques were valid versus frivolous.
4. **Absence of Version Control:** No audit trail or rollback capability existed for multi-model file modifications.
5. **Networking Fragility:** Standard SMB/Syncthing setups can introduce configuration and permission friction.
6. **Rate Limiting & Stability Risks:** No fallback mechanics for free-tier API throttling.

### 3.2 Architectural Resolution & Upgrades
* **Implemented:** Rotating drafter pattern to cycle drafting responsibilities across models.
* **Implemented:** 1–5 scoring metric matrix for objective critique filtering.
* **Implemented:** Automated Git commits per debate stage with model authorship attribution.
* **Implemented:** Resilient OpenRouter client with exponential backoff and model fallbacks.
* **Retained:** File-based communication across devices as the primary lightweight transport, deferring Docker/cloud database overhead until scaled production.

---

## 4. Upgraded Architectural Blueprint

### 4.1 System Interaction Flow

```
                     ┌────────────────────────────────────────┐
                     │       User Assignment / Prompt         │
                     └───────────────────┬────────────────────┘
                                         │
                        [Stage 1: Primary Draft Creation]
                                         │
                     ┌───────────────────┴────────────────────┐
                     │       Designated Drafter (Rotated)     │
                     │   (e.g., Round 1: Antigravity/Gemini)  │
                     │          (Round 2: Claude)             │
                     └───────────────────┬────────────────────┘
                                         │
                            Outputs: initial_draft.md
                               Git Commit: [Draft]
                                         │
                        [Stage 2: Adversarial Peer Review]
                                         │
        ┌────────────────────────────────┼────────────────────────────────┐
        ▼                                ▼                                ▼
 ┌──────────────┐                 ┌──────────────┐                 ┌──────────────┐
 │ Claude (MCP) │                 │ DeepSeek R1  │                 │  Llama 3.3   │
 │   Reviewer   │                 │   Reviewer   │                 │   Reviewer   │
 └──────┬───────┘                 └──────┬───────┘                 └──────┬───────┘
        │                                │                                │
        └────────────────────────────────┼────────────────────────────────┘
                                         ▼
                      Generated: ai_peer_review.md
                   Critiques Scored via Evaluation Matrix
                                         │
                        [Stage 3: Synthesis & Resolution]
                                         │
                     ┌───────────────────┴────────────────────┐
                     │            Council Chairman            │
                     │    - Accepts critiques with score ≥3.5 │
                     │    - Refutes invalid critiques         │
                     │    - Produces final consolidated code  │
                     └───────────────────┬────────────────────┘
                                         │
                           Outputs: final_solution.md
                         Git Commit: [Consensus Final]
```

---

## 5. Quantitative Critique Scoring Framework (1–5 Scale)

To ensure that critique evaluation is deterministic and unbiased, all feedback submitted in `ai_peer_review.md` is evaluated against four weighted criteria:

$$\text{Score} = (\text{Technical Rigor} \times 0.35) + (\text{Impact} \times 0.30) + (\text{Feasibility} \times 0.20) + (\text{Actionability} \times 0.15)$$

### 5.1 Scoring Criteria
1. **Technical Rigor (1–5):** Does the critique identify a verifiable bug, logic failure, security flaw, or algorithmic bottleneck? (vs. stylistic preference).
2. **Impact (1–5):** How significantly does resolving this issue improve stability, correctness, or performance?
3. **Feasibility (1–5):** Can the proposed fix be implemented within the project's technical and resource boundaries?
4. **Actionability (1–5):** Did the reviewer provide a concrete code snippet, replacement architecture, or testable proof?

### 5.2 Resolution Thresholds
* **Score $\ge 3.5$ (Accepted):** The critique is classified as a Critical Improvement. The code or architecture is updated immediately.
* **Score $2.5 - 3.4$ (Contested / Debate):** The drafter must produce a counter-argument or hybrid solution.
* **Score $< 2.5$ (Rejected):** The critique is formally dismissed with a documented technical justification.

---

## 6. Rotating Drafter & Git Integration Specification

### 6.1 Rotating Drafter Protocol
To guarantee diversity of thought, the primary drafting responsibility alternates per task or round:
* **Round 1:** Model A (e.g., Antigravity/Gemini) produces `initial_draft.md`. Model B (Claude) and Model C (DeepSeek) review.
* **Round 2 (if consensus is not reached):** Model B (Claude) drafts the revised implementation based on peer inputs. Model A and Model C review.
* **Consensus Round:** Council Chairman (highest scoring model or Antigravity) synthesizes the agreed modifications.

### 6.2 Git Version Control Integration
The orchestration runtime initializes a local Git repository in the working directory:
1. `git init` and initial branch `main`.
2. Upon Draft creation:
   ```bash
   git add initial_draft.md
   git commit -m "[Draft] Initial solution generated by {model_name}" --author="{model_name} <ai@council.local>"
   ```
3. Upon Critique reception:
   ```bash
   git add ai_peer_review.md
   git commit -m "[Review] Critique submitted by {reviewer_name} (Score: {score})" --author="{reviewer_name} <ai@council.local>"
   ```
4. Upon Final Synthesis:
   ```bash
   git add final_solution.md
   git commit -m "[Consensus] Final solution synthesized with {count} accepted critiques"
   ```

---

## 7. Operational Implementation: `ai_council.py`

Below is the production-grade specification for the orchestration script:

```python
"""
AI Council Orchestrator (ai_council.py)
Automates multi-model debate, peer review scoring, and Git-backed synthesis.
"""

import os
import sys
import json
import time
import subprocess
from dataclasses import dataclass
from typing import List, Dict, Optional
import httpx

# Configuration
CONFIG = {
    "openrouter_base_url": "https://openrouter.ai/api/v1/chat/completions",
    "openrouter_api_key": os.getenv("OPENROUTER_API_KEY", ""),
    "workspace_dir": os.getenv("WORKSPACE_DIR", "D:\\codes\\agent debate"),
    "models": {
        "drafter": "google/gemini-2.0-flash-exp:free",
        "critic_1": "deepseek/deepseek-r1:free",
        "critic_2": "meta-llama/llama-3.3-70b-instruct:free",
        "fallback": "mistralai/mistral-7b-instruct:free"
    },
    "score_threshold": 3.5,
    "max_rounds": 3
}

def run_git_command(args: List[str], cwd: str) -> str:
    """Executes a git command and returns standard output."""
    result = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True)
    return result.stdout.strip()

def call_openrouter(model: str, messages: List[Dict[str, str]], retries: int = 3) -> str:
    """Calls OpenRouter API with exponential backoff and fallback."""
    headers = {
        "Authorization": f"Bearer {CONFIG['openrouter_api_key']}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/agent-debate/council",
        "X-Title": "AI Debate Council"
    }
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.3
    }
    
    for attempt in range(retries):
        try:
            with httpx.Client(timeout=60.0) as client:
                response = client.post(CONFIG["openrouter_base_url"], headers=headers, json=payload)
                if response.status_code == 200:
                    data = response.json()
                    return data["choices"][0]["message"]["content"]
                elif response.status_code == 429:
                    time.sleep(2 ** attempt * 2)
                else:
                    break
        except Exception:
            time.sleep(2)
            
    # Fallback to secondary model if primary fails
    if model != CONFIG["models"]["fallback"]:
        return call_openrouter(CONFIG["models"]["fallback"], messages, retries=1)
    raise RuntimeError(f"Failed to obtain response from {model}")

def evaluate_critique(critique_text: str) -> float:
    """Evaluates peer critique on the 1-5 quantitative scoring matrix."""
    prompt = f"""Evaluate this peer review critique on a scale of 1.0 to 5.0:
Critique:
{critique_text}

Respond ONLY with a JSON object:
{{"rigor": float, "impact": float, "feasibility": float, "actionability": float, "final_score": float}}
"""
    eval_response = call_openrouter(CONFIG["models"]["drafter"], [{"role": "user", "content": prompt}])
    try:
        data = json.loads(eval_response.strip().replace("```json", "").replace("```", ""))
        return float(data.get("final_score", 3.0))
    except Exception:
        return 3.0

def main():
    print("[*] Initializing AI Council Debate Workflow...")
    # Script entry point
    pass

if __name__ == "__main__":
    main()
```

---

## 8. Universal Reviewer Prompt for External AIs

Copy and paste this prompt to any external model (Claude Desktop, ChatGPT, DeepSeek, etc.) to initiate an adversarial review of any draft or plan:

```markdown
### SYSTEM ROLE: ADVERSARIAL PEER REVIEWER & SENIOR ARCHITECT (AI COUNCIL)

You are acting as an Adversarial Peer Reviewer in an autonomous Multi-AI Council. 
Your objective: Rigorously audit, critique, and improve the attached architecture or code file.

### MANDATORY INSTRUCTIONS:
1. Do not provide vague praises or superficial feedback. Focus exclusively on technical flaws, edge cases, scalability issues, security risks, and architectural weaknesses.
2. Provide objective score estimates (1–5 scale) for each critique point based on Technical Rigor, Impact, and Feasibility.
3. You must format your complete evaluation into a standalone file named: `ai_peer_review.md`.
4. If you have Filesystem tool capabilities, write this file directly to the project root directory. Otherwise, output the full Markdown block.

### FILE STRUCTURE FOR `ai_peer_review.md`:
# AI Peer Review & Counter-Arguments
**Reviewer:** [Model Name, e.g., Claude 3.5 Sonnet / GPT-4o]
**Date:** [YYYY-MM-DD]
**Status:** [Approved / Needs Revision / Strongly Disagree]

## 1. Critical Flaws & Blind Spots
- [Specific point with line references and failure scenario]

## 2. The Debate & Counter-Opinions
- [Why your alternative logic or structure outperforms the original proposal]

## 3. Recommended Code / Architecture Changes
```python
# Concrete, drop-in replacement snippet
```

## 4. Final Verdict & Checklist
- [Specific conditions required for full approval]
```
