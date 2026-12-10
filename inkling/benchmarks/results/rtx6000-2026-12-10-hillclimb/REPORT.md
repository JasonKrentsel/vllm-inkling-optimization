# Inkling 2 Mini DFlash2 on an RTX PRO 6000 Blackwell

**Best balanced profile in this hillclimb** uses seven probabilistic
DFlash2 draft positions and an 8,192-token batching budget.
[Profile settings](../../../configs/balanced.env)

The run used one RTX PRO 6000 Blackwell Server Edition in RunPod US-NC-3.
The fixed settings were BF16 KV, 262,144 total tokens per request, eight
scheduled sequences, 0.95 GPU-memory utilization, prefix caching, and
chunked prefill. The initial control used seven probabilistic DFlash2 draft
positions and an 8,192-token batching budget.

The native RTX wheel was SHA-256
`50dd1da48bb423b1a40b60689f70c011d27fd064e043fb765da81f2e885bbfa7`
and its Inkling code matched fork image source
`3bf5187b7b85058894136066ced898af6601d0e2`. Model revisions were
`7a67ae2314b44ef05c87fd1d4d311c58aaeb18f6` for the target and
`4f9088ea66c21f2b99ed657d1941c306b03e84d2` for DFlash2. The base image
digest is `sha256:2bc6605febd23ee04e059289f098f85346c403fb43c674df16279ed1aeb7d9ff`.
[Hardware and launch evidence](control-a-server.json)

## Method

Each shape ran once as warmup and three times for the main measurements.
The benchmark used reproducible, realistic fixtures. A coding session sends
three successive requests for review, a complete Python patch, and a tool
call. Later turns carry the earlier assistant responses. The document task
retrieves two facts. Short and chart requests have straightforward expected
responses. Coding patch validation checks Python syntax and required structure.

Mixed traffic starts one document and three coding sessions, then releases
two short-request waves. The main mixes use 0.10 and 0.25 second offsets.
The follow-up test uses 2 and 8 seconds. More than eight offered clients
exercise queueing with the same eight-sequence engine cap.

The target sampled at temperature 0.7 and top-p 0.95. Agent, chart, and
short prompts used low reasoning effort. The document used the model's
default reasoning effort. The standard generation budget was 768 tokens.
Reported p95 latency is the median of the per-repeat p95 values, and
first visible text excludes reasoning and tool-only events. Wall output
throughput counts successful output tokens over each entire workload.

