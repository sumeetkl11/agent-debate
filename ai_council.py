"""AI Council Orchestrator.

Automates multi-model debate, identity verification, quantitative peer-review
scoring (1-5 scale), per-model contribution tracking, and Git-backed audit
commits using OpenRouter / FreeLLMAPI / OmniRoute with zero external deps.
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
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

WEIGHTS = {
    "rigor": 0.35,
    "impact": 0.30,
    "feasibility": 0.20,
    "actionability": 0.15,
}

OMNIROUTE_NON_GEMINI_POOL = [
    "kiro/claude-sonnet-4.5",
    "ddgw/gpt-5.4-mini",
    "antigravity/claude-sonnet-4-6",
    "antigravity/claude-opus-4-6-thinking",
    "kr/deepseek-3.2",
]

# 3-Model Conditional Specialist Trio (3 Separate Providers = Separate Load):
# 1. Antigravity / Gemini 4 Hydrogen -> antigravity/gemini-3.8-flash-high (Orchestration & Synthesis)
# 2. Anthropic via Kiro             -> kiro/claude-sonnet-4.5 (Deep Coding, Concurrency & Security Audit)
# 3. OpenAI via DuckDuckGo          -> ddgw/gpt-5.4-mini (Fast Reasoning, Research, Docs & Sanity Checks)
SPECIALIST_PROFILES: Dict[str, Dict[str, object]] = {
    "coding_architecture": {
        "lead_gemini": "antigravity/gemini-3.8-flash-high",
        "primary_specialist": "kiro/claude-sonnet-4.5",
        "secondary_verifier": "ddgw/gpt-5.4-mini",
        "reason": "Deep coding, concurrency, security, and systems architecture -> Anthropic (Kiro) leads implementation, OpenAI (DuckDuckGo) cross-verifies edge cases, Gemini leads synthesis.",
        "keywords": (
            "code", "python", "javascript", "typescript", "api", "bug", "debug", "refactor",
            "thread", "async", "lock", "database", "sql", "security", "auth", "class",
            "function", "algorithm", "cache", "rate limiter", "architecture", "docker", "test",
        ),
    },
    "research_reasoning": {
        "lead_gemini": "antigravity/gemini-3.8-flash-high",
        "primary_specialist": "ddgw/gpt-5.4-mini",
        "secondary_verifier": "kiro/claude-sonnet-4.5",
        "reason": "Academic research, documentation, comparison, and fast logical clarity -> OpenAI (DuckDuckGo) leads structured analysis, Anthropic (Kiro) provides adversarial depth, Gemini synthesizes.",
        "keywords": (
            "research", "paper", "thesis", "essay", "proposal", "explain", "compare",
            "analyze", "summary", "documentation", "readme", "study", "assignment",
            "literature", "pros and cons", "strategy", "plan", "report",
        ),
    },
}


def route_task_by_condition(problem: str, mode: str = "code", exclude_gemini: bool = False) -> Dict[str, object]:
    """Select the optimal non-overlapping multi-provider model order for a task."""
    lower = problem.lower()
    research_hits = sum(1 for kw in SPECIALIST_PROFILES["research_reasoning"]["keywords"] if kw in lower)
    coding_hits = sum(1 for kw in SPECIALIST_PROFILES["coding_architecture"]["keywords"] if kw in lower)

    if mode == "research" or (research_hits > coding_hits and coding_hits == 0):
        profile_name = "research_reasoning"
    else:
        profile_name = "coding_architecture"

    profile = SPECIALIST_PROFILES[profile_name]
    ordered_models = [
        str(profile["lead_gemini"]),
        str(profile["primary_specialist"]),
        str(profile["secondary_verifier"]),
    ]
    if exclude_gemini:
        ordered_models = [m for m in ordered_models if not is_gemini_or_router(m)]

    return {
        "profile": profile_name,
        "models": ordered_models,
        "primary_specialist": str(profile["primary_specialist"]),
        "secondary_verifier": str(profile["secondary_verifier"]),
        "lead_gemini": None if exclude_gemini else str(profile["lead_gemini"]),
        "reason": str(profile["reason"]),
    }


NON_GEMINI_DEFAULT_POOL = [
    "mistral-small-3.2-24b",
    "gpt-oss-120b",
    "qwen2.5-vl-72b",
    "nemotron-3-ultra-550b",
    "gpt-oss-20b",
    "qwen3.5-9b",
    "nemotron-3.5-lightning",
]


@dataclass
class ModelStats:
    """Tracks per-model participation, identity, tokens, and code output."""

    requested_model: str
    actual_api_model: str = ""
    self_identity: str = ""
    responses_count: int = 0
    failures_count: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    wrote_code: bool = False
    code_blocks_count: int = 0
    scores: List[float] = field(default_factory=list)
    roles_performed: List[str] = field(default_factory=list)
    last_error: str = ""

    @property
    def avg_score(self) -> Optional[float]:
        return round(sum(self.scores) / len(self.scores), 2) if self.scores else None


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
    exclude_gemini: bool = False


def is_gemini_or_router(model_id: str) -> bool:
    """Return True if a model ID belongs to Gemini/Gemma or an opaque auto-router."""
    lower = model_id.lower()
    return any(tok in lower for tok in ("gemini", "gemma", "auto", "fusion", "router"))


def contains_code_block(text: str) -> Tuple[bool, int]:
    """Detect fenced code blocks or obvious code definitions inside a response."""
    fenced = re.findall(r"```[\s\S]*?```", text)
    if fenced:
        return True, len(fenced)
    has_inline_code = bool(re.search(r"^\s*(def |class |import |from |function |const |public class )", text, re.MULTILINE))
    return has_inline_code, (1 if has_inline_code else 0)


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


def load_config(workspace: Optional[str] = None, exclude_gemini: bool = False) -> CouncilConfig:
    """Build CouncilConfig from workspace .env and environment variables."""
    ws_dir = Path(workspace or os.getenv("WORKSPACE_DIR", ".")).resolve()
    load_dotenv_file(ws_dir / ".env")

    openrouter_url = os.getenv("OPENROUTER_BASE_URL", DEFAULT_OPENROUTER_URL)
    if exclude_gemini:
        if "20128" in openrouter_url:
            models = list(OMNIROUTE_NON_GEMINI_POOL)
            fallback = "ddgw/gpt-5.4-mini"
        else:
            models = list(NON_GEMINI_DEFAULT_POOL)
            fallback = "mistral-small-3.2-24b"
    else:
        drafter = os.getenv("MODEL_DRAFTER", "antigravity/gemini-3.8-flash-high")
        critic_1 = os.getenv("MODEL_CRITIC_1", "kiro/claude-sonnet-4.5")
        critic_2 = os.getenv("MODEL_CRITIC_2", "ddgw/gpt-5.4-mini")
        models = [drafter, critic_1, critic_2]
        fallback = os.getenv("MODEL_FALLBACK", "ddgw/gpt-5.4-mini")

    return CouncilConfig(
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY", ""),
        openrouter_url=openrouter_url,
        omnirag_api_key=os.getenv("OMNIRAG_API_KEY", ""),
        omnirag_url=os.getenv("OMNIRAG_BASE_URL", ""),
        workspace_dir=ws_dir,
        models=models,
        fallback_model=fallback,
        max_rounds=int(os.getenv("MAX_DEBATE_ROUNDS", "2")),
        score_threshold=float(os.getenv("SCORE_THRESHOLD", "3.5")),
        git_auto_commit=os.getenv("GIT_AUTO_COMMIT", "true").lower() == "true",
        exclude_gemini=exclude_gemini,
    )


def discover_available_models(url: str, api_key: str, exclude_gemini: bool = True) -> List[str]:
    """Query the /v1/models endpoint and return available text model IDs."""
    models_url = url.replace("/chat/completions", "/models")
    req = urllib.request.Request(models_url, headers={"Authorization": f"Bearer {api_key}"}, method="GET")
    with urllib.request.urlopen(req, timeout=10.0) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    discovered: List[str] = []
    for item in data.get("data", []):
        if item.get("available") is False:
            continue
        mid = str(item.get("id", ""))
        if not mid:
            continue
        if exclude_gemini and is_gemini_or_router(mid):
            continue
        if any(guard in mid.lower() for guard in ("guard", "embed", "aihorde", "pythia")):
            continue
        discovered.append(mid)
    return discovered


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


def resolve_model_alias(model: str, exclude_gemini: bool = False) -> str:
    """Map friendly role aliases to active proxy model identifiers."""
    if exclude_gemini and model.lower() == "antigravity":
        return "gpt-oss-120b"
    aliases = {
        "antigravity": "auto",
        "claude": "claude-sonnet-4-5",
        "llama": "llama-3.3-70b",
    }
    return aliases.get(model.lower(), model)


def call_chat_endpoint_full(
    url: str,
    api_key: str,
    model: str,
    messages: List[Dict[str, str]],
    retries: int = 2,
    timeout: float = 90.0,
    exclude_gemini: bool = False,
) -> Dict[str, Any]:
    """Send chat completion request and return content, actual model, and usage."""
    if not api_key or "your-" in api_key:
        raise ValueError("Missing valid API key. Please configure OPENROUTER_API_KEY in .env.")

    resolved_model = resolve_model_alias(model, exclude_gemini=exclude_gemini)
    if exclude_gemini and is_gemini_or_router(resolved_model):
        raise ValueError(f"Blocked Gemini/router model '{resolved_model}' because --no-gemini is active.")

    payload = json.dumps({"model": resolved_model, "messages": messages, "temperature": 0.3}).encode("utf-8")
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
                return {
                    "content": body["choices"][0]["message"]["content"],
                    "model": body.get("model", resolved_model),
                    "usage": body.get("usage", {}),
                }
        except urllib.error.HTTPError as err:
            last_error = err
            if err.code in (429, 502, 503, 504):
                time.sleep(2 ** attempt)
                continue
            raise
        except Exception as err:
            last_error = err
            time.sleep(1)

    raise RuntimeError(f"API call failed for model '{model}' after {retries} retries: {last_error}")


def call_chat_endpoint(
    url: str,
    api_key: str,
    model: str,
    messages: List[Dict[str, str]],
    retries: int = 3,
    timeout: float = 60.0,
) -> str:
    """Backwards-compatible wrapper returning only response text."""
    return call_chat_endpoint_full(url, api_key, model, messages, retries=retries, timeout=timeout)["content"]


def call_with_fallback(config: CouncilConfig, model: str, messages: List[Dict[str, str]]) -> str:
    """Call primary model, falling back across configured fallback and peer models on errors."""
    try:
        return call_chat_endpoint_full(
            config.openrouter_url,
            config.openrouter_api_key,
            model,
            messages,
            exclude_gemini=config.exclude_gemini,
        )["content"]
    except Exception as primary_err:
        candidates = [config.fallback_model] + [m for m in config.models if m != model]
        if not config.exclude_gemini:
            candidates.append("auto")
        seen = {model}
        for candidate in candidates:
            if not candidate or candidate in seen:
                continue
            seen.add(candidate)
            if config.exclude_gemini and is_gemini_or_router(candidate):
                continue
            try:
                return call_chat_endpoint_full(
                    config.openrouter_url,
                    config.openrouter_api_key,
                    candidate,
                    messages,
                    retries=1,
                    exclude_gemini=config.exclude_gemini,
                )["content"]
            except Exception:
                pass

        if (
            not config.exclude_gemini
            and config.omnirag_api_key
            and config.omnirag_url
            and "example" not in config.omnirag_url
            and "your-" not in config.omnirag_api_key
        ):
            try:
                return call_chat_endpoint(config.omnirag_url, config.omnirag_api_key, "auto/best-chat", messages, retries=1)
            except Exception:
                pass

        raise primary_err


def call_tracked(
    config: CouncilConfig,
    model: str,
    messages: List[Dict[str, str]],
    tracker: Dict[str, ModelStats],
    role_label: str,
    allow_fallback: bool = True,
) -> Optional[str]:
    """Call a specific model and record exact identity, tokens, and code metrics."""
    stats = tracker.setdefault(model, ModelStats(requested_model=model))
    try:
        res = call_chat_endpoint_full(
            config.openrouter_url,
            config.openrouter_api_key,
            model,
            messages,
            retries=2,
            exclude_gemini=config.exclude_gemini,
        )
        content = str(res["content"])
        usage = res.get("usage") or {}
        stats.actual_api_model = str(res.get("model") or model)
        stats.responses_count += 1
        stats.prompt_tokens += int(usage.get("prompt_tokens", 0) or 0)
        stats.completion_tokens += int(usage.get("completion_tokens", 0) or 0)
        stats.total_tokens += int(usage.get("total_tokens", 0) or 0)
        if role_label not in stats.roles_performed:
            stats.roles_performed.append(role_label)

        has_code, block_count = contains_code_block(content)
        if has_code:
            stats.wrote_code = True
            stats.code_blocks_count += block_count
        return content
    except Exception as err:
        stats.failures_count += 1
        stats.last_error = str(err)
        if allow_fallback:
            return call_with_fallback(config, model, messages)
        return None


def run_identity_handshake(config: CouncilConfig, models: List[str], tracker: Dict[str, ModelStats]) -> List[str]:
    """Ask every model to identify itself before the debate begins."""
    active_models: List[str] = []
    prompt = "State strictly in 1 concise sentence: what exact AI model name and organization/provider are you?"
    for m in models:
        if config.exclude_gemini and is_gemini_or_router(m):
            continue
        print(f"[*] Probing identity of '{m}'...", flush=True)
        reply = call_tracked(config, m, [{"role": "user", "content": prompt}], tracker, "Identity Check", allow_fallback=False)
        if reply is not None:
            clean_reply = re.sub(r"\s+", " ", reply).strip()
            tracker[m].self_identity = clean_reply
            active_models.append(m)
            print(f"    [+] {m} -> {clean_reply[:100]}", flush=True)
        else:
            print(f"    [-] {m} unavailable ({tracker[m].last_error})", flush=True)
    return active_models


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


def evaluate_critique(
    config: CouncilConfig,
    evaluator_model: str,
    critique_text: str,
    tracker: Optional[Dict[str, ModelStats]] = None,
) -> Dict[str, object]:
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
    if tracker is not None:
        raw = call_tracked(config, evaluator_model, [{"role": "user", "content": eval_prompt}], tracker, "Scoring") or ""
    else:
        raw = call_with_fallback(config, evaluator_model, [{"role": "user", "content": eval_prompt}])
    scores = parse_score_json(raw)
    scores["status"] = classify_score(scores["final_score"], config.score_threshold)
    return scores


def render_tracking_report(tracker: Dict[str, ModelStats], mode: str, exclude_gemini: bool) -> str:
    """Format a Markdown tracking table summarizing every model's identity and help."""
    lines = [
        "# Model Participation & Contribution Report",
        f"**Generated:** {datetime.now().isoformat()}",
        f"**Mode:** {mode} | **Gemini Excluded:** {exclude_gemini}",
        "",
        "## Summary Table",
        "| Requested Model | Actual API Model | Responses | Tokens Used | Wrote Code? | Avg Score | Roles | Status |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |",
    ]
    for stats in tracker.values():
        code_str = f"Yes ({stats.code_blocks_count})" if stats.wrote_code else "No"
        score_str = str(stats.avg_score) if stats.avg_score is not None else "—"
        roles_str = ", ".join(stats.roles_performed) if stats.roles_performed else "None"
        status_str = "Active" if stats.responses_count > 0 else f"Failed ({stats.last_error[:40]})"
        lines.append(
            f"| `{stats.requested_model}` | `{stats.actual_api_model or '—'}` | {stats.responses_count} | "
            f"{stats.total_tokens} | {code_str} | {score_str} | {roles_str} | {status_str} |"
        )

    lines.extend(["", "## Model Self-Reported Identities"])
    for stats in tracker.values():
        if stats.self_identity:
            lines.append(f"- **`{stats.requested_model}`** (`{stats.actual_api_model}`): {stats.self_identity}")
        elif stats.last_error:
            lines.append(f"- **`{stats.requested_model}`**: Unavailable — `{stats.last_error}`")
    lines.append("")
    return "\n".join(lines)


