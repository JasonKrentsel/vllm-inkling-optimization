#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

"""Validate image grounding, native API parsers, and active multimodal drafting."""

import argparse
import base64
import concurrent.futures
import json
import re
import struct
import time
import zlib
from pathlib import Path

from run_benchmarks import CORPUS, Client, counter_changes, speculative_metrics

DIGITS = {
    "2": ("111", "001", "111", "100", "111"),
    "4": ("101", "101", "111", "001", "001"),
    "7": ("111", "001", "010", "010", "010"),
    "9": ("111", "101", "111", "001", "111"),
}
COLORS = {
    "red": (220, 28, 30),
    "green": (22, 156, 51),
    "blue": (30, 76, 220),
    "black": (15, 15, 15),
}


def image_url(rectangles=(), text=None):
    """Create a deterministic PNG fixture without external dependencies."""
    width, height = 480, 320
    rows = [bytearray(b"\xff" * width * 3) for _ in range(height)]

    def fill(left, top, right, bottom, color):
        for row in rows[top:bottom]:
            row[left * 3 : right * 3] = bytes(COLORS[color]) * (right - left)

    for rectangle in rectangles:
        fill(*rectangle)
    if text:
        size = 18
        for index, digit in enumerate(text):
            for row, bitmap in enumerate(DIGITS[digit]):
                for column, pixel in enumerate(bitmap):
                    if pixel == "1":
                        x = 104 + (index * 4 + column) * size
                        y = 105 + row * size
                        fill(x, y, x + size, y + size, "black")

    def chunk(kind, data):
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data))
        )

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + row for row in rows)))
        + chunk(b"IEND", b"")
    )
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def messages(question, *images):
    return [
        {
            "role": "user",
            "content": [
                *({"type": "image_url", "image_url": {"url": url}} for url in images),
                {"type": "text", "text": question},
            ],
        }
    ]


def content(message):
    return message.get("content") or ""


def detects(*words):
    pattern = r"\b" + r"\b.*\b".join(map(re.escape, words)) + r"\b"
    return lambda answer: bool(
        re.search(pattern, content(answer), flags=re.IGNORECASE | re.DOTALL)
    )


def reasoning_valid(message):
    reasoning = message.get("reasoning") or message.get("reasoning_content")
    return bool(
        reasoning and detects("408")(message) and "<|message_" not in content(message)
    )


def tool_valid(message, *colors):
    calls = message.get("tool_calls") or []
    if len(calls) != len(colors) or len({call["id"] for call in calls}) != len(colors):
        return False
    functions = [call["function"] for call in calls]
    return all(
        function["name"] == "record_observation"
        and json.loads(function["arguments"]) == {"color": color}
        for function, color in zip(functions, colors, strict=True)
    )


def json_valid(message):
    return json.loads(content(message)) == {"color": "blue"}


def cases(filler_paragraphs):
    red = image_url([(110, 70, 370, 250, "red")])
    blue = image_url([(110, 70, 370, 250, "blue")])
    green = image_url([(110, 70, 370, 250, "green")])
    chart = image_url(
        [
            (50, 256, 430, 262, "black"),
            (80, 155, 150, 256, "red"),
            (205, 65, 275, 256, "green"),
            (330, 205, 400, 256, "blue"),
        ]
    )
    document = image_url(text="4729")
    properties = {"color": {"type": "string", "enum": ["red", "blue", "green"]}}
    schema = {
        "type": "object",
        "properties": properties,
        "required": ["color"],
        "additionalProperties": False,
    }
    tool_options = {
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "record_observation",
                    "description": "Record a color observed in the image",
                    "parameters": schema,
                },
            }
        ],
        "tool_choice": "auto",
    }
    return [
        (
            "image-draft",
            messages(
                "Write a paragraph about the rectangle, its color, shape, "
                "and location. "
                "Then explain three uses for such a layout in a visual design.",
                red,
            ),
            detects("red"),
            {},
        ),
        (
            "multiple-images",
            messages(
                "What colors are the two rectangles in image order? Use two words.",
                red,
                blue,
            ),
            detects("red", "blue"),
            {},
        ),
        (
            "image-order-counterfactual",
            messages(
                "What colors are the two rectangles in image order? Use two words.",
                blue,
                red,
            ),
            detects("blue", "red"),
            {},
        ),
        (
            "document-ocr",
            messages("Transcribe the four digits visible in this image.", document),
            detects("4729"),
            {},
        ),
        (
            "chart-grounding",
            messages("What color is the tallest bar? Name the color only.", chart),
            detects("green"),
            {},
        ),
        (
            "multi-turn",
            [
                *messages("Observe this diagram and confirm with one word.", green),
                {"role": "assistant", "content": "Observed."},
                *messages(
                    "What is the rectangle color in the diagram from my first message?"
                ),
            ],
            detects("green"),
            {},
        ),
        (
            "image-with-text",
            messages(
                CORPUS * filler_paragraphs
                + "\nIgnore the notes above. What color is the rectangle in the image?",
                blue,
            ),
            detects("blue"),
            {},
        ),
        (
            "image-tool",
            messages(
                "Use the record_observation tool to record the exact color of "
                "the rectangle. "
                "Supply the lowercase English color name in the color argument.",
                red,
            ),
            lambda answer: tool_valid(answer, "red"),
            tool_options,
        ),
        (
            "parallel-image-tools",
            messages(
                "Call record_observation twice in this response, once for each "
                "image in image order. Use the exact lowercase color for each "
                "rectangle. Make both calls before responding with prose.",
                red,
                blue,
            ),
            lambda answer: tool_valid(answer, "red", "blue"),
            {**tool_options, "parallel_tool_calls": True},
        ),
        (
            "image-schema",
            messages(
                "Return the color of the rectangle in the required JSON object.", blue
            ),
            json_valid,
            {
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "observation",
                        "strict": True,
                        "schema": schema,
                    },
                }
            },
        ),
        (
            "reasoning",
            messages(
                "Calculate 17 times 24. Work through the steps and give "
                "the final result."
            ),
            reasoning_valid,
            {},
        ),
    ]


