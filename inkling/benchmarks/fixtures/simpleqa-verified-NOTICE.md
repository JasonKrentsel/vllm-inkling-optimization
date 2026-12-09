# SimpleQA Verified subset

The questions and gold answers in `simpleqa-verified.json` are verbatim rows from Google DeepMind and Google Research's [SimpleQA Verified dataset](https://huggingface.co/datasets/google/simpleqa-verified/tree/0dc97e0d28d8233463e005cdc4475cc2a13ba2dc). Its pinned dataset card declares the MIT license. The original SimpleQA dataset was released by OpenAI. The accompanying license text retains its copyright notice. Credit for SimpleQA Verified goes to Lukas Haas, Gal Yona, Giovanni D’Antonio, Sasha Goldshtein, and Dipanjan Das. [Technical report](https://arxiv.org/abs/2509.07968) · [Original license text](https://github.com/openai/simple-evals/blob/fea8034e549e4c1d98636acdfef9ed4a62925d10/LICENSE)

The 24 original row IDs are fixed in the fixture in evaluation order. They were screened for concise gold answers suitable for exact matching, with coverage across the dataset's topics. The source CSV SHA-256 is `b5db21155444763543fe31b67e7cf28ce2bb225742a5b889421c5f182e2f92f5`.

Run the local evaluator from the repository root.

```sh
python inkling/benchmarks/simpleqa.py --output simpleqa-exact.jsonl
```

The evaluator compares the final answer to the gold string after Unicode NFKC normalization, case folding, surrounding punctuation removal, and whitespace normalization. An abstention or truncated answer counts toward the denominator as a miss. Transport and API errors are recorded per item and suppress the aggregate accuracy. The official leaderboard uses the full 1,000-item dataset and an LLM grader with different metrics. This local score is useful for comparing runs of the fixed subset. [Official leaderboard](https://www.kaggle.com/benchmarks/deepmind/simpleqa-verified)
