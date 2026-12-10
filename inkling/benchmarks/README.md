# Inkling 2 Mini endpoint benchmarks

Run on an isolated, ready vLLM endpoint using Python 3.10 or newer. The scripts use the standard library and require access to `/metrics`. Set `INKLING_API_KEY` if endpoint authentication is enabled. When collecting GPU telemetry, run the client on the serving host and pass `--local-gpu-telemetry`.

```sh
python inkling/benchmarks/run_benchmarks.py --label dspark-7-bf16 \
  --run-id dspark-7-bf16-screen-1 --output results/dspark-7-bf16-screen.jsonl \
  --prompt-lengths 1024 16384 65536 --concurrency 1 8 16 --local-gpu-telemetry
```

Record the server commit, image digest, model and drafter revisions, complete launcher arguments, and GPU inventory alongside each file. Use the same prompts, sampling settings, and arrival schedules when changing server configurations. The default screen repeats each combination three times after warmup. It builds exact input lengths from the serving tokenizer and sends pretokenized requests with 512 output tokens. The synthetic prompts use document analysis, reasoning, and coding instructions. Speculative decoding uses ordinary nonzero-temperature sampling. Quality and multimodal checks use a separate suite.

Add `--chat` to use the chat API and honor natural stop tokens. The default
chat tasks ask for bounded prose and code. For a matched interactive screen,
use `--chat --reasoning-effort low --output-tokens 1536` and report the observed
stop and length-limit counts. `--chat-style detailed` reproduces the initial
open-ended chat prompts. Requested input lengths are approximate. Response
usage records the actual token counts. Report chat and fixed-length results
separately because generation length and acceptance can differ.

Use `agent_workloads.py` for multi-turn coding, document retrieval, image
understanding, and short requests in the same workload. This example runs
the 64K mixed traffic benchmark with three coding agents and two waves of
short requests. The client counts include requests waiting for a scheduler slot.

```sh
python inkling/benchmarks/agent_workloads.py --label balanced \
  --run-id balanced-heavy-mix --output results/balanced-heavy-mix.jsonl \
  --workloads mixed --document-context 65536 --mixed-clients 8 12 16 \
  --burst-delays 0.10 0.25

python inkling/benchmarks/summarize_agent_workloads.py results/balanced-heavy-mix.jsonl
```

[Benchmark report and raw data](results/rtx6000-2026-12-10-hillclimb/REPORT.md)

When describing a 262,144-token request, reserve generation headroom with `--length-includes-output`. A run with `--prompt-lengths 262144 --output-tokens 512 --length-includes-output` sends 261,632 input tokens. The `--mixed` option selects representative arrival patterns. Use different `--run-id` values for uncached and cached runs. `--cache cached` primes each isolated prefix. Large priming sets can evict earlier prefixes. Confirm cache-hit deltas before treating a case as fully cached.

```sh
python inkling/benchmarks/run_benchmarks.py --label dspark-7-bf16 \
  --run-id dspark-7-bf16-mixed-1 --output results/dspark-7-bf16-mixed.jsonl \
  --length-includes-output --mixed 256k-plus-short 128k-plus-32k agents-8 decode-burst

python inkling/benchmarks/smoke.py --expect-speculation --output results/dspark-vision.json

python inkling/benchmarks/quality.py --context-limits 262144 524288 \
  --output results/dspark-quality.jsonl
```

Run the same smoke command with `--expect-speculation` for DFlash2. Run it without that flag against the baseline. The smoke test uses generated images whose answers change when image order changes. With speculation expected, the isolated image response must both propose and accept draft tokens. Adjust `--filler-paragraphs` and use reported prompt usage to validate image requests at larger context lengths.

The text quality checks preserve their exact samples in source. The long-context check uses the chat tokenizer to approach each requested context limit with output room and distributes retrieval clues and distractors through the prompt. Only request context sizes configured on this server. The short fixtures and synthetic document cover regressions and do not measure general model quality.

Run `python inkling/benchmarks/simpleqa.py --output results/simpleqa.jsonl`
for a 24-question factuality screen with deterministic exact-match grading.
The [fixture notice](fixtures/simpleqa-verified-NOTICE.md) records the dataset
revision, license, sample selection, and how this evaluation is scored.

Capture the no-speculation token samples first. Give each drafter a disjoint
seed range and pass the baseline file to compare generated positions 2–12.
The permutation tests screen one prompt for distribution shifts. Assess the
eleven comparisons together and use the saved draft counters to confirm that
speculation actually ran.

```sh
python inkling/benchmarks/sampling.py --output results/baseline-samples.json
python inkling/benchmarks/sampling.py --seed-offset 100000 \
  --reference results/baseline-samples.json --output results/dspark-samples.json
```

Each benchmark result contains raw stream-event times and token counts, API usage, the test request schedule, Prometheus counter deltas, and best-effort GPU samples. End-to-end throughput divides successful token counts by workload wall time. Decode-window throughput excludes tokens delivered in each first stream event. The inter-token estimate divides chunk gaps by the number of tokens in each arriving chunk. A speculative server can deliver several tokens in one chunk. Keep raw event gaps next to the estimate when reporting latency. `prefill_tokens_per_s_sum_of_request_times` uses engine histogram sums and describes aggregate work divided by summed per-request times. For multi-request workloads those times can overlap. Use end-to-end input throughput for wall-clock throughput.

GPU memory, power, and utilization peaks are sampled. Request overlap shows simultaneous client-visible decode streams, and the server's cache utilization and preemption deltas are captured separately. Confirm the configured GPU cache capacity and any CPU offloading from startup logs before classifying a workload as GPU-resident. The benchmark cannot recover kernel timings, image encoder timing, or live cache capacity from client timing alone.

Create a CSV of per-case medians, decode variability, completion counts, and
GPU statistics from a directory of raw result files.

```sh
python inkling/benchmarks/summarize.py results --output results/summary.csv
```
