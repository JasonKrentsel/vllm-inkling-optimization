# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

"""Regression checks for the dependency-free endpoint measurement helpers."""

import base64
import io
import json
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "inkling" / "benchmarks"))
from quality import long_document  # noqa: E402
from run_benchmarks import (  # noqa: E402
    Client,
    counter_changes,
    exact_prompt,
    speculative_metrics,
    stream_result,
    summarize,
)
from smoke import cases, image_url  # noqa: E402


class HarnessTest(unittest.TestCase):
    def test_exact_context_leaves_requested_output_budget(self):
        prompt = exact_prompt([1, 2, 3], [4, 5], 262144 - 512)
        self.assertEqual(len(prompt), 261632)
        self.assertEqual(prompt[:6], [1, 2, 3, 1, 2, 3])
        self.assertEqual(prompt[-2:], [4, 5])
        with self.assertRaises(ValueError):
            exact_prompt([1], [2, 3], 2)

    def test_stream_usage_and_multi_token_events(self):
        entries = [
            {"choices": [{"token_ids": [21], "text": "one"}]},
            {"choices": [{"token_ids": [22, 23], "text": " two three"}]},
            {"choices": [{"token_ids": [], "finish_reason": "length"}]},
            {"choices": [], "usage": {"prompt_tokens": 100, "completion_tokens": 3}},
        ]
        events = b"".join(
            b"data:" + json.dumps(entry).encode() + b"\n\n" for entry in entries
        )
        client = Client("http://example.test/v1", 1)
        payload = {"ignore_eos": True, "max_tokens": 3}
        with patch.object(
            client, "open", return_value=io.BytesIO(events + b"data:[DONE]\n\n")
        ):
            record = stream_result(
                client, "/v1/completions", payload, time.perf_counter(), 100
            )
        self.assertNotIn("error", record)
        self.assertEqual([count for _, count in record["events"]], [1, 2])
        summary = summarize([record])
        self.assertEqual(summary["requests_completed"], 1)
        self.assertEqual(summary["multi_token_events"], 1)
        self.assertAlmostEqual(
            summary["stream_event_gap_s"]["p50"],
            2 * summary["estimated_inter_token_latency_s"]["p50"],
        )

    def test_truncated_stream_is_failure(self):
        client = Client("http://example.test/v1", 1)
        with patch.object(
            client, "open", return_value=io.BytesIO(b'data: {"choices":[]}\n\n')
        ):
            record = stream_result(client, "/v1/completions", {}, time.perf_counter())
        self.assertIn("before the [DONE] event", record["error"])

    def test_speculative_metrics_use_run_deltas_and_positions(self):
        prior = {
            "vllm:spec_decode_num_drafts_total": 10,
            "vllm:spec_decode_num_draft_tokens_total": 40,
        }
        after = {
            "vllm:spec_decode_num_drafts_total": 12,
            "vllm:spec_decode_num_draft_tokens_total": 48,
            "vllm:spec_decode_num_accepted_tokens_total": 5,
            'vllm:spec_decode_num_accepted_tokens_per_pos_total{position="0"}': 2,
        }
        result = speculative_metrics(counter_changes(prior, after))
        self.assertEqual(result["acceptance_rate"], 5 / 8)
        self.assertEqual(result["mean_accepted_per_step"], 2.5)
        self.assertEqual(result["accepted_fraction_of_steps_at_position"], {0: 1})
        self.assertIsNone(speculative_metrics({})["draft_tokens"])

    def test_vision_fixtures_and_counterfactual_order(self):
        url = image_url(text="4729")
        self.assertTrue(
            base64.b64decode(url.split(",", 1)[1]).startswith(b"\x89PNG\r\n\x1a\n")
        )
        fixtures = {
            name: (prompt[0]["content"], check) for name, prompt, check, _ in cases(0)
        }
        originals, check_original = fixtures["multiple-images"]
        reversed_images, check_reversed = fixtures["image-order-counterfactual"]
        self.assertEqual(originals[:2], reversed_images[:2][::-1])
        self.assertNotEqual(originals[0], originals[1])
        self.assertTrue(check_original({"content": "Red, blue."}))
        self.assertFalse(check_reversed({"content": "Red, blue."}))

    def test_long_retrieval_fixture_separates_clues_and_competing_codes(self):
        prompt = long_document(100)
        warehouse = prompt.index("project RS-91 is MZX")
        audit_code = prompt.index("warehouse MZX is 753186")
        distractor = prompt.index("audit code to 839031")
        self.assertLess(warehouse, audit_code)
        self.assertLess(audit_code, distractor)
        self.assertGreater(audit_code - warehouse, len(prompt) // 4)


if __name__ == "__main__":
    unittest.main()
