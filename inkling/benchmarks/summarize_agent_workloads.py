#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project
"""Summarize agent_workloads JSONL, with optional control/candidate/control deltas."""

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

RATE_KEYS = (
    "aggregate_decode_window_output_tokens_per_s",
    "input_tokens_per_s",
    "output_tokens_per_s",
    "total_tokens_per_s",
    "requests_per_s",
)
LATENCY_KEYS = ("generated_ttft_s", "visible_ttft_s", "tool_ttft_s", "itl_s", "e2e_s")


def percentile(values, fraction):
    if not values:
        return None
    if fraction == 0.5:
        return statistics.median(values)
    return sorted(values)[math.ceil(len(values) * fraction) - 1]


def distribution(values):
    return {
        "n": len(values),
        "p50": percentile(values, 0.5),
        "p95": percentile(values, 0.95),
    }


def spread(values):
    clean = [value for value in values if value is not None]
    return {
        "n": len(clean),
        "median": statistics.median(clean) if clean else None,
        "min": min(clean, default=None),
        "max": max(clean, default=None),
    }


def scenario(metadata, case):
    settings = {
        key: metadata.get(key)
        for key in (
            "model",
            "reported_max_model_len",
            "output_tokens",
            "seed",
            "temperature",
            "top_p",
            "reasoning_effort",
        )
    }
    workload = case.partition("-c")[0]
    if workload in ("document", "mixed"):
        settings["document_context"] = metadata.get("document_context")
    if workload == "mixed":
        for field in ("mixed_agents", "burst_delays"):
            settings[field] = metadata.get(field)
    return case, json.dumps(settings, sort_keys=True, separators=(",", ":"))


def raw_groups(records):
    groups = defaultdict(list)
    groups["all"] = records
    for record in records:
        workload = record["workload"]
        groups[workload].append(record)
        if workload == "coding":
            groups[f"coding/{record['turn']}"].append(record)
        if workload == "short":
            groups[f"short@{record['session_arrival_s']:g}s"].append(record)
    return groups


def latency_samples(records):
    samples = {key: [] for key in LATENCY_KEYS}
    for record in records:
        start = record["start_s"]
        events = record["events"]
        samples["generated_ttft_s"].append(events[0][0] - start)
        samples["e2e_s"].append(record["end_s"] - start)
        for kind in ("visible", "tool"):
            if (first := record.get(f"first_{kind}_s")) is not None:
                samples[f"{kind}_ttft_s"].append(first - start)
        for (prior, _), (current, count) in zip(events, events[1:]):
            samples["itl_s"].extend([(current - prior) / count] * count)
    return samples


def rates_for(group, complete):
    if not complete:
        return dict.fromkeys(RATE_KEYS)
    wall = max(record["end_s"] for record in group) - min(
        record["start_s"] for record in group
    )
    first = min(record["events"][0][0] for record in complete)
    last = max(record["events"][-1][0] for record in complete)
    input_tokens = sum(record["usage"]["prompt_tokens"] for record in complete)
    output_tokens = sum(record["usage"]["completion_tokens"] for record in complete)
    first_tokens = sum(record["events"][0][1] for record in complete)
    return {
        RATE_KEYS[0]: (output_tokens - first_tokens) / (last - first)
        if last > first
        else None,
        RATE_KEYS[1]: input_tokens / wall if wall else None,
        RATE_KEYS[2]: output_tokens / wall if wall else None,
        RATE_KEYS[3]: (input_tokens + output_tokens) / wall if wall else None,
        RATE_KEYS[4]: len(complete) / wall if wall else None,
    }


