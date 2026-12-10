# Deploy Inkling 2 Mini

The release candidate was built from an independent fork checkout. Its image
served Inkling with both drafters on the RTX PRO 6000 under uDocker. Full
Compose startup on the target GPU remains to be verified.
[Qualification results](BENCHMARKS.md#exact-image-on-the-rtx-pro-6000)

Use a Linux AMD64 host, Docker Engine with the Compose v2 plugin and BuildKit,
and the NVIDIA Container Toolkit configured for Docker. NVIDIA gives
`595.58.03` as the Linux driver baseline for CUDA 13.2 Update 1. The RunPod
test host used `595.112.07`. The Docker checks used Engine `29.9.3`, Compose
`5.7.1`, and BuildKit `0.34.2`. [CUDA release notes](https://docs.nvidia.com/cuda/pdf/CUDA_Toolkit_Release_Notes.pdf) · [Docker Compose GPU setup](https://docs.docker.com/compose/how-tos/gpu-support/) · [NVIDIA Container Toolkit installation](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html)
The build needs enough disk for the base image, engine compilation, checkpoints,
and caches, and several CPU cores. Reduce `INKLING_BUILD_JOBS` on memory-limited hosts.
See [RunPod image verification](RUNPOD.md) for testing a Docker-built image in
an existing GPU pod and [inference changes](OPTIMIZATIONS.md) for the
source-level differences from upstream.

```sh
docker compose up -d --build
docker compose logs -f vllm
curl -fsS http://localhost:8000/health
```

The service listens at `http://localhost:8000/v1` with served model name
`inkling`. By default Compose publishes only on IPv4 loopback. For network
clients set `INKLING_BIND_ADDRESS` and `VLLM_API_KEY` in an untracked environment
file and put TLS at your trusted proxy.

## Switch profiles

```sh
docker compose --env-file inkling/configs/low-latency.env up -d
docker compose --env-file inkling/configs/high-throughput.env up -d
docker compose --env-file inkling/configs/long-context.env up -d
docker compose --env-file inkling/configs/dspark.env up -d
docker compose --env-file inkling/configs/dflash2.env up -d
```

The balanced profile uses BF16 KV, DFlash2 with seven draft positions and
probabilistic sampling, and a total context ceiling of 262,144 tokens.
It gives the target the default FlashAttention backend and uses Triton
attention for the draft. The scheduler allows up to eight sequences with
8,192 batched prefill tokens and 0.95 GPU-memory utilization. The explicit
DFlash2 profile uses the same settings. These defaults were benchmarked on
the target GPU with the source-built native wheel.
[DFlash2 hillclimb report](../benchmarks/results/rtx6000-2026-12-10-hillclimb/REPORT.md)

Generation counts toward that ceiling. Compose keeps models, the Hugging Face
cache, and compilation artifacts in named volumes. DFlash2 downloads its
separately pinned draft on first use. See [.env.example](../../.env.example) for
operator overrides. Update any previously copied `INKLING_MAX_SEQS` or
`INKLING_GPU_UTILIZATION` values in your local `.env` to adopt the new defaults.
Use `INKLING_SPEC_METHOD=none` for a no-speculation control.
The low-latency profile limits DFlash2 to four scheduled sequences and
4,096 batched tokens at 0.85 GPU-memory utilization for small workloads.

The high-throughput profile schedules up to 64 requests, uses BF16 KV at
0.95 GPU-memory utilization, and disables speculation. It led the dedicated
64-request screen. For lower offered concurrency, see the adaptive DSpark
results. [High-throughput comparison](BENCHMARKS.md#throughput-at-up-to-64-concurrent-requests)

For two simultaneously decoding 512K contexts, the measured BF16 option
uses the long-context profile with speculation disabled.

```sh
INKLING_SPEC_METHOD=none docker compose --env-file inkling/configs/long-context.env up -d
```

The optional FP8 profile keeps the DSpark draft cache in BF16 and increases
target cache capacity. It served two independently warmed 512K prefixes at
once. Priming those prefixes takes a full prefill. [Benchmark results](BENCHMARKS.md#optional-fp8-target-kv)

```sh
docker compose --env-file inkling/configs/long-context-fp8.env up -d
```

## Verify the endpoint

```sh
# Omit --expect-speculation for the no-speculation control.
python inkling/benchmarks/smoke.py --expect-speculation --output smoke.json
```

Use these curl examples with the local default endpoint. Add an
`Authorization: Bearer` header if the server has an API key.

```sh
chat() {
  curl -fsS http://localhost:8000/v1/chat/completions \
    -H 'Content-Type: application/json' --data-binary @-
}

printf '%s' '{"model":"inkling","messages":[{"role":"user","content":"Write one sentence about Saturn."}]}' | chat

# Streaming, including reasoning deltas when the model emits them.
curl -sSN http://localhost:8000/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"inkling","stream":true,"messages":[{"role":"user","content":"Why do eclipses occur?"}]}'

# The same endpoint returns the parsed reasoning field in a non-streaming response.
printf '%s' '{"model":"inkling","reasoning_effort":"low","messages":[{"role":"user","content":"How many diagonals does a hexagon have?"}]}' | chat

{ printf '%s' '{"model":"inkling","messages":[{"role":"user","content":[{"type":"text","text":"Describe this image."},{"type":"image_url","image_url":{"url":"data:image/png;base64,'
  base64 -w0 sample.png
  printf '%s' '"}}]}]}'
} | chat

chat <<'JSON'
{"model":"inkling","messages":[{"role":"user","content":"Use the weather tool for Seattle."}],"tool_choice":"auto","tools":[{"type":"function","function":{"name":"weather","description":"Get city weather.","parameters":{"type":"object","properties":{"city":{"type":"string"}},"required":["city"]}}}]}
JSON

chat <<'JSON'
{"model":"inkling","messages":[{"role":"user","content":"What is 6 times 7?"}],"response_format":{"type":"json_schema","json_schema":{"name":"answer","schema":{"type":"object","properties":{"answer":{"type":"integer"}},"required":["answer"],"additionalProperties":false},"strict":true}}}
JSON

for city in Seattle Boston; do
  printf '{"model":"inkling","messages":[{"role":"user","content":"Describe the climate in %s."}]}' "$city" | chat &
done
wait
```

The Python example uses the standard library and expects the local model endpoint.

```python
import base64
import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

url = "http://localhost:8000/v1/chat/completions"
headers = {"Content-Type": "application/json"}
if key := os.environ.get("VLLM_API_KEY"):
    headers["Authorization"] = f"Bearer {key}"


def request_for(content, **options):
    payload = {
        "model": "inkling",
        "messages": [{"role": "user", "content": content}],
        **options,
    }
    return urllib.request.Request(
        url, json.dumps(payload).encode(), headers, method="POST"
    )


def call(content, **options):
    with urllib.request.urlopen(request_for(content, **options), timeout=300) as response:
        return json.load(response)["choices"][0]["message"]


print(call("Write one sentence about Saturn."))
print(call("How many diagonals does a hexagon have?", reasoning_effort="low").get("reasoning"))

with urllib.request.urlopen(request_for("Why do eclipses occur?", stream=True), timeout=300) as response:
    for line in response:
        if line.startswith(b"data: ") and line.strip() != b"data: [DONE]":
            event = json.loads(line[6:])
            for choice in event["choices"]:
                print(choice["delta"])

# Point this at one of your PNGs to exercise native vision.
image = base64.b64encode(Path("sample.png").read_bytes()).decode()
print(
    call(
        [
            {"type": "text", "text": "Describe this image."},
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{image}"},
            },
        ]
    )
)

tool = {
    "type": "function",
    "function": {
        "name": "weather",
        "description": "Get city weather.",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
        },
    },
}
print(call("Use the weather tool for Seattle.", tools=[tool], tool_choice="auto"))

schema = {
    "type": "object",
    "properties": {"answer": {"type": "integer"}},
    "required": ["answer"],
    "additionalProperties": False,
}
print(
    call(
        "What is 6 times 7?",
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "answer", "schema": schema, "strict": True},
        },
    )
)

with ThreadPoolExecutor(max_workers=4) as pool:
    print(list(pool.map(call, ["Explain rain.", "Describe fog.", "What is dew?"])))
```

The smoke test checks tool calls, structured outputs, reasoning, image-grounded
responses, image order, concurrency, and nonzero draft counters.
