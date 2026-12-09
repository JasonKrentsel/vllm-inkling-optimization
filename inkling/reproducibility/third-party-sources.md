# Inkling sources and model artifacts

The [model manifest](model-manifest.json) pins the official Thinking Machines Lab target and its bundled DSpark weights, plus the Inco AI DFlash2 draft. It covers the weights and the tokenizer, image processor, generation, quantization, and chat-template files used with them. Both model cards declare Apache-2.0. Thinking Machines Lab also publishes a [model acceptable use policy](https://thinkingmachines.ai/model-acceptable-use-policy/).

The SHA-256 values for large Git LFS files come from Hugging Face's tree API at the pinned revisions. The remaining values were computed from the resolved file bytes and checked against the tree's file sizes. The download utility independently checks every file's size and SHA-256 before publishing it locally. The manifest describes the model artifacts and their identity. Inference behavior, including vision with speculation enabled, requires GPU validation.

At the time of review, the official repository's head was `fcd43a4241eb71e9f56f5f4d4bb125438cc613d9`. Its file tree differs from the benchmark revision only in the model card and an added evaluation YAML file. The manifest retains the benchmark revision to align the build with the published reference.

| Source | Revision reviewed | Role |
| --- | --- | --- |
| [Thinking Machines Lab checkpoint](https://huggingface.co/thinkingmachines/Inkling-2-Mini/tree/7a67ae2314b44ef05c87fd1d4d311c58aaeb18f6) | `7a67ae2314b44ef05c87fd1d4d311c58aaeb18f6` | Official target with bundled DSpark drafter, tokenizer, and vision processor |
| [Inco AI DFlash2 checkpoint](https://huggingface.co/incoai/Inkling-2-Mini-DFlash2/tree/4f9088ea66c21f2b99ed657d1941c306b03e84d2) | `4f9088ea66c21f2b99ed657d1941c306b03e84d2` | Apache-2.0 BF16 draft trained with eight positions per block |
| [Hugging Face inference hill climb](https://github.com/NielsRogge/inkling-2-mini-hillclimb/tree/46f7a9894842858c8dd797063c64ef798cba43d8) | `46f7a9894842858c8dd797063c64ef798cba43d8` | Reference RTX PRO 6000 DSpark benchmark at upstream vLLM `f2f9edcac30d128bc090a3c032e4ba125716a641` |
| [Local Model Works](https://github.com/jj-link/local-model-works/tree/7594e9c77c24c4417c3949efa6194a55599d10e6) | `7594e9c77c24c4417c3949efa6194a55599d10e6` | Older container's SM120 DSpark compatibility workaround |
| [MiaAI Lab TensorFold recipe](https://github.com/MiaAI-Lab/Inkling-2-Mini-RTX-PRO-6000-TensorFold/tree/43aa991e943862881d1c68549bb3be52c5966210) | `43aa991e943862881d1c68549bb3be52c5966210` | Apache-2.0 reference for alternative engine and SM120 kernels |
| [DGX Spark DFlash2 recipe](https://github.com/tonyd2wild/Inkling-2-Mini-NVFP4-DGX-Spark/tree/2fe0eb57429013c0ccb1c6535339ae61a9e44d9a) | `2fe0eb57429013c0ccb1c6535339ae61a9e44d9a` | MIT recipe, vLLM compatibility changes, and text-only GB10 performance reference |
| [vLLM SM120 issue](https://github.com/vllm-project/vllm/issues/69081) and [proposed KV writer](https://github.com/vllm-project/vllm/pull/69096) | Issues and patch discussion | The launch-day image lacked the architecture-specific DSpark cache-write kernel |

## Preserve the model files

From the repository root, run the utility in a Python 3.11 or newer environment.

```sh
python inkling/scripts/model_artifacts.py fetch --root /path/to/model-store
python inkling/scripts/model_artifacts.py verify --root /path/to/model-store
```

Copy the verified model-store directory, including its revision subdirectories, to storage you control. Keep the manifest with that copy. Run `verify` with the archive root after restoring it. The verifier uses local SHA-256 checks and can run with the network disabled. `--role target` fetches or verifies only the target plus its bundled DSpark drafter. `--role draft` selects the separate DFlash2 draft. The `path` command prints the selected local revision directory for a launcher.

Pins guard against changes to the bytes served by Hugging Face. Preserve a verified copy to protect against removal or loss of access to the hosted files.