def repeat_row(records, row, source, cohort):
    complete = [record for record in records if "error" not in record]
    samples = latency_samples(complete)
    overall = cohort == "all"
    engine = row["summary"] if overall else {}
    stored = engine if overall else row["cohorts"].get(cohort, {})
    rates = rates_for(records, complete)
    return {
        "run_id": source["run_id"],
        "repeat": row["repeat"],
        "file": source["file"],
        "expected_repeats": source["expected_repeats"],
        "attempted": len(records),
        "planned": engine.get("requests_planned"),
        "completed": len(complete),
        "valid": sum(bool(r["valid"]) for r in complete),
        "capped": sum(r.get("finish_reason") == "length" for r in complete),
        "preemptions": engine.get("num_preemptions_total"),
        "sampled_waiting_peak": engine.get("peak_sampled_num_requests_waiting"),
        "sampled_running_peak": engine.get("peak_sampled_num_requests_running"),
        "decode_overlap_peak": stored.get("peak_overlapping_decode_streams"),
        "engine_queue": engine.get("engine_queue"),
        "rates": {key: stored.get(key, value) for key, value in rates.items()},
        "latencies": {key: distribution(values) for key, values in samples.items()},
    }, samples


def read_file(path):
    with path.open(encoding="utf-8-sig") as handle:
        lines = handle.readlines()
    warnings = []
    rows = []
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as error:
            if number == len(lines) and not line.endswith("\n"):
                warnings.append(f"{path}:{number}: incomplete trailing result omitted")
                break
            raise ValueError(f"{path}:{number}: {error.msg}") from error
    if not rows or rows[0].get("type") != "metadata" or "workloads" not in rows[0]:
        return None, [], [*warnings, f"Skipped non-agent-workload file {path}"]
    return rows[0], rows[1:], warnings


def build_report(paths):
    all_repeats = defaultdict(list)
    pooled = defaultdict(lambda: defaultdict(list))
    sources, warnings, seen = [], [], set()
    for path in paths:
        metadata, rows, problems = read_file(path)
        warnings.extend(problems)
        if metadata is None:
            continue
        source = {
            "file": str(path),
            "label": metadata["label"],
            "run_id": metadata["run_id"],
            "expected_repeats": metadata["repeat"],
            "server_provenance": metadata.get("server_provenance"),
        }
        sources.append(source)
        for row in rows:
            if row.get("type") != "case":
                continue
            case, settings = scenario(metadata, row["case"])
            dedupe = (source["label"], source["run_id"], case, settings, row["repeat"])
            if dedupe in seen:
                raise ValueError(f"Duplicate report stage/repeat {dedupe} in {path}")
            seen.add(dedupe)
            for cohort, records in raw_groups(row["requests"]).items():
                if cohort not in row["cohorts"] and cohort.startswith("short@"):
                    continue
                key = source["label"], case, settings, cohort
                observed, samples = repeat_row(records, row, source, cohort)
                all_repeats[key].append(observed)
                for metric, values in samples.items():
                    pooled[key][metric].extend(values)

    results = []
    for key, repeats in sorted(all_repeats.items()):
        label, case, settings, cohort = key
        counts = {
            field: sum(r[field] for r in repeats)
            for field in (
                "attempted",
                "completed",
                "valid",
                "capped",
            )
        }
        sources_seen = {(r["file"], r["expected_repeats"]) for r in repeats}
        expected = sum(count for _, count in sources_seen)
        counts["planned"] = (
            sum(r["planned"] for r in repeats)
            if cohort == "all" and all(r["planned"] is not None for r in repeats)
            else None
        )
        preempts = [r["preemptions"] for r in repeats if r["preemptions"] is not None]
        results.append(
            {
                "label": label,
                "case": case,
                "settings": json.loads(settings),
                "cohort": cohort,
                "repeats_observed": len(repeats),
                "repeats_expected": expected,
                "counts": counts,
                "rates": {
                    metric: spread([r["rates"][metric] for r in repeats])
                    for metric in RATE_KEYS
                },
                "latencies": {
                    metric: {
                        "pooled": distribution(pooled[key][metric]),
                        "repeat_p50": spread(
                            [r["latencies"][metric]["p50"] for r in repeats]
                        ),
                        "repeat_p95": spread(
                            [r["latencies"][metric]["p95"] for r in repeats]
                        ),
                    }
                    for metric in LATENCY_KEYS
                },
                "preemptions_total": sum(preempts) if preempts else None,
                "preemptions_measured_repeats": len(preempts),
                "sampled_waiting_peak": spread(
                    [r["sampled_waiting_peak"] for r in repeats]
                ),
                "sampled_running_peak": spread(
                    [r["sampled_running_peak"] for r in repeats]
                ),
                "decode_overlap_peak": spread(
                    [r["decode_overlap_peak"] for r in repeats]
                ),
                "per_repeat": repeats,
            }
        )
    if not sources:
        raise ValueError("No agent_workloads JSONL metadata found")
    return {
        "schema_version": 1,
        "sources": sources,
        "warnings": warnings,
        "results": results,
    }


