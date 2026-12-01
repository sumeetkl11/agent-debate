"""Unit tests for AI Council Orchestrator and Watcher."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ai_council
import watcher


class TestCouncilScoringAndParsing(unittest.TestCase):
    """Verify quantitative scoring matrix, JSON parsing, and thresholds."""

    def test_weighted_score_calculation(self) -> None:
        score = ai_council.compute_weighted_score(rigor=5.0, impact=4.0, feasibility=4.0, actionability=3.0)
        self.assertEqual(score, 4.2)

    def test_weighted_score_clamps_out_of_bounds(self) -> None:
        self.assertEqual(ai_council.compute_weighted_score(10, 10, 10, 10), 5.0)
        self.assertEqual(ai_council.compute_weighted_score(-2, 0, 0, 0), 1.0)

    def test_classify_score_thresholds(self) -> None:
        self.assertEqual(ai_council.classify_score(3.5), "Accepted")
        self.assertEqual(ai_council.classify_score(4.6), "Accepted")
        self.assertEqual(ai_council.classify_score(3.0), "Contested")
        self.assertEqual(ai_council.classify_score(2.4), "Rejected")

    def test_parse_score_json_handles_markdown_fences(self) -> None:
        noisy = 'Here is the evaluation:\n```json\n{"rigor": 4, "impact": 5, "feasibility": 3, "actionability": 4}\n```'
        parsed = ai_council.parse_score_json(noisy)
        self.assertEqual(parsed["final_score"], 4.1)

    def test_parse_score_json_fallback_on_garbage(self) -> None:
        parsed = ai_council.parse_score_json("not valid json at all")
        self.assertEqual(parsed["final_score"], 3.0)

    def test_gemini_exclusion_and_code_detection(self) -> None:
        self.assertTrue(ai_council.is_gemini_or_router("gemini-3.8-flash"))
        self.assertTrue(ai_council.is_gemini_or_router("gemma-4-31b-it"))
        self.assertTrue(ai_council.is_gemini_or_router("auto"))
        self.assertFalse(ai_council.is_gemini_or_router("gpt-oss-120b"))
        self.assertFalse(ai_council.is_gemini_or_router("mistral-small-3.2-24b"))

        has_code, count = ai_council.contains_code_block("Here is code:\n```python\nprint('hi')\n```")
        self.assertTrue(has_code)
        self.assertEqual(count, 1)

        has_no_code, count_zero = ai_council.contains_code_block("Only plain conceptual prose here.")
        self.assertFalse(has_no_code)
        self.assertEqual(count_zero, 0)

    def test_conditional_routing_selects_distinct_providers(self) -> None:
        code_route = ai_council.route_task_by_condition("Build a thread-safe Redis lock in Python", mode="code")
        self.assertEqual(code_route["profile"], "coding_architecture")
        self.assertEqual(code_route["models"][0], "antigravity/gemini-3.8-flash-high")
        self.assertEqual(code_route["models"][1], "kiro/claude-sonnet-4.5")
        self.assertEqual(code_route["models"][2], "ddgw/gpt-5.4-mini")

        research_route = ai_council.route_task_by_condition("Explain and compare thesis methodologies", mode="research")
        self.assertEqual(research_route["profile"], "research_reasoning")
        self.assertEqual(research_route["models"][1], "ddgw/gpt-5.4-mini")
        self.assertEqual(research_route["models"][2], "kiro/claude-sonnet-4.5")


class TestEnvAndEndToEndDebate(unittest.TestCase):
    """Verify .env loading, watcher snapshotting, and mocked debate execution."""

    def test_load_dotenv_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text('TEST_COUNCIL_KEY="secret-123"\n# comment\nINVALID_LINE\n', encoding="utf-8")
            os.environ.pop("TEST_COUNCIL_KEY", None)
            loaded = ai_council.load_dotenv_file(env_file)
            self.assertEqual(loaded["TEST_COUNCIL_KEY"], "secret-123")
            self.assertEqual(os.environ.get("TEST_COUNCIL_KEY"), "secret-123")
            os.environ.pop("TEST_COUNCIL_KEY", None)

    def test_watcher_snapshot_ignores_generated_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ai_peer_review.md").write_text("review", encoding="utf-8")
            (root / "final_solution.md").write_text("final", encoding="utf-8")
            snap = watcher.snapshot_markdown_files(root)
            self.assertIn("ai_peer_review.md", snap)
            self.assertNotIn("final_solution.md", snap)

    def test_run_council_end_to_end_with_identity_and_tracking(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            ext_review = ws / "ai_peer_review.md"
            ext_review.write_text("# Review\nCheck edge cases.", encoding="utf-8")

            config = ai_council.CouncilConfig(
                openrouter_api_key="test-key",
                openrouter_url="https://example.invalid",
                omnirag_api_key="",
                omnirag_url="",
                workspace_dir=ws,
                models=["gpt-oss-120b", "mistral-small-3.2-24b"],
                fallback_model="mistral-small-3.2-24b",
                max_rounds=1,
                score_threshold=3.5,
                git_auto_commit=False,
                exclude_gemini=True,
            )

            def fake_call(_url, _key, model, messages, **_kwargs):
                content = messages[0]["content"]
                if "exact AI model name" in content:
                    return {"content": f"I am {model}.", "model": model, "usage": {"total_tokens": 20}}
                if "Respond ONLY with JSON" in content:
                    return {
                        "content": '{"rigor": 4.5, "impact": 4.0, "feasibility": 4.0, "actionability": 4.0}',
                        "model": model,
                        "usage": {"total_tokens": 30},
                    }
                if "Council Chairman" in content:
                    return {
                        "content": "# Final Solution\n```python\nprint('consensus')\n```",
                        "model": model,
                        "usage": {"total_tokens": 50},
                    }
                return {
                    "content": "```python\ndef solve():\n    return 42\n```",
                    "model": model,
                    "usage": {"total_tokens": 40},
                }

            with patch.object(ai_council, "call_chat_endpoint_full", side_effect=fake_call):
                final_file = ai_council.run_council(config, "Build a cache", external_review_file=ext_review, verify_identity=True)

            self.assertTrue(final_file.exists())
            self.assertIn("Final Solution", final_file.read_text(encoding="utf-8"))
            self.assertTrue((ws / "initial_draft.md").exists())
            self.assertTrue((ws / "council_debate_log.md").exists())
            tracking = (ws / "model_tracking_report.md").read_text(encoding="utf-8")
            self.assertIn("gpt-oss-120b", tracking)
            self.assertIn("mistral-small-3.2-24b", tracking)
            self.assertIn("Yes (", tracking)


if __name__ == "__main__":
    unittest.main()
