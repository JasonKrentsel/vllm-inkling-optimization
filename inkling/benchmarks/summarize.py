# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

"""Derive a compact CSV from the raw streaming benchmark cases."""

import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

FIELDS = {
    "decode_tok_s": ("aggregate_decode_window_output_tokens_per_s",),
    "per_request_decode_tok_s": ("mean_per_request_decode_tokens_per_s",),
    "wall_input_tok_s": ("input_tokens_per_s",),
    "wall_output_tok_s": ("output_tokens_per_s",),
    "wall_total_tok_s": ("total_tokens_per_s",),
    "requests_s": ("requests_per_s",),
    "wall_s": ("wall_s",),
    "prefill_tok_s": ("prefill_tokens_per_s_sum_of_request_times",),
    "ttft_p50_s": ("ttft_s", "p50"),
    "ttft_p95_s": ("ttft_s", "p95"),
    "itl_p50_s": ("estimated_inter_token_latency_s", "p50"),
    "itl_p95_s": ("estimated_inter_token_latency_s", "p95"),
    "e2e_p95_s": ("end_to_end_s", "p95"),
    "spec_acceptance": ("speculation", "acceptance_rate"),
    "accepted_per_step": ("speculation", "mean_accepted_per_step"),
    "gpu_mib_peak": ("sampled_gpu", "0", "memory.used", "peak"),
    "gpu_watts_peak": ("sampled_gpu", "0", "power.draw", "peak"),
    "gpu_util_mean": ("sampled_gpu", "0", "utilization.gpu", "mean"),
}


def values(summaries, path):
    for summary in summaries:
        item = summary
        for key in path:
            item = item.get(key) if isinstance(item, dict) else None
        if item is not None:
            yield item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    columns = [
        "source",
        "label",
        "case",
        "cache",
        "chat",
        "repeats",
        "completed",
        "attempted",
        "preemptions",
        "overlap_max",
        "decode_min",
        "decode_max",
        *FIELDS,
    ]
    with args.output.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=columns)
        writer.writeheader()
        for path in sorted(args.directory.glob("*.jsonl")):
            with path.open(encoding="utf-8") as raw:
                first = next(raw, None)
                if first is None:
                    continue
                meta = json.loads(first)
                if "run_id" not in meta:
                    continue
                groups = defaultdict(list)
                for line in raw:
                    row = json.loads(line)
                    if row.get("type") == "case":
                        groups[(row["case"], row["cache"])].append(row["summary"])
            for (case, cache), summaries in groups.items():
                decode = list(values(summaries, FIELDS["decode_tok_s"]))
                preemptions = list(values(summaries, ("num_preemptions_total",)))
                row = {
                    "source": path.name,
                    "label": meta["label"],
                    "case": case,
                    "cache": cache,
                    "chat": meta.get("chat", False),
                    "repeats": len(summaries),
                    "completed": sum(values(summaries, ("requests_completed",))),
                    "attempted": sum(values(summaries, ("requests_attempted",))),
                    "preemptions": sum(preemptions) if preemptions else None,
                    "overlap_max": max(
                        values(summaries, ("peak_overlapping_decode_streams",)),
                        default=None,
                    ),
                    "decode_min": min(decode, default=None),
                    "decode_max": max(decode, default=None),
                }
                for column, field in FIELDS.items():
                    measurements = list(values(summaries, field))
                    if measurements:
                        row[column] = round(statistics.median(measurements), 6)
                writer.writerow(row)


if __name__ == "__main__":
    main()
