#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

"""Measure multi-turn agents and mixed foreground/background chat traffic."""

import argparse
import ast
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from quality import long_fixture
from run_benchmarks import (
    Client,
    collect_telemetry,
    counter_changes,
    counter_value,
    percentiles,
    speculative_metrics,
    stream_result,
    summarize,
    summarize_gpu,
)
from smoke import image_url, messages

CHAT_ROUTE = "/v1/chat/completions"
WORKLOADS = ("coding", "document", "vision", "short", "mixed")
SYSTEM = "Follow the user's requested output format. Keep incidental explanation brief."
REPOSITORY = """
This package schedules retry attempts from HTTP response headers. The caller uses
exponential backoff when the parser returns None. The relevant implementation is
in src/http_retry.py, and its tests are in tests/test_http_retry.py.

Current issue. A gateway sometimes returns a nonnumeric value. The parser should
keep nonnegative numbers and return None for a missing, malformed, or negative
value. Limit the change to the parser. Preserve the caller's fallback and upper
bound. External dependencies are unavailable in CI, so use the standard library.

src/http_retry.py

```python
from collections.abc import Mapping

MAX_RETRY_SECONDS = 30.0


def parse_retry_after(value: str | None) -> float | None:
    if value is None:
        return None
    return float(value)


def retry_delay(headers: Mapping[str, str], attempt: int) -> float:
    override = parse_retry_after(headers.get("Retry-After"))
    if override is not None:
        return min(override, MAX_RETRY_SECONDS)
    return min(0.5 * 2**attempt, MAX_RETRY_SECONDS)
```

tests/test_http_retry.py

```python
from http_retry import parse_retry_after, retry_delay


def test_missing_override_uses_backoff():
    assert retry_delay({}, attempt=3) == 4.0


def test_override_is_capped():
    assert retry_delay({"Retry-After": "90"}, attempt=3) == 30.0


def test_parser_preserves_valid_decimals():
    assert parse_retry_after("0.25") == 0.25
```
""".strip()
TEST_TOOL = {
    "type": "function",
    "function": {
        "name": "select_test_file",
        "description": "Select the one test file to run for a proposed change.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
            "additionalProperties": False,
        },
    },
}
SHORT_PROMPTS = (
    (
        "Which Git command shows unstaged tracked changes? Give only the command.",
        "git diff",
    ),
    ("What does 6 multiplied by 7 equal? Respond with the number only.", "42"),
    (
        (
            "In JSON, what literal represents a missing scalar value? "
            "Give only the literal."
        ),
        "null",
    ),
)


@dataclass(frozen=True)
class Turn:
    name: str
    message: dict
    expected: str
    max_tokens: int
    expected_input: int | None = None


@dataclass(frozen=True)
class Session:
    workload: str
    delay_s: float
    turns: tuple[Turn, ...]


class CaptureChat:
    """Collect visible answer and tool fragments alongside the existing timing path."""

    def __init__(self, client, origin):
        self.client = client
        self.origin = origin
        self.text = []
        self.tool_calls = {}
        self.first_visible_s = None
        self.first_reasoning_s = None
        self.first_tool_s = None

    def stream(self, route, payload):
        for chunk in self.client.stream(route, payload):
            yield chunk
            received = time.perf_counter() - self.origin
            for choice in chunk.get("choices", []):
                delta = choice.get("delta") or {}
                if delta.get("content"):
                    self.text.append(delta["content"])
                    if self.first_visible_s is None:
                        self.first_visible_s = received
                if self.first_reasoning_s is None and (
                    delta.get("reasoning") or delta.get("reasoning_content")
                ):
                    self.first_reasoning_s = received
                for item in delta.get("tool_calls") or []:
                    if self.first_tool_s is None:
                        self.first_tool_s = received
                    call = self.tool_calls.setdefault(
                        item["index"], {"name": "", "arguments": ""}
                    )
                    for key, value in (item.get("function") or {}).items():
                        if key in call and value:
                            call[key] += value


def user_turn(name, prompt, expected, max_tokens):
    return Turn(name, {"role": "user", "content": prompt}, expected, max_tokens)


def coding_session(args, delay_s):
    return Session(
        "coding",
        delay_s,
        (
            user_turn(
                "review",
                REPOSITORY
                + "\n\nIn one sentence, identify the function and its fallback.",
                "parse_retry_after",
                args.output_tokens,
            ),
            user_turn(
                "patch",
                "Implement that change. Return only the complete parse_retry_after "
                "function, inside a Python code block. Use try/except for bad input.",
                "parse_retry_after",
                args.output_tokens,
            ),
            user_turn(
                "tool",
                "Use select_test_file to choose the existing test file for this fix.",
                "tests/test_http_retry.py",
                args.output_tokens,
            ),
        ),
    )


