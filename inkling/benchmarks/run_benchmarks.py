#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

"""Run reproducible vLLM streaming comparisons without client dependencies."""

import argparse
import concurrent.futures
import itertools
import json
import math
import os
import re
import statistics
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

CORPUS = (
    "A transit agency reviewed service reliability after changing its bus schedules. "
    "Morning riders reported shorter wait times, while evening riders reported "
    "more missed transfers. "
    "The agency also replaced two traffic signals and changed a route in the same "
    "month. "
    "Researchers should compare equivalent travel periods and record weather, "
    "road work, "
    "vehicle capacity, and traffic delays before drawing conclusions.\n"
    "An engineering team investigated intermittent request failures in a storage "
    "service. "
    "The service supports conditional updates, and the client retries on transport "
    "failure. "
    "A retry after a lost acknowledgement can repeat a completed operation. "
    "The team needs to capture IDs at both ends, then simulate requests failing "
    "before and after commit.\n"
    "The product group disagreed about whether to ship a new default. "
    "The experiment improved median completion time, but participants with older "
    "equipment completed fewer tasks. The report should identify competing "
    "explanations, useful follow-up experiments, and decision criteria that would "
    "still apply when equipment changes.\n"
)
TASKS = {
    "analysis": (
        "\nWrite a detailed evidence-based analysis of the notes. "
        "Separate conclusions, uncertainties, and follow-up experiments.\n"
    ),
    "coding": (
        "\nWrite Python code and tests for the storage service retry problem. "
        "Address lost acknowledgements and concurrent requests.\n"
    ),
    "reasoning": (
        "\nDevelop three testable explanations for the transit results. "
        "For each, predict a result that would distinguish it from the others.\n"
    ),
}
CHAT_TASKS = (
    (
        "\n\nSummarize the transit findings and their main uncertainty in three short "
        "paragraphs, at most 180 words total."
    ),
    (
        "\n\nWrite one Python function, `should_retry`, that checks whether a storage "
        "retry is safe after a lost acknowledgement. Include two assertions and "
        "stay within 25 lines."
    ),
    (
        "\n\nGive three plausible explanations for the reported transit results. For "
        "each explanation, give one test that distinguishes it. Use six sentences."
    ),
)
MIXED = {
    "256k-plus-short": [(262144, 0)] + [(4096, 0)] * 8,
    "128k-plus-32k": [(131072, 0)] * 2 + [(32768, 0)] * 4,
    "512k-plus-short": [(524288, 0)] + [(4096, 0)] * 4,
    "agents-8": [(length, 0) for length in (16384, 65536, 32768, 4096) * 2],
    "agents-16": [(length, 0) for length in (16384, 65536, 32768, 4096) * 4],
    "decode-burst": [(131072, 0), (65536, 0)] + [(4096, 5)] * 8 + [(4096, 10)] * 8,
}
METRIC = re.compile(r"^(vllm:[a-zA-Z0-9_:]+)(\{[^}]*\})?\s+([^\s]+)")
TELEMETRY_NAMES = (
    "gpu_cache_usage",
    "kv_cache_usage",
    "num_requests_running",
    "num_requests_waiting",
)


class Client:
    def __init__(self, base_url, timeout):
        self.root = base_url.rstrip("/").removesuffix("/v1")
        self.timeout = timeout
        self.headers = {"Content-Type": "application/json"}
        if api_key := os.environ.get("INKLING_API_KEY") or os.environ.get(
            "OPENAI_API_KEY"
        ):
            self.headers["Authorization"] = f"Bearer {api_key}"

    def open(self, route, payload=None):
        body = (
            json.dumps(payload, separators=(",", ":")).encode()
            if payload is not None
            else None
        )
        request = urllib.request.Request(
            self.root + route, data=body, headers=self.headers
        )
        try:
            return urllib.request.urlopen(request, timeout=self.timeout)
        except urllib.error.HTTPError as error:
            detail = error.read(2048).decode(errors="replace")
            raise RuntimeError(f"HTTP {error.code} from {route}: {detail}") from error

    def json(self, route, payload=None):
        with self.open(route, payload) as response:
            return json.load(response)

    def stream(self, route, payload):
        with self.open(route, payload) as response:
            for line in response:
                if line.startswith(b"data:"):
                    data = line[5:].strip()
                    if data == b"[DONE]":
                        return
                    chunk = json.loads(data)
                    if "error" in chunk:
                        raise RuntimeError(str(chunk["error"]))
                    yield chunk
        raise RuntimeError("Stream closed before the [DONE] event")

    def metrics(self):
        with self.open("/metrics") as response:
            lines = response.read().decode().splitlines()
        result = {}
        for line in lines:
            if match := METRIC.match(line):
                name, labels, value = match.groups()
                number = float(value)
                if math.isfinite(number):
                    result[name + (labels or "")] = number
        return result


