# Pinned CMake source archives

The [source manifest](build-source-manifest.json) follows vLLM v0.35.0 at `4cc0dd4cb95e7cbe783e2532778520cfda95b914`. It identifies each CMake input by repository, exact Git commit, archive SHA-256, and byte size. For projects that use gitlinks, the manifest records the exact nested commits and their original paths. These are separate archives because GitHub's main source archives do not contain gitlink contents.

| Dependency | License in its archive |
| --- | --- |
| NVIDIA CUTLASS and the separate CUTLASS gitlinks | BSD-3-Clause |
| Triton kernels | MIT |
| vLLM FlashAttention and TML FA4 | BSD-3-Clause |
| FlashMLA, FlashKDA, DeepSelect, MSA, DeepGEMM, DeepJIT | MIT |

The source assembler collects the original `LICENSE` texts in `licenses/` so that deployment images can include third-party notices. Keep the original archives, including attribution and licenses, when archiving the build inputs.

The single-GPU SM120 build uses the CUDA FlashAttention CUTLASS gitlink. It omits FlashAttention's ROCm-only AITER and composable-kernel sources. FlashMLA and DeepSelect still provide source files for vLLM's CMake configuration, while their GPU kernels target SM90/SM100 or SM100 alone, respectively. Their CUTLASS gitlinks are unnecessary for an SM120-only build. The MSA CUTLASS gitlink is retained because the install rules copy its headers. FlashKDA and DeepGEMM have SM120 build paths.

Download the archives into storage you control and keep the exact bytes, filenames, and manifest together. The archive cache can be created or verified from a fresh checkout.

```sh
python inkling/scripts/fetch_build_sources.py --cache /path/to/inkling-sources
python inkling/scripts/fetch_build_sources.py --offline --cache /path/to/inkling-sources
```

For offline assembly, add `--destination /opt/inkling-sources` to the second command and source the resulting `build-sources.env` before running the build. For FlashAttention, pass `-DFETCHCONTENT_SOURCE_DIR_VLLM-FLASH-ATTN:PATH=$VLLM_FLASH_ATTN_SRC_DIR` via `CMAKE_ARGS` and unset `VLLM_FLASH_ATTN_SRC_DIR` before configuring. That uses the local source tree through CMake's FetchContent override and preserves the production install path, including the FA4 import rewrite. Configure and build with the network disabled to detect any unaccounted-for fetches.

A commit-addressed archive plus its hash prevents a silent change. Keeping a copy of the verified bytes protects the build against source removal and archive regeneration. CUDA base images, Python wheels, system packages, and model artifacts belong to their own manifests.
