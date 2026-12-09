# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

"""Verify the model snapshot and start the local Inkling vLLM server."""

import json
import os
import subprocess
import sys
from pathlib import Path

ARTIFACTS = Path(__file__).with_name("model_artifacts.py")


def launch_command(environ: dict[str, str], target: str, draft: str) -> list[str]:
    """Translate Compose settings into an argv array."""

    def setting(key: str, default: str) -> str:
        return environ.get(f"INKLING_{key}") or default

    command = [
        "vllm",
        "serve",
        target,
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
        "--tensor-parallel-size",
        "1",
        "--dtype",
        "bfloat16",
        "--reasoning-parser",
        "inkling",
        "--tool-call-parser",
        "inkling",
        "--enable-auto-tool-choice",
        "--enable-chunked-prefill",
    ]
    for flag, key, default in [
        ("served-model-name", "SERVED_MODEL", "inkling"),
        ("max-model-len", "MAX_CONTEXT", "262144"),
        ("max-num-seqs", "MAX_SEQS", "16"),
        ("max-num-batched-tokens", "BATCH_TOKENS", "8192"),
        ("gpu-memory-utilization", "GPU_UTILIZATION", "0.85"),
        ("kv-cache-dtype", "KV_DTYPE", "bfloat16"),
        ("attention-backend", "ATTENTION_BACKEND", ""),
    ]:
        if value := setting(key, default):
            command.extend([f"--{flag}", value])
    command.append(
        "--enable-prefix-caching"
        if setting("PREFIX_CACHING", "1") == "1"
        else "--no-enable-prefix-caching"
    )
    async_scheduling = setting("ASYNC_SCHEDULING", "auto")
    if async_scheduling != "auto":
        if async_scheduling not in {"0", "1"}:
            raise ValueError("INKLING_ASYNC_SCHEDULING must be auto, 0 or 1")
        command.append(
            "--async-scheduling" if async_scheduling == "1" else "--no-async-scheduling"
        )
    method = setting("SPEC_METHOD", "dspark")
    if method == "none":
        return command
    if method not in {"dspark", "dflash2"}:
        raise ValueError("INKLING_SPEC_METHOD must be none, dspark or dflash2")
    spec = {
        "method": "dflash" if method == "dflash2" else "dspark",
        "num_speculative_tokens": int(setting("SPEC_TOKENS", "7")),
        "draft_sample_method": setting("DRAFT_SAMPLING", "probabilistic"),
    }
    if method == "dflash2":
        spec["model"] = draft
        spec["kv_cache_dtype"] = "auto"
    default_backend = "TRITON_ATTN" if method == "dflash2" else ""
    if backend := setting("DRAFT_ATTENTION_BACKEND", default_backend):
        spec["attention_backend"] = backend
    command.extend(["--speculative-config", json.dumps(spec, separators=(",", ":"))])
    return command


def resolve_model(role: str) -> str:
    if custom := os.environ.get(f"INKLING_{role.upper()}_PATH"):
        location = Path(custom)
        if not location.is_absolute() or not location.is_dir():
            raise ValueError(f"Custom {role} path must be an existing absolute path")
        return str(location)
    root = os.environ.get("INKLING_MODEL_ROOT", "/models")
    arguments = ["--root", root, "--role", role]
    action = "verify" if os.environ.get("INKLING_OFFLINE") == "1" else "fetch"
    subprocess.run([sys.executable, str(ARTIFACTS), action, *arguments], check=True)
    return subprocess.check_output(
        [sys.executable, str(ARTIFACTS), "path", *arguments], text=True
    ).strip()


def main() -> None:
    bind = os.environ.get("INKLING_BIND_ADDRESS", "127.0.0.1")
    if bind not in {"127.0.0.1", "::1", "[::1]"} and not os.environ.get("VLLM_API_KEY"):
        raise SystemExit(
            "Set VLLM_API_KEY before publishing beyond the loopback interface"
        )
    target = resolve_model("target")
    draft = (
        resolve_model("draft")
        if os.environ.get("INKLING_SPEC_METHOD") == "dflash2"
        else ""
    )
    command = launch_command(dict(os.environ), target, draft)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.execvp(command[0], command)


if __name__ == "__main__":
    main()