For the hillclimb, each candidate changes one server setting. Controls
before and after each candidate measure drift using the same requests
and warmups. The DSpark hillclimb informed the method.
[Hugging Face hillclimb](https://huggingface.co/blog/inkling-2-mini-inference-hillclimb)

## Initial control workload

**651 of 651** requests completed across 72 measured batches, with zero
preemptions and **634 fixture-valid responses**. All 17 invalid responses
were coding patches that hit the 768-token cap. All document, short,
and chart responses were valid. All 13 strict vision and API tests passed
separately. The isolated image test accepted 459 of 1,729 drafts.

| Workload | Concurrent clients | Wall output tok/s | Generated p95 TTFT | Visible p95 TTFT | Valid / complete |
| --- | ---: | ---: | ---: | ---: | ---: |
| Coding | 1 | 316 | 0.057 s | 2.49 s | 6 / 9 |
| Coding | 2 | 539 | 0.084 s | 2.39 s | 17 / 18 |
| Coding | 4 | 736 | 0.119 s | 3.67 s | 36 / 36 |
| Coding | 8 | 719 | 1.99 s | 6.23 s | 69 / 72 |
| Short | 1 | 313 | 0.027 s | 0.31 s | 3 / 3 |
| Short | 2 | 387 | 0.052 s | 0.33 s | 6 / 6 |
| Short | 4 | 676 | 0.059 s | 0.48 s | 12 / 12 |
| Short | 8 | 1,115 | 0.075 s | 0.50 s | 24 / 24 |
| Chart vision | 1 | 230 | 0.052 s | 0.15 s | 3 / 3 |
| Chart vision | 2 | 311 | 0.090 s | 0.26 s | 6 / 6 |
| Chart vision | 4 | 567 | 0.095 s | 0.32 s | 12 / 12 |
| Chart vision | 8 | 935 | 0.117 s | 0.37 s | 24 / 24 |
| 32K document | 1 | 134 | 1.57 s | 2.80 s | 3 / 3 |
| 32K document | 2 | 141 | 3.09 s | 4.68 s | 6 / 6 |
| 32K document | 4 | 141 | 6.20 s | 8.06 s | 12 / 12 |
| 32K document | 8 | 169 | 12.45 s | 15.04 s | 24 / 24 |

| Background document | Offered clients | Wall output tok/s | Short visible p95 TTFT | Peak sampled queue | Complete |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4K | 8 | 692 | 0.67 s | 0 | 42 / 42 |
| 4K | 12 | 717 | 1.08 s | 3 | 54 / 54 |
| 4K | 16 | 578 | 1.45 s | 6 | 66 / 66 |
| 64K | 8 | 421 | 4.13 s | 4 | 42 / 42 |
| 64K | 12 | 433 | 4.64 s | 8 | 54 / 54 |
| 64K | 16 | 446 | 5.02 s | 12 | 66 / 66 |

Actual document input sizes were 3,148 and 64,624 in the light and heavy
mixes, and 31,912 in the isolated 32K workload. Each mixed repeat reached
eight overlapping decode streams. The later 2-second wave hit the 64K
document's prefill and had 2.29 seconds short visible p95. The 8-second
wave arrived after document completion and had 0.54 seconds short visible
p95. Both waves also encountered coding traffic.

The near-limit single retrieval passed 3/3, with 261,272 input tokens
and 241 generated on each request. It took 27.22 seconds to first
generated token and 28.40 seconds to first visible text, as medians across
the three requests. The peak GPU sample was 92,664 MiB during eight
32K document requests. Startup allocated 66.11 GiB of KV (33,848 blocks)
and reported 757,150 logical cache tokens. The largest sampled KV pool
occupancy in the main workload was 36.93%.

[Detailed control metrics](baseline-metrics.md)

## Hillclimb

### Batched-token budget

The 4,096-token candidate used the same depth, sampling mode, and fixed
settings as the 8,192-token controls. All three arms completed 189/189
requests, had zero preemptions, and passed all 13 vision/API checks.

| Screen | Metric | 8,192 before | 4,096 | 8,192 after |
| --- | --- | ---: | ---: | ---: |
| Coding, 1 client | Wall output tok/s | 312 | 314 | 312 |
| Coding, 8 clients | Wall output tok/s | 636 | 932 | 1,164 |
| Heavy mix, 8 offered | Wall output tok/s | 343 | 384 | 415 |
| Heavy mix, 8 offered | Short visible p95 | 4.51 s | 4.63 s | 4.53 s |
| Heavy mix, 16 offered | Wall output tok/s | 490 | 446 | 478 |
| Heavy mix, 16 offered | Short visible p95 | 5.04 s | 5.20 s | 5.03 s |

The coding improvement against the first control fell inside the
before-and-after drift. At 16 offered clients, 4,096 reduced throughput
against both controls. At both mixed shapes, it increased short tail
latency. The balanced setting stayed at 8,192.
[Detailed first bracket](first-bracket-metrics.md)

### Speculative draft depth

The five-position candidate kept 8,192 batched tokens and probabilistic
sampling. All three arms completed 189/189 requests with zero preemptions
and passed the strict multimodal gate.

| Screen | Metric | Seven before | Five | Seven after |
| --- | --- | ---: | ---: | ---: |
| Coding, 1 client | Wall output tok/s | 312 | 298 | 312 |
| Coding, 8 clients | Wall output tok/s | 1,164 | 895 | 1,186 |
| Heavy mix, 8 offered | Wall output tok/s | 415 | 318 | 430 |
| Heavy mix, 8 offered | Short visible p95 | 4.53 s | 4.61 s | 4.13 s |
| Heavy mix, 16 offered | Wall output tok/s | 478 | 446 | 471 |
| Heavy mix, 16 offered | Short visible p95 | 5.03 s | 5.19 s | 5.00 s |

Five positions reduced wall output throughput in all four screens against
both controls. At eight coding clients it accepted about 2.50 tokens per
draft step. The seven-position controls accepted 3.24–3.28. The balanced
profile retained seven positions.
[Detailed second bracket](second-bracket-metrics.md)

### Draft proposal sampling

Greedy draft proposals kept seven speculative positions and the same
target sampling settings. Both mixed cases completed all requests with
zero preemptions across the three arms.

| Screen | Metric | Probabilistic before | Greedy | Probabilistic after |
| --- | --- | ---: | ---: | ---: |
| Coding, 1 client | Wall output tok/s | 312 | 293 | 312 |
| Coding, 8 clients | Wall output tok/s | 1,186 | 1,049 | 985 |
| Heavy mix, 8 offered | Wall output tok/s | 430 | 396 | 421 |
| Heavy mix, 8 offered | Short visible p95 | 4.13 s | 4.31 s | 4.53 s |
| Heavy mix, 16 offered | Wall output tok/s | 471 | 439 | 453 |
| Heavy mix, 16 offered | Short visible p95 | 5.00 s | 4.95 s | 5.10 s |

Greedy completed all nine single-agent turns as valid within the
768-token budget. Its lower mixed throughput at both loads outweighed
the small short-tail improvement at 16 offered clients for the balanced
profile. Seven probabilistic draft positions remained the control.
[Detailed third bracket](third-bracket-metrics.md)

### Larger batched-token budget

The 16,384-token candidate isolated the upward step in the prefill budget.
It completed all 189 measured screening requests with zero preemptions
and passed the strict multimodal gate.

| Screen | Metric | 8,192 before | 16,384 | 8,192 after |
| --- | --- | ---: | ---: | ---: |
| Coding, 1 client | Wall output tok/s | 312 | 312 | 312 |
| Coding, 8 clients | Wall output tok/s | 985 | 1,180 | 1,173 |
| Heavy mix, 8 offered | Wall output tok/s | 421 | 391 | 420 |
| Heavy mix, 8 offered | Short visible p95 | 4.53 s | 4.23 s | 4.51 s |
| Heavy mix, 16 offered | Wall output tok/s | 453 | 453 | 477 |
| Heavy mix, 16 offered | Short visible p95 | 5.10 s | 5.19 s | 5.09 s |

The 16,384 setting improved the short tail at eight offered clients and
reduced that workload's output throughput by about 7%. Its largest cost
was context capacity. Physical BF16 cache fell from 66.11 to 64.95 GiB.
The group-aware estimate fell from 757,150 to 455,407 logical tokens
(2.89 to 1.74 maximum-context equivalents). vLLM's planner increases
the temporary block allowance for in-flight tokens as the scheduling
budget grows. These are startup capacity estimates. The 8,192 setting
gave the stronger overall mix of capacity, responsiveness, and throughput.
[Detailed fourth bracket](fourth-bracket-metrics.md) · [vLLM planner](https://github.com/JasonKrentsel/vllm-inkling-optimization/blob/inkling-sm120-v0.1.0-rc.1/vllm/config/vllm.py#L664-L672)

## Retained-profile validation

A separate coding validation increased the output allowance to 1,536
tokens per turn. All 117 turns were fixture-valid with zero truncations
or preemptions. All 39 patch responses passed the structural checks.

| Coding clients | Wall output tok/s | Visible p95 TTFT | Valid / complete |
| ---: | ---: | ---: | ---: |
| 1 | 330 | 2.49 s | 9 / 9 |
| 4 | 760 | 3.29 s | 36 / 36 |
| 8 | 1,214 | 4.67 s | 72 / 72 |

The 12-client heavy mix also placed the short waves at 4.2 and 4.8
seconds. In all three repeats both waves arrived during document decode.
Short visible p95 was 0.81 and 0.76 seconds, respectively. All 54
requests completed with zero preemptions and 52 passed the fixture checks.
The early-wave heavy mix at the same offered load measured 4.64 seconds
short visible p95. The arrival point relative to prefill matters more to
foreground responsiveness than the small differences between the
tested engine settings.

### Two near-limit requests

Each request used 261,272 input tokens with room for generation. Distinct
cache salts isolated the two inputs, and both runs recorded zero prefix
hits. All four requests retrieved the two facts, with zero preemptions.

| Repeat | Pair wall time | p95 first generated token | Simultaneous decode | Peak sampled KV occupancy |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 55.65 s | 54.17 s | 1.22 s | 46.72% |
| 2 | 56.03 s | 54.22 s | 1.54 s | 46.70% |

The final vision gate passed 13/13, including a 192,640-input-token
image request. That request accepted 56 draft tokens. The isolated
image explanation accepted 459 drafts.
[Validation data](validation-metrics.md)

## Run totals and artifacts

Across 194 measured batches and all control and candidate arms, **2,527
of 2,527 requests completed with zero preemptions**. All 130 separate
strict vision and API fixture checks passed across ten server launches.
The highest sampled VRAM usage across these measurements was 92,851 MiB.

RunPod confirmed termination and then returned 404 for the pod.
The recorded start and termination were about 50 minutes apart. At
$2.69/hour, that is about $2.24 of GPU time by elapsed-time estimate.
RunPod had posted no billing entry for this pod at the last check.

The [raw archive](inkling-dflash2-hillclimb-raw.tar.gz) contains every
measurement, warmup, server log, runtime configuration, and driver
version used in the experiment. Its SHA-256 is
`3bb95833540942779a24ab047300903f9ed7132841282113f25c758ad9473c1c`.

Unpack the archive to inspect the raw JSONL stream timings, server metadata,
and vision results. The archive also includes the exact workload inputs and
RunPod orchestration used for this run.

```sh
tar -xzf inkling-dflash2-hillclimb-raw.tar.gz
```
