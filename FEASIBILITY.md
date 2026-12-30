# Feasibility

Checked 9 Dec 2026 on an Apple M4 Pro (14 cores, 48 GB unified memory, MPS), macOS 26.7.3.

## Tools and versions

- Python 3.12.13 in a uv 0.11.31 environment: `environment/pyproject.toml`, lockfile `environment/uv.lock` (sha256 4e98590ebfe4d21bf39739e92621098c1beba8ab267e776c16603faa814b00c2). Pins: torch 2.8.0, transformers 4.56.2, safetensors 0.6.2, numpy 2.2.6, scipy 1.15.3, scikit-learn 1.7.2, math-verify 0.8.0, spaCy 3.8.7 with en_core_web_sm 3.8.0 (release wheel URL pinned in pyproject), click 8.2.1, pytest 8.4.2.
- Ollama 0.32.1 serving qwen2.5:7b-instruct-q4_K_M (7.6B parameters, Q4_K_M, context 32,768), bound to 127.0.0.1.

## Install commands used

```
cd environment
uv lock --python 3.12
uv sync --python 3.12
```

`click` was missing from spaCy's resolved dependencies on the first sync (`ModuleNotFoundError: No module named 'click'`); it is pinned explicitly.

## Pinned inputs

| Input | Source and revision | sha256 |
|---|---|---|
| Model weights, 3,554,214,621 bytes | deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B @ ad9f0ae0864d7fbcd1cd905e3c6c5b069cc8b562, model.safetensors | 58858233513d76b8703e72eed6ce16807b523328188e13329257fb9594462945 (Hugging Face linked ETag; local check in the dev log) |
| Tokenizer and config | same revision: config.json, tokenizer.json, tokenizer_config.json, generation_config.json | stored under cache/models |
| MATH-500 traces | released file DeepSeek-R1-Distill-Qwen-1.5B_math_500_rollout_temperature0.6.jsonl, repository commit 309d790fca62796c9149ec4a65fa295847d49954 | b366d3a18223b760deb64acda6596bcf8d071fad730c4c4a6071e5da597d2e9b |
| Released MATH probe (pickle, deleted after conversion) | probe archive from the repository README, member DeepSeek-R1-Distill-Qwen-1.5B_math-train_best_probe-hs16-bs64-lr0.001-wd0.01-alpha2.0-thres0.5-s42.pt | fb444ea7dde3ceb39f557668d14231b529a5a48cb12c80781be4d68f4b3fbd56 |
| Same probe as safetensors | converted with `torch.load(weights_only=True)`, every tensor checked equal in dtype and shape | 57a9180afe0dc23455e01d320e1efcb02e6d8fcd7a6604ac2918bf6fd2fe53e4 |

The probe holds hidden.weight [16, 1536], hidden.bias [16], output.weight [1, 16], output.bias [1], all float32, plus pos_weight_from_train 0.4744 (negatives over positives in training, which implies 67.8% positive training chunks; Table 4 gives 68.46%).

Model weights, the probe and the traces stay outside the public package (shared cache and private/). The traces and the probe have no license.

## Preflight results

- `torch.backends.mps.is_available()`: True.
- Test suite: 22 tests (metrics against scikit-learn, chunking and merge rules, judge parsing, prefix planning, probe arithmetic, runner refusals). One test failed on the first run and exposed a fact about the released chunker: spaCy splits "double-check" into three tokens, so the one-token pattern for that keyword never fires, in the released script and here. The test now asserts that behaviour.
- Chunking all 500 traces with the tokenizer-only matcher: 28 s, 21,754 raw chunks (median 13.5 per trace, 90th percentile 111, maximum 1,672). 11 of 500 traces never close the think block and hold 4,703 of the raw chunks; the 1,672-chunk trace repeats one 21-character paragraph.
- Judge latency, measured with other packages sharing the machine: 1.5 to 8.7 s for one chunk; 7.1 s for one window of 25 chunk endings after the output was limited to chunks that reach a result. A first per-chunk timing of 24 to 124 s was caused by Ollama reloading the model between requests with different context sizes; all calls now use a 32,768-token context.
- Bandwidth: the model download ran at about 0.3 MB/s on one connection with other packages downloading; eight parallel range requests reached about 1.2 to 3 MB/s.

## Design changes forced by feasibility

- Per-chunk judging of 21,754 chunks at 2 to 9 s each would take 12 to 54 hours. Labels are made per trace in windows of 25 chunk endings (500 characters each), consecutive identical chunks shown once. The development slice then measured 757 s for 12 traces (25 windows, about 30 s per window under contention), which scales to about 9.7 hours for all 500 traces.
- The 7B judge's own correctness verdicts were wrong on at least 4 of 13 results in one timed window of the first prompt version (it marked three values of an auxiliary quantity y and the number 0.00473 as matching the reference answer 13535), so math-verify decides correctness whenever it can parse both sides.
- Feature extraction runs one forward pass per trace in 1,024-token blocks with a key-value cache, so attention memory stays bounded for the longest traces (up to about 32K tokens). Measured on the 12-trace development slice: 131 s (longest prefix 16,324 tokens, no prefix needed its own pass), so about 1.5 hours for 500 traces.
