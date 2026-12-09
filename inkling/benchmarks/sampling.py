#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

"""Screen for changes in early sampled-token distributions on a fixed prompt."""

import argparse
import json
import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from run_benchmarks import Client, counter_changes, speculative_metrics

PROMPT = "Some common synonyms for the word ‘small’ are"
OUTPUT_TOKENS = 12


def collect(client, model, samples, concurrency, seed_offset):
    configuration = {
        "model": model,
        "prompt": PROMPT,
        "max_tokens": OUTPUT_TOKENS,
        "temperature": 0.9,
        "top_p": 0.95,
        "return_token_ids": True,
        "ignore_eos": True,
    }

    def sample(seed):
        choice = client.json("/v1/completions", {**configuration, "seed": seed})[
            "choices"
        ][0]
        tokens = choice["token_ids"]
        if len(tokens) != OUTPUT_TOKENS:
            raise ValueError(f"Expected {OUTPUT_TOKENS} sampled tokens at seed {seed}")
        return tokens

    for seed in range(seed_offset - 3, seed_offset):
        sample(seed)
    before = client.metrics()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        tokens = list(pool.map(sample, range(seed_offset, seed_offset + samples)))
    return {
        "configuration": configuration,
        "seed_offset": seed_offset,
        "samples": tokens,
        "speculation": speculative_metrics(counter_changes(before, client.metrics())),
    }


def compare(reference, candidate):
    if reference["configuration"] != candidate["configuration"]:
        raise ValueError("Both samples must use the same generation configuration")
    end_reference = reference["seed_offset"] + len(reference["samples"])
    end_candidate = candidate["seed_offset"] + len(candidate["samples"])
    if (
        reference["seed_offset"] < end_candidate
        and candidate["seed_offset"] < end_reference
    ):
        raise ValueError("Use disjoint seed ranges for the permutation test")
    rng = random.Random(12190)
    report = []
    for position, (a, b) in enumerate(
        zip(
            zip(*reference["samples"], strict=True),
            zip(*candidate["samples"], strict=True),
            strict=True,
        ),
        start=1,
    ):
        # Exclude the first token. The target can produce it before drafting.
        if position == 1:
            continue
        pooled = list(a + b)

        def variation(first, second):
            x, y = Counter(first), Counter(second)
            return (
                sum(
                    abs(x[t] / len(first) - y[t] / len(second))
                    for t in x.keys() | y.keys()
                )
                / 2
            )

        observed = variation(a, b)
        exceedances = 0
        for _ in range(999):
            rng.shuffle(pooled)
            if variation(pooled[: len(a)], pooled[len(a) :]) >= observed - 1e-12:
                exceedances += 1
        report.append(
            {
                "generated_position": position,
                "total_variation": observed,
                "permutation_p": (exceedances + 1) / 1000,
            }
        )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    parser.add_argument("--samples", type=int, default=256)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--seed-offset", type=int, default=100)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if min(args.samples, args.concurrency) <= 0 or args.seed_offset < 3:
        parser.error("Use positive samples and concurrency, with seed offset >= 3")
    client = Client(args.base_url, 300)
    model = client.json("/v1/models")["data"][0]["id"]
    result = collect(client, model, args.samples, args.concurrency, args.seed_offset)
    if args.reference:
        result["comparison"] = compare(
            json.loads(args.reference.read_text(encoding="utf-8")), result
        )
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
        print(file=output)


if __name__ == "__main__":
    main()
