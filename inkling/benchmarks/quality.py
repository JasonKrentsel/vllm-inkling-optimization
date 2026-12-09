#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

"""Run fixed text regressions and optional near-limit long-context retrieval."""

import argparse
import json
from pathlib import Path

from run_benchmarks import CORPUS, Client, tokenize
from smoke import detects, messages, run_case

SAMPLES = (
    (
        "instruction",
        "Output the following identifier exactly, with no other text: lantern-824.",
        "lantern-824",
    ),
    ("general-knowledge", "What element has the chemical symbol W?", "tungsten"),
    (
        "obscure-knowledge",
        (
            "What is the last name of the scientist credited with naming "
            "the element gallium?"
        ),
        "Boisbaudran",
    ),
    (
        "reasoning",
        (
            "A box has 13 pairs of gloves, each with a left and a right glove. "
            "How many individual gloves are there?"
        ),
        "26",
    ),
    (
        "coding",
        (
            "When Python executes `xs = [[0]] * 3; xs[0][0] = 7; print(xs[2][0])`, "
            "which integer is printed?"
        ),
        "7",
    ),
)


def long_document(paragraphs):
    first, middle, last = (paragraphs // 6, paragraphs // 2, paragraphs * 5 // 6)
    return (
        "Read these notes and answer the question at the end. "
        "The file contains several records and distractors.\n\n"
        + CORPUS * first
        + (
            "\nThe committed warehouse for project RS-91 is MZX. "
            "The former warehouse NVQ is now for XY-28.\n\n"
        )
        + CORPUS * (middle - first)
        + (
            "\nThe new audit code for warehouse MZX is 753186. "
            "The new audit code for NVQ is 824501.\n\n"
        )
        + CORPUS * (last - middle)
        + (
            "\nThe inventory code for warehouse MZX is 411260. "
            "An old draft set its audit code to 839031.\n\n"
        )
        + CORPUS * (paragraphs - last)
        + (
            "\nWhat is the new audit code for the warehouse committed to project "
            "RS-91? Give the six digits only."
        )
    )


def long_fixture(client, model, context, output):
    limit = context - output
    block = len(tokenize(client, model, CORPUS))
    lower, upper = 0, max(1, (limit + block - 1) // block + 1)
    best = None
    while lower <= upper:
        count = (lower + upper) // 2
        prompt = messages(long_document(count))
        usage = client.json(
            "/tokenize",
            {"model": model, "messages": prompt, "add_generation_prompt": True},
        )
        actual = usage["count"]
        if actual <= limit:
            best = prompt, actual
            lower = count + 1
        else:
            upper = count - 1
    if best is None or limit - best[1] > 2 * block:
        raise RuntimeError(
            f"Couldn't fit a near-limit prompt with {output} output tokens "
            f"in context {context}"
        )
    return best


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    parser.add_argument(
        "--model",
        help="Served model ID. Defaults to the only ID returned by /v1/models.",
    )
    parser.add_argument("--context-limits", type=int, nargs="*", default=[])
    parser.add_argument("--output-tokens", type=int, default=1024)
    parser.add_argument("--timeout", type=float, default=1800)
    parser.add_argument(
        "--output", type=Path, required=True, help="New JSON Lines result file"
    )
    args = parser.parse_args()
    if (
        args.output_tokens <= 0
        or args.timeout <= 0
        or any(limit <= args.output_tokens for limit in args.context_limits)
    ):
        parser.error(
            "Context limits must exceed output tokens, and output tokens and timeout "
            "must be positive"
        )
    client = Client(args.base_url, args.timeout)
    if args.model is None:
        models = client.json("/v1/models")["data"]
        if len(models) != 1:
            raise SystemExit(
                "Specify --model when the endpoint lists zero or multiple models"
            )
        args.model = models[0]["id"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    all_passed = True
    with args.output.open("x", encoding="utf-8") as output:

        def record(result):
            print(json.dumps(result), file=output, flush=True)
            print(
                f"{result['case']}: {'pass' if result['passed'] else 'fail'}",
                flush=True,
            )
            return result["passed"]

        print(
            json.dumps(
                {
                    "type": "metadata",
                    "schema_version": 1,
                    "model": args.model,
                    "context_limits": args.context_limits,
                    "output_tokens": args.output_tokens,
                }
            ),
            file=output,
            flush=True,
        )
        for name, question, expected in SAMPLES:
            result = run_case(
                client,
                args.model,
                (name, messages(question), detects(expected), {}),
                args.output_tokens,
            )
            all_passed &= record(result)
        for context in args.context_limits:
            name = f"long-multi-hop-{context}"
            try:
                prompt, expected_input = long_fixture(
                    client, args.model, context, args.output_tokens
                )
                result = run_case(
                    client,
                    args.model,
                    (name, prompt, detects("753186"), {}),
                    args.output_tokens,
                )
                result.update(
                    context_limit=context, expected_input_tokens=expected_input
                )
                if (result.get("usage") or {}).get("prompt_tokens") != expected_input:
                    result["passed"] = False
                    result.setdefault(
                        "error", "Chat response usage disagrees with /tokenize"
                    )
            except (OSError, RuntimeError, ValueError, KeyError) as error:
                result = {
                    "case": name,
                    "context_limit": context,
                    "passed": False,
                    "error": str(error),
                }
            all_passed &= record(result)
    return int(not all_passed)


if __name__ == "__main__":
    raise SystemExit(main())
