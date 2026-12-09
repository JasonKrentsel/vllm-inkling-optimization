# Official checkpoint precision

The table describes the pinned target's `hf_quant_config.json` and the dtype and byte ranges in the target and draft safetensors headers. Hugging Face returned the headers via HTTP range requests. Runtime kernel precision, KV-cache dtype, and dynamic activation handling depend on the chosen vLLM execution path and require separate measurement.

| Component | Stored weights | Activation or output contract |
| --- | --- | --- |
| MoE experts, physical layers 0–19 | NVFP4 E2M1 packed in uint8, with 1×16 weight blocks and amax-denominator scaling | NVFP4 E2M1 with 16-value blocks, per-token amax, E4M3 scales, nearest rounding, and four-over-six MAE scale selection |
| MoE experts, physical layers 20–23 | MXFP8 E4M3 with 32×32 weight blocks | MXFP8 E4M3 with 32-value blocks, UE8M0 scales, and nearest rounding |
| Attention projections, causal convolutions, most normalization, token embeddings, and most router and loop-controller weights | BF16 | The configuration declares BF16 and no required activation quantization for this group. Attention kernel accumulation and KV storage need their own audit. |
| Residual attention queries, cross-pass queries, and router gate biases | FP32 | FP32, with no required activation quantization |
| Text output projection | BF16 | BF16 compute contract with FP32 forward output |
| Vision tower and its input/output projections | BF16 | Weight tensor bytes total 636,512,256, approximately 0.593 GiB |
| Bundled DSpark draft | BF16 for all 54 tensors | 635,795,744 tensor bytes, approximately 0.592 GiB |
| Separate Inco AI DFlash2 draft | BF16 for every stored tensor | 989,966,848 tensor bytes, approximately 0.922 GiB |

The official target shard occupies approximately 18.18 GiB on disk. Projecting the total serving footprint requires adding loaded weights, runtime transformations, shared and draft KV pools, graph captures, workspaces, activations, and the multimedia caches. The shard sizes alone do not establish capacity.

The pinned [target revision](https://huggingface.co/thinkingmachines/Inkling-2-Mini/tree/7a67ae2314b44ef05c87fd1d4d311c58aaeb18f6) publishes the checkpoint quantization map. The pinned [DFlash2 revision](https://huggingface.co/incoai/Inkling-2-Mini-DFlash2/tree/4f9088ea66c21f2b99ed657d1941c306b03e84d2) declares BF16 for its separate draft.
