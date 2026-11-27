"""AI Council Orchestrator.

Automates multi-model debate, quantitative peer-review scoring (1-5 scale),
rotating drafter consensus, and Git-backed audit commits using OpenRouter
or compatible free LLM APIs with zero external package dependencies.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


DEFAULT_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

WEIGHTS = {
    "rigor": 0.35,
    "impact": 0.30,
    "feasibility": 0.20,
    "actionability": 0.15,
}


@dataclass
class CouncilConfig:
    """Runtime configuration loaded from environment variables and .env."""

    openrouter_api_key: str
    openrouter_url: str
    omnirag_api_key: str
    omnirag_url: str
    workspace_dir: Path
    models: List[str]
    fallback_model: str
    max_rounds: int
    score_threshold: float
    git_auto_commit: bool


def load_dotenv_file(env_path: Path) -> Dict[str, str]:
    """Parse a .env file into key-value pairs and inject into os.environ."""
    loaded: Dict[str, str] = {}
    if not env_path.exists():
        return loaded

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
        loaded[key] = value
    return loaded


def load_config(workspace: Optional[str] = None) -> CouncilConfig:
    """Build CouncilConfig from workspace .env and environment variables."""
    ws_dir = Path(workspace or os.getenv("WORKSPACE_DIR", ".")).resolve()
    load_dotenv_file(ws_dir / ".env")

    drafter = os.getenv("MODEL_DRAFTER", "google/gemini-2.0-flash-exp:free")
    critic_1 = os.getenv("MODEL_CRITIC_1", "deepseek/deepseek-r1:free")
    critic_2 = os.getenv("MODEL_CRITIC_2", "meta-llama/llama-3.3-70b-instruct:free")
    fallback = os.getenv("MODEL_FALLBACK", "mistralai/mistral-7b-instruct:free")

    return CouncilConfig(
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY", ""),
        openrouter_url=os.getenv("OPENROUTER_BASE_URL", DEFAULT_OPENROUTER_URL),
        omnirag_api_key=os.getenv("OMNIRAG_API_KEY", ""),
        omnirag_url=os.getenv("OMNIRAG_BASE_URL", ""),
        workspace_dir=ws_dir,
        models=[drafter, critic_1, critic_2],
        fallback_model=fallback,
        max_rounds=int(os.getenv("MAX_DEBATE_ROUNDS", "2")),
        score_threshold=float(os.getenv("SCORE_THRESHOLD", "3.5")),
        git_auto_commit=os.getenv("GIT_AUTO_COMMIT", "true").lower() == "true",
    )


def run_git_commit(workspace_dir: Path, files: List[str], message: str, author: str) -> bool:
    """Stage specific files and commit them to local Git if repository exists."""
    if not (workspace_dir / ".git").exists():
        return False

    try:
        subprocess.run(["git", "add"] + files, cwd=workspace_dir, check=True, capture_output=True, text=True)
        status = subprocess.run(["git", "status", "--porcelain"], cwd=workspace_dir, capture_output=True, text=True)
        if not status.stdout.strip():
            return False
        subprocess.run(
            ["git", "commit", "-m", message, f"--author={author} <ai-council@local>"],
            cwd=workspace_dir,
            check=True,
            capture_output=True,
            text=True,
        )
        return True
    except subprocess.CalledProcessError:
        return False


def call_chat_endpoint(
    url: str,
    api_key: str,
    model: str,
    messages: List[Dict[str, str]],
    retries: int = 3,
    timeout: float = 60.0,
) -> str:
    """Send a chat completion request to an OpenAI-compatible API with backoff."""
    if not api_key or "your-" in api_key:
        raise ValueError("Missing valid API key. Please configure OPENROUTER_API_KEY in .env.")

    payload = json.dumps({"model": model, "messages": messages, "temperature": 0.3}).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/sumeetkl11/agent-debate",
        "X-Title": "Multi-Platform AI Debate Council",
    }

    last_error: Optional[Exception] = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                return body["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as err:
            last_error = err
            if err.code in (429, 502, 503, 504):
                time.sleep(2 ** attempt * 2)
                continue
            raise
        except Exception as err:
            last_error = err
            time.sleep(2)

    raise RuntimeError(f"API call failed for model '{model}' after {retries} retries: {last_error}")


def call_with_fallback(config: CouncilConfig, model: str, messages: List[Dict[str, str]]) -> str:
    """Call primary model, falling back to auto or alternative models on rate-limit or errors."""
    try:
        return call_chat_endpoint(config.openrouter_url, config.openrouter_api_key, model, messages)
    except Exception as primary_err:
        # Fallback 1: Try the configured fallback_model or auto on primary proxy
        for candidate in (config.fallback_model, "auto"):
            if candidate and candidate != model:
                try:
                    return call_chat_endpoint(config.openrouter_url, config.openrouter_api_key, candidate, messages, retries=1)
                except Exception:
                    pass

        # Fallback 2: Try OmniRoute if configured and not dummy
        if config.omnirag_api_key and config.omnirag_url and "example" not in config.omnirag_url and "your-" not in config.omnirag_api_key:
            try:
                return call_chat_endpoint(config.omnirag_url, config.omnirag_api_key, "auto/best-chat", messages, retries=1)
            except Exception:
                pass

        raise primary_err


def compute_weighted_score(rigor: float, impact: float, feasibility: float, actionability: float) -> float:
    """Compute weighted critique score on a 1.0-5.0 scale."""
    clamped = [max(1.0, min(5.0, float(x))) for x in (rigor, impact, feasibility, actionability)]
    score = (
        clamped[0] * WEIGHTS["rigor"]
        + clamped[1] * WEIGHTS["impact"]
        + clamped[2] * WEIGHTS["feasibility"]
        + clamped[3] * WEIGHTS["actionability"]
    )
    return round(score, 2)


def classify_score(score: float, threshold: float = 3.5) -> str:
    """Classify critique verdict from score against consensus thresholds."""
    if score >= threshold:
        return "Accepted"
    if score >= 2.5:
        return "Contested"
    return "Rejected"


def parse_score_json(raw_text: str) -> Dict[str, float]:
    """Extract scoring JSON block from potentially noisy LLM response."""
    match = re.search(r"\{[^{}]*\}", raw_text, re.DOTALL)
    if not match:
        return {"rigor": 3.0, "impact": 3.0, "feasibility": 3.0, "actionability": 3.0, "final_score": 3.0}
    try:
        parsed = json.loads(match.group(0))
        rigor = float(parsed.get("rigor", 3.0))
        impact = float(parsed.get("impact", 3.0))
        feasibility = float(parsed.get("feasibility", 3.0))
        actionability = float(parsed.get("actionability", 3.0))
        final_score = compute_weighted_score(rigor, impact, feasibility, actionability)
        return {
            "rigor": rigor,
            "impact": impact,
            "feasibility": feasibility,
            "actionability": actionability,
            "final_score": final_score,
        }
    except (ValueError, TypeError, json.JSONDecodeError):
        return {"rigor": 3.0, "impact": 3.0, "feasibility": 3.0, "actionability": 3.0, "final_score": 3.0}


def evaluate_critique(config: CouncilConfig, evaluator_model: str, critique_text: str) -> Dict[str, object]:
    """Score a peer critique using the quantitative 1-5 evaluation matrix."""
    eval_prompt = (
        "Score this technical peer critique on a 1.0 to 5.0 scale across four criteria:\n"
        "- rigor: verifiable bug, flaw, or bottleneck identified\n"
        "- impact: value of fixing it\n"
        "- feasibility: realistic to implement\n"
        "- actionability: concrete code/solution included\n\n"
        f"Critique:\n{critique_text}\n\n"
        'Respond ONLY with JSON: {"rigor": 4.0, "impact": 4.0, "feasibility": 4.0, "actionability": 4.0}'
    )
    raw = call_with_fallback(config, evaluator_model, [{"role": "user", "content": eval_prompt}])
    scores = parse_score_json(raw)
    scores["status"] = classify_score(scores["final_score"], config.score_threshold)
    return scores


def run_council(config: CouncilConfig, problem: str, external_review_file: Optional[Path] = None, mode: str = "code") -> Path:
    """Run the rotating multi-round AI debate and save outputs to workspace."""
    ws = config.workspace_dir
    ws.mkdir(parents=True, exist_ok=True)
    is_research = (mode == "research")
    mode_label = "Research & Reasoning (R-Variant)" if is_research else "Technical & Code Architecture"
    debate_log: List[str] = [f"# AI Council Debate Log ({mode_label})\n**Started:** {datetime.now().isoformat()}\n**Topic / Problem:**\n{problem}\n"]

    current_draft = ""
    for round_idx in range(1, config.max_rounds + 1):
        drafter = config.models[(round_idx - 1) % len(config.models)]
        reviewers = [m for m in config.models if m != drafter]

        if round_idx == 1:
            if is_research:
                draft_prompt = (
                    "You are the Lead Academic Researcher for Round 1. Produce a deeply reasoned, rigorous "
                    "research paper, study assignment solution, proposal, or conceptual analysis for the topic below.\n"
                    "Focus strictly on analytical depth, structured arguments, literature synthesis, and methodology. "
                    f"Do NOT write code.\n\nTopic / Problem:\n{problem}"
                )
            else:
                draft_prompt = (
                    "You are the Lead Architect for Round 1. Produce a thorough, production-ready "
                    f"technical solution for the following problem:\n\n{problem}"
                )
            current_draft = call_with_fallback(config, drafter, [{"role": "user", "content": draft_prompt}])
            draft_filename = "research_draft.md" if is_research else "initial_draft.md"
            (ws / draft_filename).write_text(current_draft, encoding="utf-8")
            if config.git_auto_commit:
                run_git_commit(ws, [draft_filename], f"[Draft] Round 1 {mode} draft by {drafter}", drafter)
        else:
            debate_log.append(f"\n---\n## Round {round_idx} (Rotating Drafter: `{drafter}`)\n")

        critiques_summary: List[str] = []
        for reviewer in reviewers:
            if is_research:
                critique_prompt = (
                    f"You are an Academic Peer Reviewer (`{reviewer}`). Rigorously audit this research draft "
                    "for logical fallacies, ungrounded assertions, missing citations, or counter-theories. "
                    f"Focus on intellectual rigor and conceptual clarity. Do NOT critique code.\n\n"
                    f"Research Draft:\n{current_draft}"
                )
            else:
                critique_prompt = (
                    f"You are an Adversarial Peer Reviewer (`{reviewer}`). Brutally audit this draft "
                    "for bugs, edge cases, security risks, or suboptimal design. Provide concrete fixes.\n\n"
                    f"Draft:\n{current_draft}"
                )
            critique = call_with_fallback(config, reviewer, [{"role": "user", "content": critique_prompt}])
            eval_result = evaluate_critique(config, drafter, critique)
            critiques_summary.append(
                f"### Reviewer: `{reviewer}` | Score: **{eval_result['final_score']}** ({eval_result['status']})\n\n{critique}"
            )

        # Include local external review file (e.g., from Claude Desktop) if present on Round 1
        if round_idx == 1 and external_review_file and external_review_file.exists():
            ext_text = external_review_file.read_text(encoding="utf-8")
            ext_score = evaluate_critique(config, drafter, ext_text)
            critiques_summary.append(
                f"### External File Reviewer (`{external_review_file.name}`) | Score: **{ext_score['final_score']}** ({ext_score['status']})\n\n{ext_text}"
            )

        debate_log.extend(critiques_summary)

        if is_research:
            synthesis_prompt = (
                f"You are the Academic Council Chair (`{drafter}`). Incorporate all research critiques marked Accepted "
                "(score >= 3.5), reconcile conflicting arguments, dismiss weak points, and produce a publication-grade "
                f"final research paper/proposal.\n\n"
                f"Current Draft:\n{current_draft}\n\n"
                "Peer Critiques:\n" + "\n\n".join(critiques_summary)
            )
        else:
            synthesis_prompt = (
                f"You are the Council Chairman (`{drafter}`). Incorporate all critiques marked Accepted "
                "(score >= 3.5), address Contested points, reject weak objections with brief rationale, "
                "and produce an upgraded, clean solution.\n\n"
                f"Current Draft:\n{current_draft}\n\n"
                "Peer Critiques:\n" + "\n\n".join(critiques_summary)
            )
        current_draft = call_with_fallback(config, drafter, [{"role": "user", "content": synthesis_prompt}])

    final_filename = "final_research_paper.md" if is_research else "final_solution.md"
    final_path = ws / final_filename
    final_path.write_text(current_draft, encoding="utf-8")
    (ws / "council_debate_log.md").write_text("\n".join(debate_log), encoding="utf-8")

    if config.git_auto_commit:
        run_git_commit(
            ws,
            [final_filename, "council_debate_log.md"],
            f"[Consensus] Final {mode} deliverable synthesized across {config.max_rounds} rounds",
            "Council-Chairman",
        )
    return final_path


def main() -> int:
    """CLI entry point for AI Council Orchestrator."""
    parser = argparse.ArgumentParser(description="Multi-Platform AI Debate Council Orchestrator")
    parser.add_argument("--prompt", type=str, help="Problem statement or assignment prompt")
    parser.add_argument("--file", type=str, help="Path to a text/markdown file containing the problem")
    parser.add_argument("--workspace", type=str, default=None, help="Workspace directory path")
    parser.add_argument("--rounds", type=int, default=None, help="Number of rotating debate rounds")
    parser.add_argument("--mode", type=str, choices=["code", "research"], default="code", help="Debate mode: code or research (R-variant)")
    parser.add_argument("--external-review", type=str, default="ai_peer_review.md", help="Optional local peer review file")
    args = parser.parse_args()

    config = load_config(args.workspace)
    if args.rounds:
        config.max_rounds = args.rounds

    if args.prompt:
        problem = args.prompt
    elif args.file:
        problem = Path(args.file).read_text(encoding="utf-8")
    else:
        print("Error: Provide either --prompt or --file.", file=sys.stderr)
        return 1

    ext_path = config.workspace_dir / args.external_review if args.external_review else None
    print(f"[*] Starting AI Council [{args.mode.upper()} MODE] ({config.max_rounds} rounds) in: {config.workspace_dir}")
    print(f"[*] Models: {', '.join(config.models)}")

    final_file = run_council(config, problem, external_review_file=ext_path, mode=args.mode)
    print(f"[+] Consensus complete! Saved to: {final_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