def short_session(args, delay_s, index):
    prompt, expected = SHORT_PROMPTS[index % len(SHORT_PROMPTS)]
    return Session(
        "short", delay_s, (user_turn("answer", prompt, expected, args.output_tokens),)
    )


def vision_session(args, delay_s, index):
    expected = ("blue", "green")[index % 2]
    image = image_url(
        [
            (65, 246, 411, 252, "black"),
            (94, 130, 188, 246, "red"),
            (266, 58, 360, 246, expected),
        ]
    )
    prompt = messages(
        "Which color identifies the taller bar? Answer with one word.", image
    )
    return Session(
        "vision", delay_s, (Turn("chart", prompt[0], expected, args.output_tokens),)
    )


def workload_plan(args, workload, concurrency, document):
    if workload == "mixed":
        burst_total = concurrency - args.mixed_agents - 1
        burst_size, extra = divmod(burst_total, len(args.burst_delays))
        return (
            [document]
            + [coding_session(args, 0) for _ in range(args.mixed_agents)]
            + [
                short_session(args, delay, wave * (burst_size + 1) + index)
                for wave, delay in enumerate(args.burst_delays)
                for index in range(burst_size + (wave < extra))
            ]
        )
    if workload == "document":
        return [document] * concurrency
    if workload == "coding":
        return [coding_session(args, 0) for _ in range(concurrency)]
    builder = short_session if workload == "short" else vision_session
    return [builder(args, 0, index) for index in range(concurrency)]


def valid_answer(turn, answer, tools):
    if turn.name == "tool":
        if len(tools) != 1 or tools[0]["name"] != "select_test_file":
            return False
        try:
            return json.loads(tools[0]["arguments"]) == {"path": turn.expected}
        except ValueError:
            return False
    if turn.name == "patch":
        fenced = re.search(r"```(?:python)?\s*\n(.*?)```", answer, re.DOTALL)
        source = fenced.group(1) if fenced else answer
        try:
            statements = ast.parse(source.strip()).body
        except SyntaxError:
            return False
        return any(
            isinstance(node, ast.FunctionDef)
            and node.name == turn.expected
            and any(isinstance(child, ast.Try) for child in ast.walk(node))
            for node in statements
        )
    if turn.name in {"answer", "retrieval", "chart"}:
        return answer.strip().strip("`.* ").casefold() == turn.expected
    pattern = rf"\b{re.escape(turn.expected)}\b"
    return bool(re.search(pattern, answer, re.IGNORECASE))


def run_session(client, args, case, repeat, session, index, origin):
    time.sleep(max(0, origin + session.delay_s - time.perf_counter()))
    history = (
        [{"role": "system", "content": SYSTEM}]
        if session.workload != "document"
        else []
    )
    records = []
    for turn_index, turn in enumerate(session.turns):
        ready_s = records[-1]["end_s"] if records else session.delay_s
        history.append(turn.message)
        seed = args.seed + index * 10 + turn_index
        payload = {
            "model": args.model,
            "messages": history,
            "seed": seed,
            "max_tokens": turn.max_tokens,
            "temperature": args.temperature,
            "top_p": args.top_p,
            "cache_salt": f"{args.run_id}:{case}:{repeat}:{index}",
            "stream": True,
            "stream_options": {"include_usage": True},
            "return_token_ids": True,
        }
        # long_fixture counts the document under the default reasoning setting.
        if turn.expected_input is None:
            payload["reasoning_effort"] = args.reasoning_effort
        if turn.name == "tool":
            payload.update(tools=[TEST_TOOL], tool_choice="auto")
        capture = CaptureChat(client, origin)
        record = stream_result(
            capture, CHAT_ROUTE, payload, origin, turn.expected_input
        )
        answer = "".join(capture.text)
        tools = [capture.tool_calls[key] for key in sorted(capture.tool_calls)]
        record.update(
            workload=session.workload,
            session=index,
            session_arrival_s=session.delay_s,
            scheduled_start_s=ready_s,
            client_dispatch_delay_s=max(0.0, record["start_s"] - ready_s),
            turn=turn.name,
            seed=seed,
            expected=turn.expected,
            expected_input_tokens=turn.expected_input,
            max_output_tokens=turn.max_tokens,
            content=answer,
            tool_calls=tools,
            first_visible_s=capture.first_visible_s,
            first_reasoning_s=capture.first_reasoning_s,
            first_tool_s=capture.first_tool_s,
            valid=("error" not in record and valid_answer(turn, answer, tools)),
        )
        records.append(record)
        if "error" in record:
            break
        history.append({"role": "assistant", "content": answer})
    return records


