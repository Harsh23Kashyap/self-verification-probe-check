# Environment setup on a fresh machine

Needs macOS on Apple silicon (MPS) or Linux with CUDA, uv 0.11 or later, Ollama 0.32 or later, about 9 GB of free disk.

1. Python environment:

   ```
   cd environment
   uv sync --frozen --python 3.12
   ```

2. Judge model, served locally on 127.0.0.1:11434:

   ```
   ollama pull qwen2.5:7b-instruct-q4_K_M
   ```

3. Reasoning model, pinned revision, into `cache/models/DeepSeek-R1-Distill-Qwen-1.5B-ad9f0ae/` (config.json, generation_config.json, tokenizer.json, tokenizer_config.json, model.safetensors) from
   `https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B/resolve/ad9f0ae0864d7fbcd1cd905e3c6c5b069cc8b562/<file>`.
   Check: `shasum -a 256 model.safetensors` must print 58858233513d76b8703e72eed6ce16807b523328188e13329257fb9594462945.

4. Released traces and probe (no license; for private use, not redistributed here):
   - `git clone https://github.com/AngelaZZZ-611/reasoning_models_probing` at commit 309d790fca62796c9149ec4a65fa295847d49954 into `private/src-clone/`; the file used is `initial_cot/DeepSeek-R1-Distill-Qwen-1.5B_math_500_rollout_temperature0.6.jsonl` (sha256 b366d3a18223b760deb64acda6596bcf8d071fad730c4c4a6071e5da597d2e9b).
   - The probe archive linked from that README; extract only the MATH-train probe for R1-Distill-Qwen-1.5B, load it with `torch.load(path, weights_only=True, map_location="cpu")`, save `state["model"]` with safetensors as `cache/models/reasoning-models-probing-probes/qwen1.5b-math-hs16-lr0.001-wd0.01-alpha2.0.safetensors` (sha256 57a9180afe0dc23455e01d320e1efcb02e6d8fcd7a6604ac2918bf6fd2fe53e4), then delete the pickle.

5. Tests: `environment/.venv/bin/python -m pytest -q tests` from the package root.

Paths are set in `scripts/common.py`. No credentials are needed or read.
