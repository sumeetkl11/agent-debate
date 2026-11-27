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
        # 5*0.35 + 4*0.30 + 4*0.20 + 3*0.15 = 1.75 + 1.20 + 0.80 + 0.45 = 4.20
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
        # 4*0.35 + 5*0.30 + 3*0.20 + 4*0.15 = 1.40 + 1.50 + 0.60 + 0.60 = 4.10
        self.assertEqual(parsed["final_score"], 4.1)

    def test_parse_score_json_fallback_on_garbage(self) -> None:
        parsed = ai_council.parse_score_json("not valid json at all")
        self.assertEqual(parsed["final_score"], 3.0)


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

    def test_run_council_end_to_end_mocked(self) -> None:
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
                models=["model-a", "model-b"],
                fallback_model="model-fallback",
                max_rounds=2,
                score_threshold=3.5,
                git_auto_commit=False,
            )

            def fake_call(_cfg, _model, messages):
                content = messages[0]["content"]
                if "Respond ONLY with JSON" in content:
                    return '{"rigor": 4.5, "impact": 4.0, "feasibility": 4.0, "actionability": 4.0}'
                if "Council Chairman" in content:
                    return "# Final Synthesized Code\nprint('consensus')"
                return "Mock response output"

            with patch.object(ai_council, "call_with_fallback", side_effect=fake_call):
                final_file = ai_council.run_council(config, "Build a cache", external_review_file=ext_review)

            self.assertTrue(final_file.exists())
            self.assertIn("Final Synthesized Code", final_file.read_text(encoding="utf-8"))
            self.assertTrue((ws / "initial_draft.md").exists())
            self.assertTrue((ws / "council_debate_log.md").exists())


if __name__ == "__main__":
    unittest.main()