def summarize_group(records):
    summary = {
        **summarize(records),
        "valid_responses": sum(record["valid"] for record in records),
        "capped_responses": sum(
            record["finish_reason"] == "length" for record in records
        ),
    }
    for field in ("visible", "reasoning", "tool"):
        key = f"first_{field}_s"
        summary[f"{field}_ttft_s"] = percentiles(
            [
                record[key] - record["start_s"]
                for record in records
                if record[key] is not None
            ]
        )
    return summary


def queue_summary(before, after, deltas):
    count = counter_value(deltas, "request_queue_time_seconds_count")
    total = counter_value(deltas, "request_queue_time_seconds_sum")
    buckets = {}
    for name, value in after.items():
        if not name.startswith("vllm:request_queue_time_seconds_bucket{"):
            continue
        bound = re.search(r'\ble="([^"]+)"', name)
        if bound:
            limit = float(bound.group(1))
            buckets[limit] = buckets.get(limit, 0) + value - before.get(name, 0)
    bounds = dict.fromkeys(("p50", "p95"))
    if count:
        for percentile, fraction in (("p50", 0.50), ("p95", 0.95)):
            bounds[percentile] = next(
                (
                    limit
                    for limit, cumulative in sorted(buckets.items())
                    if cumulative >= count * fraction
                ),
                None,
            )
            if bounds[percentile] == float("inf"):
                bounds[percentile] = None
    return {
        "mean_s": total / count if count and total is not None else None,
        "count": count,
        "bucket_upper_bounds_s": bounds,
        "bucket_counts": {
            str(limit): value for limit, value in sorted(buckets.items())
        },
    }