def counter_changes(before, after):
    return {
        key: value - before.get(key, 0)
        for key, value in after.items()
        if key.partition("{")[0].endswith(("_total", "_sum", "_count"))
    }


def counter_value(counters, name):
    values = [
        value
        for key, value in counters.items()
        if key.partition("{")[0] == f"vllm:{name}"
    ]
    return sum(values) if values else None


def speculative_metrics(counters):
    drafts = counter_value(counters, "spec_decode_num_drafts_total")
    proposed = counter_value(counters, "spec_decode_num_draft_tokens_total")
    accepted = counter_value(counters, "spec_decode_num_accepted_tokens_total")
    positions = {}
    accepted_by_position = "vllm:spec_decode_num_accepted_tokens_per_pos_total"
    for key, value in counters.items():
        if key.partition("{")[0] == accepted_by_position and (
            position := re.search(r'\bposition="(\d+)"', key)
        ):
            number = int(position.group(1))
            positions[number] = positions.get(number, 0) + value
    return {
        "draft_steps": drafts,
        "draft_tokens": proposed,
        "accepted_tokens": accepted,
        "acceptance_rate": accepted / proposed
        if accepted is not None and proposed
        else None,
        "mean_accepted_per_step": accepted / drafts
        if accepted is not None and drafts
        else None,
        "accepted_fraction_of_steps_at_position": {
            index: count / drafts for index, count in positions.items()
        }
        if drafts
        else {},
    }


def tokenize(client, model, prompt):
    return client.json(
        "/tokenize", {"model": model, "prompt": prompt, "add_special_tokens": False}
    )["tokens"]


def exact_prompt(prefix, suffix, length):
    content_length = length - len(suffix)
    if content_length < 1 or not prefix:
        raise ValueError("Prompt is too short for task text, or prefix is empty")
    return list(itertools.islice(itertools.cycle(prefix), content_length)) + suffix


def stream_result(client, route, payload, origin, expected_input=None):
    started = time.perf_counter()
    result = {
        "start_s": started - origin,
        "events": [],
        "usage": None,
        "finish_reason": None,
    }
    try:
        for chunk in client.stream(route, payload):
            if chunk.get("usage"):
                result["usage"] = chunk["usage"]
            for choice in chunk.get("choices", []):
                token_ids = choice.get("token_ids") or []
                if token_ids:
                    result["events"].append(
                        [time.perf_counter() - origin, len(token_ids)]
                    )
                if choice.get("finish_reason"):
                    result["finish_reason"] = choice["finish_reason"]
        usage = result["usage"]
        if not usage or not result["finish_reason"] or not result["events"]:
            raise RuntimeError("Missing usage, finish reason, or streamed token IDs")
        if expected_input is not None and usage["prompt_tokens"] != expected_input:
            raise RuntimeError(
                f"Expected {expected_input} prompt tokens, got {usage['prompt_tokens']}"
            )
        if sum(count for _, count in result["events"]) != usage["completion_tokens"]:
            raise RuntimeError("Streamed token count disagrees with final usage")
        if (
            payload.get("ignore_eos")
            and usage["completion_tokens"] != payload["max_tokens"]
        ):
            raise RuntimeError(
                "Fixed-length request ended before its requested output budget"
            )
    except (OSError, RuntimeError, ValueError, KeyError) as error:
        result["error"] = str(error)
    result["end_s"] = time.perf_counter() - origin
    return result