def run_council(
    config: CouncilConfig,
    problem: str,
    external_review_file: Optional[Path] = None,
    mode: str = "code",
    verify_identity: bool = True,
) -> Path:
    """Run the rotating multi-round AI debate and save outputs + tracking report."""
    ws = config.workspace_dir
    ws.mkdir(parents=True, exist_ok=True)
    is_research = mode == "research"
    mode_label = "Research & Reasoning (R-Variant)" if is_research else "Technical & Code Architecture"
    tracker: Dict[str, ModelStats] = {}

    active_models = list(config.models)
    if verify_identity:
        probed = run_identity_handshake(config, config.models, tracker)
        if probed:
            active_models = probed

    debate_log: List[str] = [
        f"# AI Council Debate Log ({mode_label})",
        f"**Started:** {datetime.now().isoformat()}",
        f"**Active Models:** {', '.join(active_models)}",
        f"**Topic / Problem:**\n{problem}\n",
    ]

    if tracker:
        debate_log.append("## Round 0: Model Identity Verification")
        for m in active_models:
            debate_log.append(f"- **`{m}`** (`{tracker[m].actual_api_model}`): {tracker[m].self_identity}")
        debate_log.append("")

    current_draft = ""
    final_filename = "final_research_paper.md" if is_research else "final_solution.md"
    final_path = ws / final_filename

    try:
        for round_idx in range(1, config.max_rounds + 1):
            drafter = active_models[(round_idx - 1) % len(active_models)]
            reviewers = [m for m in active_models if m != drafter]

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
                        f"technical solution with clean working code for the following problem:\n\n{problem}"
                    )
                print(f"[*] Round 1 Drafter: {drafter}", flush=True)
                current_draft = call_tracked(config, drafter, [{"role": "user", "content": draft_prompt}], tracker, "Drafter") or ""
                draft_filename = "research_draft.md" if is_research else "initial_draft.md"
                (ws / draft_filename).write_text(current_draft, encoding="utf-8")
                debate_log.append(f"## Round 1 Initial Draft (`{drafter}`)\n\n{current_draft}\n")
                if config.git_auto_commit:
                    run_git_commit(ws, [draft_filename], f"[Draft] Round 1 {mode} draft by {drafter}", drafter)
            else:
                debate_log.append(f"\n---\n## Round {round_idx} (Rotating Drafter: `{drafter}`)\n")

            critiques_summary: List[str] = []
            for reviewer in reviewers:
                print(f"[*] Round {round_idx} Reviewer: {reviewer}", flush=True)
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
                        "for bugs, edge cases, security risks, or suboptimal design. Provide concrete code fixes.\n\n"
                        f"Draft:\n{current_draft}"
                    )
                critique = call_tracked(
                    config, reviewer, [{"role": "user", "content": critique_prompt}], tracker, "Reviewer", allow_fallback=False
                )
                if critique is None:
                    continue
                eval_result = evaluate_critique(config, drafter, critique, tracker=tracker)
                tracker[reviewer].scores.append(float(eval_result["final_score"]))
                critiques_summary.append(
                    f"### Reviewer: `{reviewer}` | Score: **{eval_result['final_score']}** ({eval_result['status']})\n\n{critique}"
                )

            if round_idx == 1 and external_review_file and external_review_file.exists():
                ext_text = external_review_file.read_text(encoding="utf-8")
                ext_score = evaluate_critique(config, drafter, ext_text, tracker=tracker)
                critiques_summary.append(
                    f"### External File Reviewer (`{external_review_file.name}`) | Score: **{ext_score['final_score']}** ({ext_score['status']})\n\n{ext_text}"
                )

            debate_log.extend(critiques_summary)

            rebuttal_prompt = (
                f"You are the Lead Debater (`{drafter}`). Review all peer critiques below:\n"
                "1. Concede points that identify real flaws or edge cases (Score >= 3.5).\n"
                "2. Rebut objections that represent over-engineering or false premises.\n"
                "3. State your revised technical stance before final synthesis.\n\n"
                f"Draft:\n{current_draft}\n\n"
                "Peer Critiques:\n" + "\n\n".join(critiques_summary)
            )
            rebuttal = call_tracked(config, drafter, [{"role": "user", "content": rebuttal_prompt}], tracker, "Rebuttal") or ""
            debate_log.append(f"\n### Rebuttal & Defense (`{drafter}`)\n\n{rebuttal}\n")

            if is_research:
                synthesis_prompt = (
                    f"You are the Academic Council Chair (`{drafter}`). Incorporate all research critiques marked Accepted "
                    "(score >= 3.5), reconcile conflicting arguments, dismiss weak points, and produce a publication-grade "
                    f"final research paper/proposal.\n\n"
                    f"Current Draft:\n{current_draft}\n\n"
                    f"Rebuttal:\n{rebuttal}\n\n"
                    "Peer Critiques:\n" + "\n\n".join(critiques_summary)
                )
            else:
                synthesis_prompt = (
                    f"You are the Council Chairman (`{drafter}`). Incorporate all critiques marked Accepted "
                    "(score >= 3.5), address Contested points, reject weak objections with brief rationale, "
                    "and produce an upgraded, clean solution with working code.\n\n"
                    f"Current Draft:\n{current_draft}\n\n"
                    f"Rebuttal:\n{rebuttal}\n\n"
                    "Peer Critiques:\n" + "\n\n".join(critiques_summary)
                )
            current_draft = call_tracked(config, drafter, [{"role": "user", "content": synthesis_prompt}], tracker, "Synthesizer") or current_draft
    finally:
        if current_draft:
            final_path.write_text(current_draft, encoding="utf-8")
        (ws / "council_debate_log.md").write_text("\n".join(debate_log), encoding="utf-8")
        tracking_report = render_tracking_report(tracker, mode=mode, exclude_gemini=config.exclude_gemini)
        (ws / "model_tracking_report.md").write_text(tracking_report, encoding="utf-8")

    if config.git_auto_commit:
        run_git_commit(
            ws,
            [final_filename, "council_debate_log.md", "model_tracking_report.md"],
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
    parser.add_argument("--mode", type=str, choices=["code", "research"], default="code", help="Debate mode: code or research")
    parser.add_argument("--no-gemini", action="store_true", help="Strictly exclude all Gemini/Gemma/auto-router models")
    parser.add_argument("--no-smart-route", action="store_true", help="Disable conditional specialist routing and use static .env order")
    parser.add_argument("--route-only", action="store_true", help="Print conditional routing decision and exit without calling APIs")
    parser.add_argument("--discover", action="store_true", help="Auto-discover available models from /v1/models")
    parser.add_argument("--skip-identity", action="store_true", help="Skip initial model identity handshake")
    parser.add_argument("--external-review", type=str, default="ai_peer_review.md", help="Optional local peer review file")
    args = parser.parse_args()

    config = load_config(args.workspace, exclude_gemini=args.no_gemini)
    if args.rounds:
        config.max_rounds = args.rounds

    if args.prompt:
        problem = args.prompt
    elif args.file:
        problem = Path(args.file).read_text(encoding="utf-8")
    else:
        print("Error: Provide either --prompt or --file.", file=sys.stderr)
        return 1

    if not args.no_smart_route and "20128" in config.openrouter_url:
        route_plan = route_task_by_condition(problem, mode=args.mode, exclude_gemini=args.no_gemini)
        config.models = list(route_plan["models"])
        print(f"[*] Conditional Route Matched: {route_plan['profile']}")
        print(f"[*] Routing Rationale: {route_plan['reason']}")
        if args.route_only:
            print(f"[*] Selected Models: {', '.join(config.models)}")
            return 0

    if args.discover and config.openrouter_api_key:
        try:
            discovered = discover_available_models(config.openrouter_url, config.openrouter_api_key, exclude_gemini=args.no_gemini)
            if discovered:
                config.models = discovered[:8]
        except Exception as err:
            print(f"[!] Model discovery failed, using default pool: {err}", file=sys.stderr)

    ext_path = config.workspace_dir / args.external_review if args.external_review else None
    print(f"[*] Starting AI Council [{args.mode.upper()} MODE] ({config.max_rounds} rounds) | no-gemini={config.exclude_gemini}")
    print(f"[*] Candidate Models: {', '.join(config.models)}")

    final_file = run_council(
        config,
        problem,
        external_review_file=ext_path,
        mode=args.mode,
        verify_identity=not args.skip_identity,
    )
    print(f"[+] Consensus complete! Saved to: {final_file}")
    print(f"[+] Tracking report saved to: {config.workspace_dir / 'model_tracking_report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