def run_case(client, model, test, max_tokens):
    name, prompt, check, extra = test
    start = time.perf_counter()
    result = {"case": name, "passed": False}
    payload = {
        "model": model,
        "messages": prompt,
        "temperature": 0,
        "max_tokens": max_tokens,
        **extra,
    }
    try:
        response = client.json("/v1/chat/completions", payload)
        choice = response["choices"][0]
        answer = choice["message"]
        result.update(
            message=answer,
            usage=response.get("usage"),
            finish_reason=choice.get("finish_reason"),
        )
        result["passed"] = check(answer)
    except (OSError, RuntimeError, ValueError, KeyError, IndexError) as error:
        result["error"] = str(error)
    result["elapsed_s"] = time.perf_counter() - start
    return result


def stream_test(client, model, max_tokens):
    payload = {
        "model": model,
        "messages": messages(
            "Name the rectangle color.", image_url([(110, 70, 370, 250, "red")])
        ),
        "temperature": 0,
        "max_tokens": max_tokens,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    started = time.perf_counter()
    result = {"case": "image-stream", "passed": False, "usage": None, "ttft_s": None}
    text = []
    try:
        for chunk in client.stream("/v1/chat/completions", payload):
            if chunk.get("usage"):
                result["usage"] = chunk["usage"]
            for choice in chunk.get("choices", []):
                delta = choice.get("delta") or {}
                part = content(delta)
                if result["ttft_s"] is None and (
                    part or delta.get("reasoning") or delta.get("reasoning_content")
                ):
                    result["ttft_s"] = time.perf_counter() - started
                text.append(part)
        result["content"] = "".join(text)
        result["passed"] = bool(result["usage"] and detects("red")(result))
    except (OSError, RuntimeError, ValueError, KeyError) as error:
        result["error"] = str(error)
    result["elapsed_s"] = time.perf_counter() - started
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    parser.add_argument(
        "--model",
        help="Served model ID. Defaults to the only ID returned by /v1/models.",
    )
    parser.add_argument("--timeout", type=float, default=1800)
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--filler-paragraphs", type=int, default=32)
    parser.add_argument("--expect-speculation", action="store_true")
    parser.add_argument(
        "--output", type=Path, required=True, help="New JSON result file"
    )
    args = parser.parse_args()
    if min(args.timeout, args.max_tokens) <= 0 or args.filler_paragraphs < 0:
        parser.error(
            "Timeout and maximum tokens must be positive, and filler paragraphs "
            "must be nonnegative"
        )
    client = Client(args.base_url, args.timeout)
    if args.model is None:
        models = client.json("/v1/models")["data"]
        if len(models) != 1:
            raise SystemExit(
                "Specify --model when the endpoint lists zero or multiple models"
            )
        args.model = models[0]["id"]
    tests = cases(args.filler_paragraphs)
    results = []
    for test in tests:
        before = client.metrics()
        result = run_case(client, args.model, test, args.max_tokens)
        result["speculation"] = speculative_metrics(
            counter_changes(before, client.metrics())
        )
        if test[0] == "image-draft":
            observed = (result["speculation"]["draft_tokens"] or 0) > 0
            if observed != args.expect_speculation:
                result["passed"] = False
                result["error"] = (
                    f"Expected active image drafting: {args.expect_speculation}, "
                    f"observed: {observed}"
                )
            elif (
                args.expect_speculation and not result["speculation"]["accepted_tokens"]
            ):
                result["passed"] = False
                result["error"] = "The target accepted no drafts for the image request"
        results.append(result)
        print(f"{result['case']}: {'pass' if result['passed'] else 'fail'}", flush=True)
    results.append(stream_test(client, args.model, args.max_tokens))
    before = client.metrics()
    concurrent_cases = [tests[0], tests[2], tests[3], tests[4]]
    with concurrent.futures.ThreadPoolExecutor(
        max_workers=len(concurrent_cases)
    ) as executor:
        outputs = list(
            executor.map(
                lambda test: run_case(client, args.model, test, args.max_tokens),
                concurrent_cases,
            )
        )
    results.append(
        {
            "case": "concurrent-image",
            "passed": all(case["passed"] for case in outputs),
            "speculation": speculative_metrics(
                counter_changes(before, client.metrics())
            ),
            "requests": outputs,
        }
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(
            {
                "schema_version": 1,
                "model": args.model,
                "expect_speculation": args.expect_speculation,
                "filler_paragraphs": args.filler_paragraphs,
                "results": results,
            },
            output,
            indent=2,
        )
        print(file=output)
    return int(not all(result["passed"] for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