def percent_delta(candidate, control):
    return (
        100 * (candidate / control - 1) if candidate is not None and control else None
    )


def compare(report, labels):
    matched = defaultdict(dict)
    for row in report["results"]:
        if row["label"] in labels:
            key = (
                row["case"],
                json.dumps(row["settings"], sort_keys=True),
                row["cohort"],
            )
            matched[key][row["label"]] = row
    comparisons = []
    for (case, settings, cohort), by_stage in sorted(matched.items()):
        stages = [by_stage.get(label) for label in labels]
        complete = all(
            row
            and row["repeats_observed"] == row["repeats_expected"]
            and row["counts"]["completed"]
            == (row["counts"]["planned"] or row["counts"]["attempted"])
            for row in stages
        )
        result = {
            "case": case,
            "settings": json.loads(settings),
            "cohort": cohort,
            "complete": complete,
            "metrics": {},
        }
        for metric, values in {
            "decode_tok_s": [
                r["rates"][RATE_KEYS[0]]["median"] if r else None for r in stages
            ],
            "wall_output_tok_s": [
                r["rates"][RATE_KEYS[2]]["median"] if r else None for r in stages
            ],
            "visible_p95_s": [
                r["latencies"]["visible_ttft_s"]["repeat_p95"]["median"] if r else None
                for r in stages
            ],
            "itl_p95_s": [
                r["latencies"]["itl_s"]["repeat_p95"]["median"] if r else None
                for r in stages
            ],
            "e2e_p95_s": [
                r["latencies"]["e2e_s"]["repeat_p95"]["median"] if r else None
                for r in stages
            ],
        }.items():
            before, candidate, after = values
            control = (
                statistics.mean((before, after))
                if None not in (before, after)
                else None
            )
            result["metrics"][metric] = {
                "before": before,
                "candidate": candidate,
                "after": after,
                "candidate_vs_mean_controls_pct": percent_delta(candidate, control)
                if complete
                else None,
                "control_drift_pct": percent_delta(after, before) if complete else None,
            }
        comparisons.append(result)
    return {"labels": labels, "matches": comparisons}


def fmt(value, decimals=2):
    return f"{value:,.{decimals}f}" if value is not None else "—"


def fmt_ms(value):
    return fmt(value * 1000 if value is not None else None, 1)


def row_name(case, settings):
    if settings.get("document_context"):
        return f"{case} ({settings['document_context']:,} context)"
    return case


def table_row(cells):
    return "| " + " | ".join(cell.replace("|", "\\|") for cell in cells) + " |"


def latency_ms(row, metric, p="p95"):
    return fmt_ms(row["latencies"][metric][f"repeat_{p}"]["median"])