def nvidia_query(fields):
    completed = subprocess.run(
        [
            "nvidia-smi",
            f"--query-gpu={','.join(fields)}",
            "--format=csv,noheader,nounits",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=5,
    )
    return [
        dict(zip(fields, (field.strip() for field in row.split(",")), strict=True))
        for row in completed.stdout.splitlines()
        if row.strip()
    ]


def collect_telemetry(client, interval, origin, stop, samples, errors, gpu):
    fields = (
        "index",
        "memory.used",
        "utilization.gpu",
        "power.draw",
        "clocks.sm",
        "clocks.mem",
    )
    sample_gpu = gpu
    while not stop.is_set():
        sample = {"time_s": time.perf_counter() - origin}
        try:
            sample["metrics"] = {
                key: value
                for key, value in client.metrics().items()
                if any(name in key for name in TELEMETRY_NAMES)
            }
        except (OSError, RuntimeError, ValueError) as error:
            errors.add(f"Metrics: {error}")
        if sample_gpu:
            try:
                sample["gpus"] = nvidia_query(fields)
            except (OSError, subprocess.SubprocessError, ValueError) as error:
                errors.add(f"GPU telemetry: {error}")
                sample_gpu = False
        samples.append(sample)
        stop.wait(interval)


def percentiles(values):
    if not values:
        return {"p50": None, "p95": None}
    ordered = sorted(values)
    return {
        "p50": statistics.median(ordered),
        "p95": ordered[math.ceil(0.95 * len(ordered)) - 1],
    }


def summarize(records):
    complete = [record for record in records if "error" not in record]
    if not complete:
        return {"requests_completed": 0, "requests_attempted": len(records)}
    wall = max(record["end_s"] for record in records) - min(
        record["start_s"] for record in records
    )
    input_tokens = sum(record["usage"]["prompt_tokens"] for record in complete)
    output_tokens = sum(record["usage"]["completion_tokens"] for record in complete)
    ttft = []
    gaps = []
    normalized_gaps = []
    per_request_decode = []
    boundaries = []
    first_tokens = 0
    chunked = 0
    for record in complete:
        events = record["events"]
        first, first_count = events[0]
        last = events[-1][0]
        first_tokens += first_count
        ttft.append(first - record["start_s"])
        chunked += sum(count > 1 for _, count in events)
        for (prior, _), (current, count) in itertools.pairwise(events):
            gaps.append(current - prior)
            normalized_gaps.extend([(current - prior) / count] * count)
        if last > first:
            per_request_decode.append(
                (record["usage"]["completion_tokens"] - first_count) / (last - first)
            )
            boundaries.extend(((first, 1), (last, -1)))
    active = peak = 0
    for _, delta in sorted(boundaries):
        active += delta
        peak = max(peak, active)
    decode_window = max(record["events"][-1][0] for record in complete) - min(
        record["events"][0][0] for record in complete
    )
    return {
        "requests_completed": len(complete),
        "requests_attempted": len(records),
        "wall_s": wall,
        "requests_per_s": len(complete) / wall,
        "input_tokens_per_s": input_tokens / wall,
        "output_tokens_per_s": output_tokens / wall,
        "total_tokens_per_s": (input_tokens + output_tokens) / wall,
        "aggregate_decode_window_output_tokens_per_s": (output_tokens - first_tokens)
        / decode_window
        if decode_window
        else None,
        "mean_per_request_decode_tokens_per_s": statistics.mean(per_request_decode)
        if per_request_decode
        else None,
        "ttft_s": percentiles(ttft),
        "stream_event_gap_s": percentiles(gaps),
        "estimated_inter_token_latency_s": percentiles(normalized_gaps),
        "multi_token_events": chunked,
        "end_to_end_s": percentiles(
            [record["end_s"] - record["start_s"] for record in complete]
        ),
        "peak_overlapping_decode_streams": peak,
    }


def summarize_gpu(samples):
    by_device = {}
    for sample in samples:
        for gpu in sample.get("gpus", []):
            by_device.setdefault(gpu["index"], []).append(gpu)
    summary = {}
    for device, rows in by_device.items():
        measurements = {}
        for field in (
            "memory.used",
            "utilization.gpu",
            "power.draw",
            "clocks.sm",
            "clocks.mem",
        ):
            values = []
            for row in rows:
                try:
                    values.append(float(row[field]))
                except ValueError:
                    continue
            if values:
                measurements[field] = {
                    "peak": max(values),
                    "mean": statistics.mean(values),
                }
        summary[device] = measurements
    return summary


def fixed_request(model, prompt, output_tokens, temperature, top_p, seed, cache_salt):
    return {
        "model": model,
        "prompt": prompt,
        "max_tokens": output_tokens,
        "min_tokens": output_tokens,
        "ignore_eos": True,
        "temperature": temperature,
        "top_p": top_p,
        "seed": seed,
        "add_special_tokens": False,
        "stream": True,
        "stream_options": {"include_usage": True},
        "return_token_ids": True,
        "cache_salt": cache_salt,
    }


def chat_request(payload, length, index, style, reasoning_effort):
    request = payload.copy()
    for field in ("prompt", "min_tokens", "add_special_tokens", "ignore_eos"):
        request.pop(field)
    tasks = CHAT_TASKS if style == "bounded" else tuple(TASKS.values())
    task = tasks[index % len(tasks)]
    document = (CORPUS * (1 + length * 4 // len(CORPUS)))[: length * 4]
    request["messages"] = [
        {"role": "system", "content": "Answer the user's request in clear prose."},
        {"role": "user", "content": document + task},
    ]
    if reasoning_effort is not None:
        request["reasoning_effort"] = reasoning_effort
    return request


def run_case(client, args, case, repeat, schedule, corpus, suffixes):
    route = "/v1/chat/completions" if args.chat else "/v1/completions"
    payloads = []
    for index, (length, delay) in enumerate(schedule):
        actual_length = (
            length - args.output_tokens if args.length_includes_output else length
        )
        salt = f"{args.run_id}:{case}:{repeat}:{index}"
        suffix = suffixes[index % len(suffixes)]
        prompt = exact_prompt(corpus, suffix, actual_length)
        payload = fixed_request(
            args.model,
            prompt,
            args.output_tokens,
            args.temperature,
            args.top_p,
            args.seed + index,
            salt,
        )
        if args.chat:
            payload = chat_request(
                payload, actual_length, index, args.chat_style, args.reasoning_effort
            )
            actual_length = None
        payloads.append((payload, actual_length, delay))
        if args.cache == "cached":
            priming_payload = {**payload, "max_tokens": 1, "min_tokens": 1}
            priming = stream_result(
                client,
                route,
                priming_payload,
                time.perf_counter(),
                actual_length,
            )
            if "error" in priming:
                raise RuntimeError(f"Prefix priming failed: {priming['error']}")
    before = client.metrics()
    start_gate = threading.Event()
    stop = threading.Event()
    samples = []
    errors = set()
    origin = time.perf_counter()

    def run_request(payload, length, delay):
        start_gate.wait()
        time.sleep(max(0, origin + delay - time.perf_counter()))
        record = stream_result(client, route, payload, origin, length)
        record.update(
            input_tokens_requested=length,
            output_tokens_requested=args.output_tokens,
            arrival_s=delay,
        )
        return record

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(payloads)) as pool:
        pending = [pool.submit(run_request, *payload) for payload in payloads]
        origin = time.perf_counter()
        observer = threading.Thread(
            target=collect_telemetry,
            args=(
                client,
                args.sample_interval,
                origin,
                stop,
                samples,
                errors,
                args.local_gpu_telemetry,
            ),
            daemon=True,
        )
        observer.start()
        start_gate.set()
        try:
            records = [future.result() for future in pending]
        finally:
            stop.set()
            observer.join()
    counter_deltas = counter_changes(before, client.metrics())
    summary = summarize(records)
    for name in (
        "num_preemptions_total",
        "prefix_cache_hits_total",
        "external_prefix_cache_hits_total",
        "request_prefill_time_seconds_sum",
        "request_prefill_kv_computed_tokens_sum",
    ):
        summary[name] = counter_value(counter_deltas, name)
    prefill_seconds = summary["request_prefill_time_seconds_sum"]
    prefill_tokens = summary["request_prefill_kv_computed_tokens_sum"]
    summary["prefill_tokens_per_s_sum_of_request_times"] = (
        prefill_tokens / prefill_seconds
        if prefill_tokens is not None and prefill_seconds
        else None
    )
    summary["speculation"] = speculative_metrics(counter_deltas)
    summary["sampled_gpu"] = summarize_gpu(samples)
    return {
        "case": case,
        "repeat": repeat,
        "cache": args.cache,
        "requests": records,
        "summary": summary,
        "counter_deltas": counter_deltas,
        "telemetry_samples": samples,
        "telemetry_errors": sorted(errors),
    }


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    parser.add_argument(
        "--model",
        help="Served model ID. Defaults to the only ID returned by /v1/models.",
    )
    parser.add_argument("--label", required=True, help="Deployment configuration label")
    parser.add_argument(
        "--run-id",
        required=True,
        help="Unique ID for this benchmark invocation and its cache salts",
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="New JSON Lines result file"
    )
    parser.add_argument(
        "--prompt-lengths", type=int, nargs="+", default=[1024, 4096, 16384]
    )
    parser.add_argument("--concurrency", type=int, nargs="+", default=[1, 4, 8])
    parser.add_argument(
        "--mixed",
        choices=tuple(MIXED),
        nargs="*",
        help="Run only the selected mixed workloads",
    )
    parser.add_argument(
        "--length-includes-output",
        action="store_true",
        help="Subtract generation headroom from context length",
    )
    parser.add_argument(
        "--chat",
        action="store_true",
        help="Use chat prompts of approximate size and honor natural stop tokens",
    )
    parser.add_argument(
        "--chat-style", choices=("bounded", "detailed"), default="bounded"
    )
    parser.add_argument("--reasoning-effort", choices=("low", "medium", "high"))
    parser.add_argument("--output-tokens", type=int, default=512)
    parser.add_argument("--cache", choices=("uncached", "cached"), default="uncached")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--warmup", type=int, default=2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument("--timeout", type=float, default=1800)
    parser.add_argument("--sample-interval", type=float, default=1)
    parser.add_argument(
        "--local-gpu-telemetry",
        action="store_true",
        help="Sample nvidia-smi on the server's GPU host",
    )
    args = parser.parse_args()
    if args.chat and (args.mixed is not None or args.length_includes_output):
        parser.error("--chat uses approximate prompt lengths without mixed schedules")
    if args.reasoning_effort is not None and not args.chat:
        parser.error("--reasoning-effort requires --chat")
    if (
        min(
            args.output_tokens,
            args.repeat,
            args.sample_interval,
            args.timeout,
            *args.concurrency,
            *args.prompt_lengths,
        )
        <= 0
        or args.warmup < 0
    ):
        parser.error(
            "Lengths, concurrency, timeouts, and repeats must be positive. "
            "Warmup may be zero."
        )
    return args


def main():
    args = parse_args()
    client = Client(args.base_url, args.timeout)
    if not args.model:
        models = client.json("/v1/models")["data"]
        if len(models) != 1:
            raise SystemExit(
                "Specify --model when the endpoint lists zero or multiple models"
            )
        args.model = models[0]["id"]
    corpus = tokenize(client, args.model, CORPUS)
    suffixes = [tokenize(client, args.model, task) for task in TASKS.values()]
    metadata = {
        key: str(value) if isinstance(value, Path) else value
        for key, value in vars(args).items()
    }
    if args.local_gpu_telemetry:
        try:
            metadata["gpus"] = nvidia_query(
                (
                    "name",
                    "memory.total",
                    "power.limit",
                    "driver_version",
                    "pcie.link.gen.max",
                    "pcie.link.width.max",
                    "clocks.max.sm",
                )
            )
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            metadata["gpu_inventory_error"] = str(error)
    phases = (
        [(name, MIXED[name]) for name in (args.mixed or MIXED)]
        if args.mixed is not None
        else [
            (f"{length}x{concurrency}", [(length, 0)] * concurrency)
            for length, concurrency in itertools.product(
                args.prompt_lengths, args.concurrency
            )
        ]
    )
    failed = False
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        print(
            json.dumps({"schema_version": 1, "type": "metadata", **metadata}),
            file=output,
            flush=True,
        )
        for index in range(args.warmup):
            prompt = exact_prompt(corpus, suffixes[0], 1024)
            payload = fixed_request(
                args.model,
                prompt,
                32,
                args.temperature,
                args.top_p,
                args.seed,
                f"{args.run_id}:warmup:{index}",
            )
            route = "/v1/completions"
            expected_input = len(prompt)
            if args.chat:
                payload = chat_request(
                    payload, 1024, index, args.chat_style, args.reasoning_effort
                )
                route = "/v1/chat/completions"
                expected_input = None
            result = stream_result(
                client, route, payload, time.perf_counter(), expected_input
            )
            if "error" in result:
                raise SystemExit(f"Warmup failed: {result['error']}")
        for case, schedule in phases:
            for repeat in range(1, args.repeat + 1):
                result = run_case(
                    client, args, case, repeat, schedule, corpus, suffixes
                )
                print(
                    json.dumps({"type": "case", **result}, allow_nan=False),
                    file=output,
                    flush=True,
                )
                summary = result["summary"]
                print(
                    f"{case} repeat {repeat}: "
                    f"{summary['requests_completed']}/{len(schedule)} completed",
                    flush=True,
                )
                failed |= summary["requests_completed"] != len(schedule)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
