# Inkling inference changes

## vLLM source base

The fork starts at vLLM v0.35.0 commit
`4cc0dd4cb95e7cbe783e2532778520cfda95b914`. That release already includes the
official Inkling 2 Mini model, image encoder, reasoning and tool parsers, and
SM120 support. On the RTX PRO 6000, the native DSpark path loaded the bundled
draft and accepted tokens from both text and image requests. The launch-day
KV writer workaround can be retired for this base. [vLLM v0.35.0](https://github.com/vllm-project/vllm/releases/tag/v0.35.0) · [SM120 cache-writer discussion](https://github.com/vllm-project/vllm/pull/69096)

## DFlash2

The pinned Inco AI draft uses loop visits 5, 23, 41, and 48 as hidden-state
inputs. The fork translates those visit indices to vLLM's capture indices
and captures the final normalized state at visit 48. It applies the target's
shared input embedding normalization before drafting and soft-caps selector
logits after the learned correction. The drafter uses the existing DFlash
proposal and rejection-sampling machinery. For the pinned Inkling draft, the
launcher selects Triton attention and BF16 draft KV. The target image encoder
and multimodal positions follow the upstream Inkling path.

Both drafters use target hidden states and text-token draft inputs. The
native Inkling target encodes the images and applies image positions before
producing the states used for drafting and verification. The drafters'
startup warning about external multimodal embeddings describes their
draft input interface. Isolated vision counters confirm that both actively
proposed and accepted tokens on image requests. Image-order counterfactuals
and long image-plus-text requests check that target outputs depend on the
images.

In the matched release-runtime comparison, those changes raised acceptance
on the image fixture from zero to 26.5% and preserved the baseline completion
and reasoning fields. See the [benchmark report](BENCHMARKS.md) for the
fixed-output screen, draft-depth comparisons, and validation scope.
The generic DFlash2 model and speculator on the December 9 upstream
`main` snapshot still lacked these Inkling-specific changes. [Reviewed upstream commit](https://github.com/vllm-project/vllm/commit/6886c6a90947e96cc31fcfd68ad7c9e03e534612)

## Blackwell and quantization

- The image selects SM120 for the local source build. The official weights
  use NVFP4 and MXFP8 expert storage and a BF16 vision encoder. Startup logs
  record the backend selected for each component, including native SM12x
  FP4 kernels, CUTLASS, and FlashAttention. Older-architecture portable PTX
  can coexist with SM120-specific kernels in the same build.
- The SM120-only wheel omits the Hopper FlashAttention 3 extension. Its
  CMake target had 194 object files and no SM120 runtime path. FlashAttention
  2 and 4 remain available, and the regular vLLM build keeps its existing
  extension selection.
- The official checkpoint is the reference for drafter and KV comparisons.
  The measurements use its original weights. GGUF and MLX conversions from
  other runtimes use different loaders and execution paths, so they do not
  establish a faster native vLLM quantization. [Checkpoint precision audit](../reproducibility/checkpoint-precision.md) · [Model implementation and supported engines](https://huggingface.co/blog/inkling2mini)
- Upstream changes worth checking when rebasing include bucketing the
  non-TRT-LLM CTA planner, a native SM120 MXFP8 prefill path, and fusing the
  prefill controller. Evaluate cold and warm behavior and repeat the exact
  model quality fixtures before enabling a newer prefill implementation.
  [CTA planner](https://github.com/vllm-project/vllm/pull/69288) · [MXFP8 prefill](https://github.com/vllm-project/vllm/pull/70465) · [Fused controller](https://github.com/vllm-project/vllm/pull/70466)
- SGLang's Inkling implementation and TensorFold's Blackwell recipes were
  reviewed as alternative engine references. Their published results differ
  in workload, runtime, or hardware. [SGLang Inkling support](https://github.com/sgl-project/sglang/pull/51926) · [TensorFold RTX PRO 6000 recipe](https://github.com/MiaAI-Lab/Inkling-2-Mini-RTX-PRO-6000-TensorFold)

See [source attribution and exact model revisions](../reproducibility/third-party-sources.md)
and [reproducibility and maintenance](REPRODUCIBILITY.md).