def run_case(client, args, case, repeat, plan):
    before = client.metrics()
    stop = threading.Event()
    ready = threading.Event()
    samples, telemetry_errors = [], set()
    origin = time.perf_counter()

    def start(session, index):
        ready.wait()
        return run_session(client, args, case, repeat, session, index, origin)

    with ThreadPoolExecutor(max_workers=len(plan)) as pool:
        futures = [
            pool.submit(start, session, index) for index, session in enumerate(plan)
        ]
        origin = time.perf_counter()
        observer = threading.Thread(
            target=collect_telemetry,
            args=(
                client,
                args.sample_interval,
                origin,
                stop,
                samples,
                telemetry_errors,
                args.local_gpu_telemetry,
            ),
            daemon=True,
        )
        observer.start()
        ready.set()
        try:
            records = [record for future in futures for record in future.result()]
        finally:
            stop.set()
            observer.join()

    after = client.metrics()
    deltas = counter_changes(before, after)
    summary = summarize_group(records)
    summary["requests_planned"] = sum(len(session.turns) for session in plan)
    for metric in (
        "num_preemptions_total",
        "prefix_cache_hits_total",
        "external_prefix_cache_hits_total",
        "request_queue_time_seconds_count",
        "request_queue_time_seconds_sum",
    ):
        summary[metric] = counter_value(deltas, metric)
    for gauge in (
        "num_requests_waiting",
        "num_requests_running",
        "kv_cache_usage_perc",
    ):
        summary[f"peak_sampled_{gauge}"] = max(
            (
                value
                for sample in samples
                for name, value in sample.get("metrics", {}).items()
                if name.partition("{")[0] == f"vllm:{gauge}"
            ),
            default=None,
        )
    summary["speculation"] = speculative_metrics(deltas)
    summary["sampled_gpu"] = summarize_gpu(samples)
    summary["engine_queue"] = queue_summary(before, after, deltas)
    cohorts = {}
    for record in records:
        key = record["workload"]
        cohorts.setdefault(key, []).append(record)
        if key == "short" and case.startswith("mixed-"):
            cohorts.setdefault(f"short@{record['session_arrival_s']:g}s", []).append(
                record
            )
    return {
        "type": "case",
        "case": case,
        "cache": "session-prefix",
        "repeat": repeat,
        "summary": summary,
        "cohorts": {key: summarize_group(group) for key, group in cohorts.items()},
        "requests": records,
        "counter_deltas": deltas,
        "telemetry_samples": samples,
        "telemetry_errors": sorted(telemetry_errors),
    }


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    parser.add_argument("--model")
    parser.add_argument("--label", required=True)
    parser.add_argument("--run-id", required=True, help="Unique prefix-cache namespace")
    parser.add_argument(
        "--server-metadata", type=Path, help="Optional JSON provenance to embed"
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="New JSON Lines file"
    )
    parser.add_argument(
        "--workloads", choices=WORKLOADS, nargs="+", default=list(WORKLOADS)
    )
    parser.add_argument("--concurrency", type=int, nargs="+", default=[1, 4, 8])
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--warmup", type=int, default=1, help="Warmup coding sessions")
    parser.add_argument("--document-context", type=int, default=32768)
    parser.add_argument("--output-tokens", type=int, default=768)
    parser.add_argument("--mixed-agents", type=int, default=3)
    parser.add_argument("--burst-delays", type=float, nargs="+", default=[1, 3])
    parser.add_argument("--mixed-clients", type=int, nargs="+", default=[8, 12, 16])
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("--sample-interval", type=float, default=0.5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument("--reasoning-effort", default="low")
    parser.add_argument("--local-gpu-telemetry", action="store_true")
    args = parser.parse_args()
    if (
        min(
            args.repeat,
            args.output_tokens,
            args.timeout,
            args.sample_interval,
            *args.concurrency,
        )
        <= 0
    ):
        parser.error("Repeat, output length, timeouts and concurrency must be positive")
    if min(args.mixed_agents, args.warmup, *args.burst_delays) < 0:
        parser.error("Warmup, mixed agents and burst delays must be nonnegative")
    if min(args.mixed_clients) < 1 + args.mixed_agents + len(args.burst_delays):
        parser.error(
            "Each mixed client count needs at least one short request per burst"
        )
    if args.document_context <= args.output_tokens:
        parser.error("Document context must exceed its generation budget")
    return args


def main():
    args = parse_args()
    client = Client(args.base_url, args.timeout)
    models = client.json("/v1/models")["data"]
    if not args.model and len(models) != 1:
        raise SystemExit(
            "Specify --model when the endpoint lists zero or multiple models"
        )
    args.model = args.model or models[0]["id"]
    server_model = next((model for model in models if model["id"] == args.model), {})
    provenance = (
        json.loads(args.server_metadata.read_text(encoding="utf-8"))
        if args.server_metadata
        else None
    )
    document = None
    if {"document", "mixed"}.intersection(args.workloads):
        prompt, count = long_fixture(
            client, args.model, args.document_context, args.output_tokens
        )
        document = Session(
            "document",
            0,
            (Turn("retrieval", prompt[0], "753186", args.output_tokens, count),),
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    failed = False
    with args.output.open("x", encoding="utf-8") as output:
        metadata = {
            key: str(value) if isinstance(value, Path) else value
            for key, value in vars(args).items()
        }
        print(
            json.dumps(
                {
                    "type": "metadata",
                    "schema_version": 1,
                    **metadata,
                    "chat": True,
                    "reported_max_model_len": server_model.get("max_model_len"),
                    "server_provenance": provenance,
                }
            ),
            file=output,
            flush=True,
        )
        for index in range(args.warmup):
            warmup = run_session(
                client,
                args,
                "warmup",
                index,
                coding_session(args, 0),
                0,
                time.perf_counter(),
            )
            if "error" in warmup[-1]:
                raise SystemExit(f"Warmup failed: {warmup[-1]['error']}")
        for workload in args.workloads:
            concurrencies = (
                args.mixed_clients if workload == "mixed" else args.concurrency
            )
            for concurrency in concurrencies:
                case = f"{workload}-c{concurrency}"
                plan = workload_plan(args, workload, concurrency, document)
                for repeat in range(1, args.repeat + 1):
                    result = run_case(client, args, case, repeat, plan)
                    print(json.dumps(result, allow_nan=False), file=output, flush=True)
                    summary = result["summary"]
                    finished, planned = (
                        summary["requests_completed"],
                        summary["requests_planned"],
                    )
                    valid = summary["valid_responses"]
                    print(
                        f"{case} repeat {repeat}: {finished}/{planned} completed, "
                        f"{valid} valid",
                        flush=True,
                    )
                    failed |= finished != planned
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
