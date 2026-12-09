#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

"""Run the fixed SimpleQA Verified subset with normalized exact matching."""

import argparse
import hashlib
import json
import unicodedata
from pathlib import Path

from run_benchmarks import Client

FIXTURE = Path(__file__).with_name("fixtures") / "simpleqa-verified.json"
INSTRUCTION = (
    "Answer with only the shortest direct answer. Use digits for a numerical "
    "answer. If you do not know, respond with UNKNOWN."
)
ABSTENTION = "unknown"


def normalize(answer: str) -> str:
    answer = unicodedata.normalize("NFKC", answer).casefold()
    return " ".join(answer.strip().strip(" .!?'\"‘’“”`*").split())


def evaluate(client, model, sample, max_tokens):
    result = {"type": "sample", **sample}
    try:
        response = client.json(
            "/v1/chat/completions",
            {
                "model": model,
                "messages": [
                    {"role": "system", "content": INSTRUCTION},
                    {"role": "user", "content": sample["problem"]},
                ],
                "temperature": 0,
                "seed": 42,
                "reasoning_effort": "low",
                "max_tokens": max_tokens,
            },
        )
        choice = response["choices"][0]
        content = choice["message"]["content"]
        finish_reason = choice["finish_reason"]
        if finish_reason not in {"stop", "length"}:
            raise ValueError(f"Unexpected finish reason: {finish_reason!r}")
        normalized = normalize(content or "")
        result.update(
            response=content,
            normalized_response=normalized,
            finish_reason=finish_reason,
            exact_match=(
                finish_reason == "stop"
                and normalized != ABSTENTION
                and normalized == normalize(sample["answer"])
            ),
            abstained=normalized == ABSTENTION,
            usage=response.get("usage"),
        )
    except (
        OSError,
        RuntimeError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
    ) as error:
        result.update(exact_match=None, error=str(error))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    parser.add_argument("--model", help="Served model ID. Defaults to the only ID.")
    parser.add_argument("--output", required=True, type=Path, help="New JSONL file")
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--timeout", type=float, default=180)
    args = parser.parse_args()
    if not (args.max_tokens > 0 and args.timeout > 0):
        parser.error("max-tokens and timeout must be positive")

    fixture_bytes = FIXTURE.read_bytes()
    fixture = json.loads(fixture_bytes)
    client = Client(args.base_url, args.timeout)
    if args.model is None:
        models = client.json("/v1/models")["data"]
        if len(models) != 1:
            parser.error("specify --model if the endpoint does not list exactly one")
        args.model = models[0]["id"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    correct = abstentions = truncated = errors = 0
    with args.output.open("x", encoding="utf-8") as output:
        metadata = {
            "type": "metadata",
            "schema_version": 1,
            "source": fixture["source"],
            "fixture_sha256": hashlib.sha256(fixture_bytes).hexdigest(),
            "grader": "normalized_exact_match",
            "instruction": INSTRUCTION,
            "model": args.model,
            "temperature": 0,
            "seed": 42,
            "reasoning_effort": "low",
            "max_tokens": args.max_tokens,
        }
        print(json.dumps(metadata), file=output, flush=True)
        for sample in fixture["samples"]:
            result = evaluate(client, args.model, sample, args.max_tokens)
            print(json.dumps(result), file=output, flush=True)
            errors += "error" in result
            correct += result["exact_match"] is True
            abstentions += result.get("abstained", False)
            truncated += result.get("finish_reason") == "length"
        total = len(fixture["samples"])
        summary = {
            "type": "summary",
            "total": total,
            "correct": correct,
            "abstentions": abstentions,
            "truncated": truncated,
            "errors": errors,
            "exact_match_accuracy": correct / total if not errors else None,
        }
        print(json.dumps(summary), file=output)
        print(json.dumps(summary))
    return int(errors > 0)


if __name__ == "__main__":
    raise SystemExit(main())
