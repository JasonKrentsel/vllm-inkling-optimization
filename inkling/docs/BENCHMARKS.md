# Inkling 2 Mini on RTX PRO 6000

The [DFlash2 hillclimb report](../benchmarks/results/rtx6000-2026-12-10-hillclimb/REPORT.md)
records the eight-sequence, 0.95-utilization defaults and their sampled
coding, document retrieval, mixed-traffic, and vision results. The earlier
engine and profile comparisons follow below.

## Run identity

- One NVIDIA RTX PRO 6000 Blackwell Server Edition in RunPod US-NE-1. The
  device reported 97,887 MiB, a 600 W power limit, 2,430 MHz maximum graphics
  clock, 12,481 MHz maximum memory clock, and PCIe 5.0 ×16 capability.
- Driver `595.112.07`, CUDA host capability 13.2, CUDA compiler `13.2.86`.
  AMD EPYC 9355 host. RunPod allocated 16 vCPUs and 251 GB RAM. The Linux CPU
  quota was 13.6 cores for this container. See the saved host inventory for
  the physical host configuration.
- Stock vLLM v0.35.0 control image selected by AMD64 digest
  `sha256:2bc6605febd23ee04e059289f098f85346c403fb43c674df16279ed1aeb7d9ff`.
  The image reports build commit `e16080dbffc222034c85eb8cc0bcce00a2ef0463`.
  The fork source starts at the release tag commit
  `4cc0dd4cb95e7cbe783e2532778520cfda95b914`.
- Official target revision `7a67ae2314b44ef05c87fd1d4d311c58aaeb18f6`.
  The source snapshot uses NVFP4 and MXFP8 MoE weights and a BF16 vision encoder.
  The [checkpoint audit](../reproducibility/checkpoint-precision.md) details
  storage dtypes for each component.

[Raw run files](../benchmarks/results/rtx6000-2026-12-09/) include stream timings,
GPU samples, output usage, server metrics, and the exact model responses from
the multimodal checks.

The RunPod GPU rate was $2.69 per hour. The pod ran for about 3 hours and
3 minutes from the reported start and was terminated at 02:09:41 UTC on
December 10. The elapsed-time estimate is $8.37 including estimated disk
charges. RunPod had posted $5.44 when queried immediately after termination,
with later billing intervals still pending. The pod lookup then returned 404.

## Fixed-output screening comparison

These screens used the official mixed NVFP4/MXFP8 target, a BF16 vision
encoder, BF16 KV, and 262,144 total tokens per request. Decode columns are
aggregate output tokens per second for 1,024-token synthetic inputs and
512-token continuations. Prefill uses 16,384-token inputs at one stream.
Use the sampled chat comparisons for expected interactive throughput.

| vLLM configuration | 1 stream | 8 streams | 16 streams | Prefill tok/s | Shared KV | Vision fixtures |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| Stock, no speculation | 153.99 | 668.64 | 973.43 | 22,914 | 60.46 GiB / 675,341 tokens | 12/12 |
| Native DSpark k=7 | 571.95 | 1,846.76 | 2,465.42 | 22,844 | 59.34 GiB / 581,294 tokens | 12/12 |
| Patched DFlash2 k=7 | 615.19 | 2,106.92 | 2,928.74 | 22,840 | 58.88 GiB / 636,536 tokens | 12/12 |

Patched DFlash2 led the fixed-output screen, with 4.00× the stock
single-stream rate and 3.01× the 16-stream rate. Startup KV estimates
account for differing cache groups. The long-context tests measure actual
decode overlap at populated lengths.

## Stock control, BF16 KV, speculation disabled

The server used 0.85 GPU-memory utilization, a 262,144 total token limit,
16 maximum scheduled sequences and an 8,192-token prefill budget. It selected
FlashAttention for target attention and kept vision enabled. The screen used
512 generated tokens, temperature 0.7, top-p 0.95, one warmup and three
independent measured batches for each case. Throughput is aggregate decode
window throughput. The TTFT column is the median of the per-run p95 values.

| Prompt tokens | Requests | Median output tok/s | Range | p95 TTFT | Completed |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1,024 | 1 | 153.99 | 153.97–154.00 | 66 ms | 3 / 3 |
| 1,024 | 8 | 668.64 | 644.24–669.08 | 8,569 ms | 24 / 24 |
| 1,024 | 16 | 973.43 | 966.14–974.93 | 707 ms | 48 / 48 |
| 16,384 | 1 | 148.76 | 148.73–148.78 | 735 ms | 3 / 3 |
| 16,384 | 8 | 327.22 | 278.24–328.23 | 5,850 ms | 24 / 24 |
| 16,384 | 16 | 380.85 | 315.99–381.34 | 11,712 ms | 48 / 48 |