def markdown(report):
    lines = [
        "# Agent workload results",
        "",
        (
            "Latency columns use the median of per-repeat quantiles. Pooled visible "
            "p95 lists its raw request count. Wall rates use each cohort's own time "
            "window. ITL is estimated from streamed token chunks."
        ),
        "",
    ]
    columns = (
        "Stage",
        "Scenario",
        "Cohort",
        "Reps",
        "Complete/attempted",
        "Valid",
        "Cap",
        "Preempts",
        "Peak wait",
        "Decode tok/s",
        "Wall in/out tok/s",
        "Generated p95 ms",
        "Visible p50/p95 ms",
        "Pooled visible p95 ms (n)",
        "ITL p95 ms",
        "E2E p95 ms",
    )
    lines.extend([table_row(columns), table_row(["---"] * 3 + ["---:"] * 13)])
    for row in report["results"]:
        counts = row["counts"]
        visible = row["latencies"]["visible_ttft_s"]["pooled"]
        rates = row["rates"]
        cells = [
            row["label"],
            row_name(row["case"], row["settings"]),
            row["cohort"],
            f"{row['repeats_observed']}/{row['repeats_expected']}",
            f"{counts['completed']}/{counts['attempted']}",
            str(counts["valid"]),
            str(counts["capped"]),
            fmt(row["preemptions_total"], 0),
            fmt(row["sampled_waiting_peak"]["max"], 0),
            fmt(rates[RATE_KEYS[0]]["median"]),
            f"{fmt(rates[RATE_KEYS[1]]['median'])}/{fmt(rates[RATE_KEYS[2]]['median'])}",
            latency_ms(row, "generated_ttft_s"),
            (
                f"{latency_ms(row, 'visible_ttft_s', 'p50')}/"
                f"{latency_ms(row, 'visible_ttft_s')}"
            ),
            f"{fmt_ms(visible['p95'])} ({visible['n']})",
            latency_ms(row, "itl_s"),
            latency_ms(row, "e2e_s"),
        ]
        lines.append(table_row(cells))
    if comparison := report.get("comparison"):
        lines.extend(
            [
                "",
                "## Control / candidate / control",
                "",
                " → ".join(comparison["labels"]),
                "",
                (
                    "Signed changes compare the candidate median to the mean of the "
                    "two control medians. Drift is the second control versus the first."
                ),
                "",
            ]
        )
        columns = (
            "Scenario",
            "Cohort",
            "Stage status",
            "Decode change %",
            "Wall output change %",
            "Visible p95 change %",
            "ITL p95 change %",
            "E2E p95 change %",
            "Decode drift %",
        )
        lines.extend([table_row(columns), table_row(["---"] * 3 + ["---:"] * 6)])
        for row in comparison["matches"]:
            metrics = row["metrics"]
            cells = [
                row_name(row["case"], row["settings"]),
                row["cohort"],
                "complete" if row["complete"] else "incomplete",
                *(
                    fmt(metric["candidate_vs_mean_controls_pct"])
                    for metric in metrics.values()
                ),
                fmt(metrics["decode_tok_s"]["control_drift_pct"]),
            ]
            lines.append(table_row(cells))
    if report["warnings"]:
        lines.extend(
            ["", "## Input notes", "", *(f"- {note}" for note in report["warnings"])]
        )
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "inputs", nargs="+", type=Path, help="JSONL files or result directories"
    )
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--compare", nargs=3, metavar=("BEFORE", "CANDIDATE", "AFTER"))
    parser.add_argument("--case", action="append", help="Show only a named case")
    parser.add_argument("--cohort", action="append", help="Show only a named cohort")
    parser.add_argument("--output", type=Path, help="Write a new report file")
    args = parser.parse_args()
    paths = sorted(
        {
            file.resolve()
            for path in args.inputs
            for file in (path.rglob("*.jsonl") if path.is_dir() else [path])
        }
    )
    try:
        if args.compare and len(set(args.compare)) != 3:
            raise ValueError("Comparison needs three distinct stage labels")
        report = build_report(paths)
        report["results"] = [
            row
            for row in report["results"]
            if (not args.case or row["case"] in args.case)
            and (not args.cohort or row["cohort"] in args.cohort)
        ]
        if args.compare:
            report["comparison"] = compare(report, args.compare)
        output = (
            json.dumps(report, indent=2, allow_nan=False) + "\n"
            if args.format == "json"
            else markdown(report)
        )
        if args.output:
            with args.output.open("x", encoding="utf-8") as handle:
                handle.write(output)
        else:
            print(output, end="")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