All 150 requests completed with zero observed scheduler preemptions. Some
concurrent shapes had large TTFT outliers after warmup, so the observed
end-to-end latency includes those stalls. The one-stream measured prefill
rate was 17.1K tok/s at 1K and 22.9K tok/s at 16K by the server's prefill
histogram. See the benchmark README for the metric definitions.

The baseline passed the synthetic OCR, chart, multiple-image, order-swap,
multiturn, vision-plus-text, image tool-call, image schema, and reasoning
checks. The engine reported 60.46 GiB available for KV cache and a shared
pool of 675,341 tokens. The reported 2.58× concurrency at 262,144 tokens is
a startup capacity calculation. See workload measurements for sustained
overlap.

## Native DSpark, BF16 KV, probabilistic sampling

The stock release image served DSpark on SM120 with the bundled drafter,
seven speculative positions, and the same context and scheduling settings.
The launch-day workaround in [vLLM #69096](https://github.com/vllm-project/vllm/pull/69096)
was unnecessary for this build. The engine reported 59.34 GiB available for KV
and a shared budget of 581,294 tokens, or 2.22× 262,144-token requests by its
startup calculation. It logged 19.11 GiB for model and drafter weights.

| Prompt tokens | Requests | Median decode tok/s | Median draft acceptance |
| ---: | ---: | ---: | ---: |
| 1,024 | 1 | 571.95 | 90.0% |
| 1,024 | 8 | 1,846.76 | 80.8% |
| 1,024 | 16 | 2,465.42 | 81.2% |
| 16,384 | 1 | 512.68 | 80.6% |
| 16,384 | 8 | 529.48 | 70.6% |
| 16,384 | 16 | 560.64 | 69.6% |

All 150 requests completed with zero observed preemptions. These are
fixed-output stress measurements. The synthetic prompts and forced 512-token
continuations yielded much higher acceptance than naturally ending image
requests. Use the separate chat workload for interactive estimates.

DSpark passed the vision smoke suite. The isolated image explanation used 142
input tokens and 706 generated tokens in 3.70 seconds. Its 292 draft steps
proposed 2,044 tokens and accepted 415, with 20.3% acceptance. On the
long-context quality fixture, it retrieved both clues correctly from
261,084 input tokens and generated 313 tokens. One obscure-knowledge fixture
exhausted its 1,024-token generation budget during reasoning.

Greedy drafting with the same sampled target decoded 589.91 tok/s at 1K/c1
and 470.39 tok/s at 16K/c1. Probabilistic drafting was faster at the longer
single-stream input in this screen. The complete case-level comparison is
in [summary.csv](../benchmarks/results/rtx6000-2026-12-09/summary.csv).
The bundled DSpark uses an eight-position block with one anchor. The
source wheel rejected fixed depths of three and five at initialization.
It requires a configured maximum of seven for this checkpoint. The
adaptive scheduler can lower the active depth at run time. Depths of
nine and eleven exceed the checkpoint's block size.
[Startup validation](../benchmarks/results/rtx6000-2026-12-09/draft-depth-validation.txt)

## DFlash2 on SM120

The stock v0.35.0 image initialized the pinned Inco AI draft and answered
all 12 vision/API fixtures correctly. It accepted zero draft tokens in the
1K text screen and the isolated image fixture. Median decode was 83.52
tok/s at c1 and 362.52 tok/s at c8. This control shows why successful
initialization and image answers alone are insufficient to validate DFlash2.

The fork's changes use Inkling's loop visits 5, 23, 41, and final normalized
visit 48, apply the target's input embedding normalization, and soft-cap
selector logits after the correction. The first source comparison loaded
those three fork modules in a separate copy of the v0.35.0 runtime with its
compiled release kernels. The target used FlashAttention, and the sliding
draft used Triton attention with BF16 KV. The engine reported 58.88 GiB for
KV and a shared budget of 636,536 tokens at 0.85 GPU-memory utilization.

| Prompt tokens | Requests | Patched k=7 decode tok/s | Median draft acceptance |
| ---: | ---: | ---: | ---: |
| 1,024 | 1 | 615.19 | 96.3% |
| 1,024 | 8 | 2,106.92 | 92.6% |
| 1,024 | 16 | 2,928.74 | 91.6% |
| 16,384 | 1 | 594.31 | 94.9% |
| 16,384 | 8 | 595.44 | 92.9% |
| 16,384 | 16 | 612.52 | 89.6% |

Patched DFlash2 passed all 12 multimodal and API checks. Its isolated image
request matched the no-speculation answer and reasoning fields byte for
byte, as did DSpark. DFlash2 accepted 459 of 1,729 draft tokens (26.5%),
completing the 706-token response in 3.05 s. DSpark took 3.70 s and the stock
DFlash2 control took 8.29 s for that fixture. These are single image runs.
The fixed-output text results describe the synthetic screen only.

The same screen measured two separate image fixtures. The isolated fixture
used 142 input tokens and returned 706 output tokens in each arm. The short
streaming fixture used 119 input tokens and returned 44 output tokens. Its
TTFT is the first reasoning or answer delta.

| Runtime | Isolated image wall time | Isolated accepts / drafts | Short image streaming TTFT | Short image wall time |
| --- | ---: | ---: | ---: | ---: |
| No speculation | 9.834 s | — | 2,365 ms | 2,625 ms |
| Native DSpark k=7 | 3.695 s | 415 / 2,044 | 40 ms | 179 ms |
| Stock generic DFlash2 k=7 | 8.289 s | 0 / 4,935 | 47 ms | 510 ms |
| Patched DFlash2 k=7 | 3.053 s | 459 / 1,729 | 41 ms | 177 ms |

These are single-sample API measurements. The short image recurs earlier
in the suite, and startup and cache state differed between arms. Its
baseline TTFT was an outlier. The fixture captures end-to-end behavior
including preprocessing, encoding, prefill, and decode. It provides no
isolated image-encoder latency estimate.

Seven draft positions led the fixed-output screen against three and five at
all six measured shapes. The draft is trained with blocks of eight, which
include the anchor token. Depths of nine and eleven are beyond that verified
block setup.

| Input tokens | Streams | k=3 decode tok/s | k=5 decode tok/s | k=7 decode tok/s |
| ---: | ---: | ---: | ---: | ---: |
| 1,024 | 1 | 374.30 | 494.04 | 615.19 |
| 1,024 | 16 | 1,333.52 | 2,441.53 | 2,928.74 |
| 16,384 | 16 | 529.70 | 567.55 | 612.52 |

At 16,384 input tokens per request, all 16 decode streams overlapped in each
of three measured batches for the baseline, native DSpark, and patched k=7
DFlash2. That is a measured lower bound of 262,144 simultaneous input tokens,
plus ongoing generation. Those batches had zero prefix hits and scheduler
preemptions. The minimum time with all streams emitting tokens was 10.125 s
for the baseline, 1.311 s for DSpark, and 1.158 s for patched DFlash2.

Draft acceptance by position in those 16K, 16-stream batches divides each
position's accepted count by its verified count, summed over the repeats.

| Drafter | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DSpark k=7 | 91.8% | 84.9% | 80.2% | 73.8% | 66.1% | 56.2% | 45.2% |
| Patched DFlash2 k=7 | 95.8% | 93.2% | 90.4% | 88.3% | 87.2% | 86.2% | 85.5% |

## Long-context DSpark with BF16 KV

At 0.90 GPU-memory utilization, an 8,192-token prefill budget, and 32 maximum
scheduled sequences, DSpark k=7 with probabilistic drafting reported 63.89 GiB
of KV capacity. The engine's group-aware estimate was 917,761 logical tokens,
equivalent to 1.75 requests at its 524,288-total-token ceiling. Sliding-window
and draft cache groups affect shorter shapes, so use the workload results
for concurrency at other lengths.

Each row is the median of three uncached single-request runs after one warmup.
The input used the listed total ceiling minus 512 tokens reserved for output.
All 24 requests completed with zero preemptions. CUDA compilation ran on the
same host during these measurements and also used CPU resources.

| Total tokens | Decode tok/s | Prefill tok/s | Time to first token | End-to-end output tok/s |
| ---: | ---: | ---: | ---: | ---: |
| 1,024 | 534.76 | 13,786 | 44 ms | 512.01 |
| 4,096 | 557.97 | 22,375 | 169 ms | 471.64 |
| 16,384 | 559.22 | 22,890 | 719 ms | 312.82 |
| 32,768 | 539.81 | 21,157 | 1.56 s | 204.39 |
| 65,536 | 483.49 | 18,279 | 3.61 s | 109.64 |
| 131,072 | 454.42 | 14,206 | 9.26 s | 49.28 |
| 262,144 | 337.42 | 9,791 | 26.87 s | 18.04 |
| 524,288 | 266.62 | 6,035 | 87.00 s | 5.76 |

The 524,288-token cases processed 523,776 input tokens and generated 512.
Decode ranged from 265.65 to 267.95 tok/s after prefill. The long prefill
dominated end-to-end latency.

The separate two-clue retrieval check succeeded with 261,084 input and 313
generated tokens, and again with 523,156 input and 388 generated tokens. The
obscure-knowledge fixture reached its 1,024-token limit during reasoning.

### Cached-prefix prefill

These medians use three measured single-stream requests per shape. Each
request used a separately primed prefix. The hit counts are per request.

| Input tokens | Prefix tokens hit | TTFT | Decode tok/s |
| ---: | ---: | ---: | ---: |
| 4,096 | 4,032 | 36 ms | 581.69 |
| 32,768 | 32,704 | 67 ms | 482.30 |
| 131,072 | 131,008 | 195 ms | 423.32 |

### Open-ended chat screen

The initial open-ended chat screen permitted natural stops and set a
768-token ceiling. All 300 measured requests reached that ceiling. The
control and DSpark servers both used the 512K ceiling, 0.90 utilization,
32 scheduled sequences, and an 8,192-token prefill budget. The control
assigned 65.19 GiB to KV, reported as 1,077,337 logical tokens at this
ceiling.

| Approximate input | Arrivals | Control decode tok/s | DSpark decode tok/s | DSpark acceptance |
| ---: | ---: | ---: | ---: | ---: |
| 1,024 | 1 | 153.98 | 179.54 | 16.2% |
| 1,024 | 8 | 634.78 | 751.77 | 20.1% |
| 1,024 | 16 | 955.85 | 1,198.84 | 19.9% |
| 4,096 | 1 | 155.01 | 217.66 | 23.0% |
| 4,096 | 8 | 582.87 | 555.76 | 19.8% |
| 4,096 | 16 | 831.84 | 1,058.00 | 21.3% |

At 4K and eight arrivals, DSpark decreased throughput by 4.7% and median
p95 TTFT was 3.59 s compared with 1.00 s in the control. The bounded chat
workload uses concise tasks, low reasoning effort, and a 1,536-token ceiling
to measure naturally terminating traffic separately.

### Overlap with 16K to 64K agent sessions

These bursts use distinct uncached prompts and 512 generated tokens. Each
shape ran three times. Every request completed and the scheduler recorded no
preemptions or prefix hits. `Overlap` is the peak number of streams emitting
tokens concurrently in each repeat. Aggregate input at overlap excludes the
extra tokens already generated.

| Input per request | Concurrent arrivals | Overlap | Input tokens active at overlap | Aggregate decode tok/s | End-to-end output tok/s | p95 TTFT |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16,384 | 8 | 8 | 131,072 | 560.55 | 501.32 | 5.91 s |
| 16,384 | 16 | 16 | 262,144 | 584.82 | 548.93 | 11.93 s |
| 32,768 | 8 | 8 | 262,144 | 284.89 | 253.83 | 12.83 s |
| 32,768 | 16 | 16 | 524,288 | 307.16 | 287.86 | 25.91 s |
| 65,536 | 8 | 8 | 524,288 | 144.57 | 127.42 | 29.71 s |
| 65,536 | 16 | 11 | 720,896 | 133.90 | 126.28 | 62.52 s |

For 64K prompts, doubling arrivals from eight to 16 roughly doubled tail
TTFT while aggregate output throughput stayed flat. The 16-arrival test
establishes overlap for 11 populated contexts. The deployment's 32-sequence
scheduling limit is only an upper bound on actively decoding long sessions.

### Full-window concurrent arrivals

These uncached cases reserved 256 output tokens per request. Each shape ran
once. All requests completed with zero scheduler preemptions.

| Total tokens per request | Concurrent arrivals | Peak decode overlap | p95 TTFT | Workload wall time |
| ---: | ---: | ---: | ---: | ---: |
| 262,144 | 1 | 1 | 28.78 s | 29.47 s |
| 262,144 | 2 | 2 | 54.23 s | 54.91 s |
| 262,144 | 3 | 2 | 83.37 s | 84.74 s |
| 524,288 | 1 | 1 | 87.30 s | 88.22 s |
| 524,288 | 2 | 1 | 175.19 s | 176.15 s |
| 524,288 | 3 | 1 | 263.10 s | 264.90 s |

The two 262K streams overlapped for about 0.16 s. Scheduler-running counts
also include requests with partially populated KV. The 512K bursts decoded
one request at a time. Longer decode overlap and short-request latency need
the separate mixed and scheduling tests.

The matched no-speculation run overlapped two 262K streams for 4.14 s and
two 512K streams for 5.66 s. Its 512K pair completed in 183.27 s with zero
preemptions. Disabling speculation offers a measured option for two active
512K contexts. The control passed the two-clue retrieval checks at both
context ceilings.

### Mixed-context and burst workloads

All 62 requests in the six uncached workloads completed with no scheduler
preemptions. Each workload ran once with 256 output tokens per request. ITL
is estimated from streamed chunks, which can carry multiple tokens.

| Workload | Completed | Peak decode overlap | p95 TTFT | p95 estimated ITL |
| --- | ---: | ---: | ---: | ---: |
| 256K + eight 4K requests | 9/9 | 8 | 31.45 s | 295 ms |
| Two 128K + four 32K requests | 6/6 | 5 | 27.15 s | 178 ms |
| 512K + four 4K requests | 5/5 | 4 | 89.98 s | 234 ms |
| Eight mixed-length sessions | 8/8 | 8 | 14.71 s | 88 ms |
| Sixteen mixed-length sessions | 16/16 | 10 | 27.49 s | 131 ms |
| Short bursts during long decode | 18/18 | 18 | 13.07 s | 43 ms |

The 256K request overlapped seven short requests. In the 512K case, the
four short requests finished before the long request emitted its first
token. Short-request p95 TTFT was 1.11 s, and p95 completion was 46.11 s.
Both short bursts submitted during long decode had short-request p95 TTFT
above eight seconds. Prompt arrival order can vary for requests submitted
together. The overlap measures what happened during each run.

### Adaptive long prefill

The adaptive scheduler used `--long-prefill-token-threshold 2048` and
`--long-prefill-token-threshold-adaptive` under the same BF16 DSpark
profile. All 38 requests completed without preemptions. Each scheduling
policy ran each workload once. The fixed scheduler had higher aggregate
decode throughput and lower workload p95 completion time in all four.

| Matched workload | Fixed decode tok/s | Adaptive decode tok/s | Fixed p95 completion | Adaptive p95 completion |
| --- | ---: | ---: | ---: | ---: |
| 256K + eight 4K | 73.32 | 49.57 | 32.22 s | 46.81 s |
| Two 128K + four 32K | 57.65 | 49.09 | 28.36 s | 36.34 s |
| 512K + four 4K | 14.10 | 11.85 | 90.90 s | 107.90 s |
| Short bursts during long decode | 275.84 | 177.68 | 19.44 s | 32.38 s |

For two equal 262,144-total-token requests, adaptive prefill achieved
3.84 s of uncached decode overlap, with 261,120 input and 1,024 generated
tokens per stream. After separately priming both inputs, the same workload
overlapped for 3.86 s and hit 522,112 of 522,240 prompt tokens. Its p95 TTFT
fell from 57.76 s uncached to 0.473 s after priming. The earlier fixed
scheduler capacity run used 256 output tokens, so its decode overlap is a
separate workload result.

## Throughput at up to 64 concurrent requests

Both profiles used 262,144 total tokens per request, BF16 target KV, a
64-sequence scheduling ceiling, and an 8,192-token prefill budget. The
adaptive DSpark run used 0.93 GPU-memory utilization and a 7/4/0 draft
schedule. No-speculation used 0.95 GPU-memory utilization. The sampled
chat templates produced actual inputs of about 771 and 2,913 tokens.
Every request used the 768-token output budget. Medians use three batches
per case.

| Actual input | Arrivals | Adaptive DSpark decode tok/s | No-spec decode tok/s | Adaptive p95 completion | No-spec p95 completion |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 771 | 16 | 1,281.10 | 955.07 | 9.76 s | 13.03 s |
| 771 | 32 | 1,920.07 | 1,392.44 | 12.98 s | 17.79 s |
| 771 | 64 | 1,980.36 | 2,013.27 | 24.97 s | 24.60 s |
| 2,913 | 16 | 1,094.96 | 830.89 | 11.47 s | 15.02 s |
| 2,913 | 32 | 1,317.46 | 998.25 | 18.79 s | 24.83 s |
| 2,913 | 64 | 1,502.71 | 1,508.72 | 32.89 s | 32.82 s |

Both profiles completed 726/726 requests across 30 measured batches each,
with full observed decode overlap and zero scheduler preemptions.
At 64 arrivals, no speculation had median p95 TTFT of 2.05 s for the 771-token
inputs and 7.66 s for the 2,913-token inputs. Adaptive DSpark measured
2.30 s and 7.74 s respectively. Median p95 estimated inter-token latency
was 32 ms and 35 ms for both methods in those cases. Sampled peak memory
at 64 arrivals was 89,515 MiB with adaptive DSpark and 92,427 MiB with no
speculation. Startup KV estimates were 66.76 GiB and 644,544 logical tokens
for adaptive DSpark, and 69.92 GiB and 781,851 logical tokens for no speculation.

The `high-throughput.env` profile uses the no-speculation settings for a
sustained 64-arrival workload. Adaptive DSpark was faster in every measured
case with 1–32 arrivals, gaining 32–38% at 16 and 32. The tested adaptive
vLLM configuration uses the following speculative config with the same
context, batch budget, and scheduling ceiling as the throughput profile,
and adjusts `--gpu-memory-utilization` to `0.93`.

```json
{"method":"dspark","num_speculative_tokens":7,"draft_sample_method":"probabilistic","num_speculative_tokens_per_batch_size":[[1,8,7],[9,32,4],[33,64,0]]}
```

The settings changed together, so this comparison measures two complete
profiles. The baseline's memory fraction is appropriate for a dedicated GPU.

## Optional FP8 target KV

The FP8 screen kept the official target weights and the DSpark draft's BF16
KV cache. It used `fp8_e4m3` for target KV, 0.90 GPU-memory utilization,
32 scheduled sequences, and 8,192 batched tokens. The engine assigned the
same 63.89 GiB budget and reported 1,351,427 logical tokens, a 47.3% increase
over the BF16 startup estimate. Its 524,288-token capacity ratio was 2.58×.

| Input tokens | Arrivals | Median decode tok/s | Wall output tok/s | Median p95 TTFT | Peak decode overlap |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 4,096 | 1 | 560.04 | 461.01 | 198 ms | 1 |
| 4,096 | 8 | 1,332.82 | 1,213.63 | 1.44 s | 8 |
| 32,768 | 1 | 521.67 | 193.48 | 1.67 s | 1 |
| 32,768 | 8 | 292.49 | 258.41 | 13.39 s | 8 |
| 131,072 | 1 | 309.93 | 43.31 | 10.17 s | 1 |
| 131,072 | 8 | 53.75 | 47.31 | 84.45 s | 6 |

All 81 FP8 screen requests completed with zero preemptions. The exact
32,768-input, eight-arrival BF16 shape measured 284.89 decode tok/s and
12.83 s median p95 TTFT. The FP8 benefit at that shape was small. The
131,072-input FP8 shape had substantial prefill and queue latency.

Both precisions decoded the uncached 512K pair one stream at a time, with
zero preemptions. Workload wall time was 199.22 s with FP8 and 176.15 s with
BF16. A single FP8 512K request took 99.82 s end to end. These results
qualify the engine's capacity ratio with observed cold-request behavior.
The FP8 profile also passed both two-clue retrieval checks. It generated
436 tokens with 261,084 input tokens and 385 with 523,156 input tokens. The
short obscure-knowledge fixture reached its generation limit with both KV
precisions. This suite measures the selected fixtures and exact long prompts.

The separately primed 512K pair produced `1,047,808` cached prompt-token
hits across two distinct prefixes. Both requests decoded together, with
zero preemptions, 1.02 s p95 TTFT, and 2.40 s wall time after priming. The
vision suite passed all 13 checks, including parallel calls after image
analysis, structured output, and streaming. The target accepted 387 of
1,967 image-request drafts. This is the use case for the optional
`long-context-fp8.env` profile.

## Source-built wheel inventory

The RunPod source build emitted `vllm 0.35.0+inkling.sm120` with wheel SHA-256
`50dd1da48bb423b1a40b60689f70c011d27fd064e043fb765da81f2e885bbfa7`.
An isolated environment imported that wheel and confirmed compute capability
12.0 on the RTX PRO 6000. `cuobjdump` reported `sm_120` in the main and MoE
native extensions. See [the wheel check](../benchmarks/results/rtx6000-2026-12-09/native-source-wheel.txt).
That native build retained the bundled FlashAttention 3 extension. The clean
Docker build selects the SM120-only package variant and omits it.

The independent GitHub checkout built Docker image config
`sha256:e63bb88224e17a7ea0c35e92952fdc232582661545cf85225653b355394790e0`
from commit `3bf5187b7b85058894136066ced898af6601d0e2`. Its installed wheel SHA-256
is `2dd34a2638a337a49fb743ffef42653cfb74fb2e31e690af1d9285758bf40ddf`.
The packaged wheel contained FlashAttention 2 and omitted FlashAttention 3.
The three packaged DFlash2 modules matched Git after normalizing Windows
checkout line endings. The [source verification record](../benchmarks/results/rtx6000-2026-12-09/docker-source-files.json)
includes the raw and normalized file hashes.

### Exact image on the RTX PRO 6000

The build host exported the image identified above. The RunPod receiver
verified the 27,105,529,344-byte archive and all ordered layers before
starting the image through uDocker P2. The image's installed native
extension imported successfully on compute capability 12.0. Both
configurations launched using the image entrypoint and the offline
model store. Both completed full and piecewise CUDA graph capture.
[Image inventory](../benchmarks/results/rtx6000-2026-12-09/oci-image-inventory.txt)

| Drafter | Strict vision and API checks | Isolated image accepts / drafts | Long vision input | Long retrieval input + output |
| --- | ---: | ---: | ---: | ---: |
| DSpark k=7 | 13/13 | 415 / 2,044 | 192,640 | 261,084 + 313 |
| DFlash2 k=7 | 13/13 | 459 / 1,729 | 192,640 | 261,084 + 313 |

Both retrieved the two clues and passed the image-order, OCR,
parallel-tool, structured-output, and streaming checks. The same
obscure-knowledge question reached its output cap. These image checks
establish runtime compatibility on SM120. Native RunPod runs provide the
performance measurements above and below. The independent Docker host
validated Compose's GPU reservation with an RTX 4090 probe. Full Compose
orchestration for the serving image remains unverified on the RTX PRO 6000.

## Sampled chat and quality on the source-built wheel

The same RunPod-built wheel served all three arms, with BF16 KV, 0.85
GPU-memory utilization, 262,144 total tokens, 16 scheduled sequences, and
8,192 batched tokens. The target used FlashAttention 2. DSpark and DFlash2
used seven draft positions with probabilistic sampling. DFlash2's draft
used Triton attention. Each chat case had two warmups and three measured
batches at temperature 0.7, top-p 0.95, and low reasoning effort. The
requested 1K and 4K sizes are nominal. Median actual input ranged from
769–772 and 2,911–2,914 tokens across shapes.

| Nominal prompt | Arrivals | No-spec decode tok/s | DSpark decode tok/s | DFlash2 decode tok/s |
| ---: | ---: | ---: | ---: | ---: |
| 1K | 1 | 153.78 | 198.86 | 301.93 |
| 1K | 8 | 419.21 | 703.73 | 846.36 |
| 1K | 16 | 655.06 | 923.60 | 1,262.87 |
| 4K | 1 | 154.32 | 232.51 | 278.15 |
| 4K | 8 | 396.96 | 665.66 | 724.97 |
| 4K | 16 | 556.44 | 933.40 | 1,103.65 |

Each arm completed 150/150 requests with zero preemptions. Five baseline
replies, one DSpark reply, and six DFlash2 replies reached the 1,536-token
limit. DFlash2 gained 83–102% in aggregate at 8 and 16 arrivals over the
baseline, and 80–96% at one arrival. It led DSpark by 9–52% across the six
shapes and had lower p95 end-to-end latency in each. DFlash2 reserved
58.98 GiB for shared BF16 KV, equivalent to 643,873 logical tokens in this
run's cache groups. The uncached 256K-plus-eight-short case served all nine
requests, with eight overlapping decode streams, zero preemptions, and
28.87 s p95 TTFT.

All three arms passed 13/13 strict vision and API checks. Those included
a 192,640-input image request, parallel tools, structured output,
streaming, and reasoning parsing. Both drafters produced the same 706-token
isolated image answer and reasoning fields as the control. This fixture took
5.056 s without speculation, 3.573 s with DSpark, and 2.968 s with DFlash2.
DSpark accepted 415/2,044 drafts and DFlash2 accepted 459/1,729.

All three arms retrieved both clues with 261,084 input tokens and room for
generation. The same obscure-knowledge fixture reached its 1,024-output
limit in all arms, giving each 5/6 text fixture passes. All arms scored
2/24 exact on the pinned SimpleQA Verified subset, with 16 abstentions, one
truncated response, and zero request errors. This is a small regression
screen with low absolute factuality scores.

The single-prompt distribution screen used 256 sampled 12-token continuations
per arm, disjoint seed ranges, and 999 permutations per generated position
2–12. The minimum nominal p-value was 0.172 for DSpark and 0.060 for DFlash2.
Both used active speculation, with 1,480/11,088 and 1,807/9,632 accepted
drafts respectively. This test detected no shift on that prompt and only
resolves changes large enough for its sample.

DFlash2 is the balanced Compose default. DSpark remains available in its
own profile and backs the separately measured 512K profiles. The baseline,
drafter, and mixed-workload JSONL files under the
[run directory](../benchmarks/results/rtx6000-2026-12-09/) preserve raw events
and timings. The [CSV](../benchmarks/results/rtx6000-2026-12-09/summary.csv)
includes per-request throughput, p50/p95 latency, end-to-end throughput,
request rates, and GPU power and memory samples.

### Small batches and backend selection

With the low-latency settings of four sequences and 4,096 batched tokens,
DFlash2 delivered 302.75 and 277.53 decode tok/s on single-stream 1K and
4K cases. Median TTFT was 68 ms and 158 ms. The four-arrival cases measured
529.99 and 354.20 aggregate decode tok/s and around 3 s p95 TTFT.
All 30 requests completed without preemptions. Single-stream decode was
close to the balanced configuration, so the primary benefit of this
profile is the tighter scheduling limit.

The DSpark run with a FlashInfer attention override still reported
FlashAttention 2 for the target and draft text attention. It used FlashInfer
for top-k and top-p sampling. Its minor throughput differences across
1K and 4K cases do not isolate the effect of changing the attention kernel.
[Backend inventory](../benchmarks/results/rtx6000-2026-12-09/attention-backend-validation.txt)

## Experimental CTA planner bucketing

This A/B used eager execution, BF16 KV, one request at a time, and no
speculation. Each variant served the same eight distinct prompt lengths
twice with separate fresh Triton and Inductor caches. All 32 requests
completed without prefix hits. The bucketed arm substituted the planner
logic from the upstream change in a source copy of the release runtime.
[vLLM CTA planner change](https://github.com/vllm-project/vllm/pull/69288)

| Measurement | Exact planner | Power-of-two buckets |
| --- | ---: | ---: |
| First-pass median TTFT | 3.192 s | 0.262 s |
| First-pass p95 TTFT | 10.939 s | 11.065 s |
| First-pass weighted prefill | 729 tok/s | 1,356 tok/s |
| Immediate-repeat median TTFT | 0.149 s | 0.154 s |
| Immediate-repeat weighted prefill | 22,143 tok/s | 22,168 tok/s |
| Peak sampled GPU memory | 82,013 MiB | 80,941 MiB |

The 1,001-token shape triggered about 14.5 seconds of initial compilation
in both variants. Bucketing let nearby lengths reuse compiled kernels.
It improved first-pass median latency in this sequence, while warm prefill
and the cold tail were similar. The experimental source branch preserves
the change for a separate image build and regression run.
[Experimental source branch](https://github.com/JasonKrentsel/vllm-inkling-optimization/tree/inkling-cta-bucket)

## External reference

The [Hugging Face hillclimb](https://huggingface.co/blog/inkling-2-mini-inference-hillclimb)
published RTX PRO 6000 single-stream decode at 157 tok/s without speculation
and 190.6 tok/s with DSpark k=7 and probabilistic sampling. Its eight-user
aggregate was 638 and 716 tok/s, respectively. Those measurements use the
authors' workloads and pinned nightly, with a different build and sampling
setup from this screen.
