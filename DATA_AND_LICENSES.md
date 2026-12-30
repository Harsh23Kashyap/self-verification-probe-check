# Data and licences

| Item | Source | Licence | In this package |
|---|---|---|---|
| Study code (`src/`, `scripts/`, `validate/`, `tests/`, `website/` except `website/public/kit/`) | written for this study | MIT (`LICENSE`) | yes |
| DeepSeek-R1-Distill-Qwen-1.5B, revision ad9f0ae0864d7fbcd1cd905e3c6c5b069cc8b562 | huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B | MIT | no; downloaded into the shared cache, sha256 in `environment/README.md` |
| Judge model qwen2.5:7b-instruct-q4_K_M | Ollama library (Qwen2.5 7B Instruct) | Apache 2.0 per the Qwen2.5 7B Instruct model card (not re-checked in this package) | no; pulled into Ollama |
| Second judge model gemma2:9b-instruct-q4_K_M (AMENDMENT-9), digest in `AMENDMENT-9.md` | Ollama library (Gemma 2 9B Instruct) | Gemma Terms of Use per the model card (not re-checked in this package) | no; pulled into the shared Ollama store |
| Released MATH-train traces for this model (AMENDMENT-10, 1,000 completions), sha256 in `AMENDMENT-10.md` | same repository and commit as the MATH-500 traces | no licence file | no copy; the trace text in `results/a10-retrain-1/labels.jsonl` stays private like every labels file |
| Retrained probes (AMENDMENT-10, five seeds) | produced in this study (`results/a10-retrain-1/probes/`, arm ended 13 Dec with exit 0) | MIT, as study outputs | yes; added to `deployment/PUBLIC_ALLOWLIST.txt` on 13 Dec with `results/*/amendment-*.json`; the public release must be rebuilt to carry them |
| Trained question-only probes (AMENDMENT-12, five seeds) | produced in this study (`results/a12-question-probe-1/probes/`, arm ended 13 Dec with exit 0; trained on the stored end-of-question hidden states) | MIT, as study outputs | yes; added to `deployment/PUBLIC_ALLOWLIST.txt` on 13 Dec; the public release rebuilt on 13 Dec carries all five |
| Released MATH-500 traces for this model | github.com/AngelaZZZ-611/reasoning_models_probing, commit 309d790fca62796c9149ec4a65fa295847d49954 | no licence file | no copy of the trace file; the trace text is also held in `results/*/labels.jsonl` and `results/cohort-run-4.parked-labels.jsonl`, which stay private (`deployment/PRIVATE_FILES.md`) |
| Released MATH-train probe for this model | Google Drive archive linked from that repository, sha256 0d446821b0d8f2f1925bab747fe002dd3da09665bdd994f0c8c230df84a0ac31 | no licence | no; converted once to safetensors in the shared cache (sha256 in `environment/README.md`) |
| MATH-500 questions and reference answers | HuggingFaceH4/MATH-500, a subset of the MATH test set (Hendrycks et al. 2021) | MATH: MIT; the MATH-500 card states none | questions and answers appear in results files and on the site |
| Hidden-state features (`results/*/features/*.npz`), probe scores, analyses | produced in this study | MIT, as study outputs | yes |
| Judge-extracted intermediate answers shown on the site | produced in this study by the local judge, redacted by `website/build/project_data.py` | MIT, as study outputs | yes (short answers only, no trace text) |
| Python dependencies (torch, transformers, safetensors, huggingface-hub, numpy, scipy, scikit-learn, math-verify, spacy, en-core-web-sm, pytest, click) | PyPI and the spaCy model release, pinned in `environment/uv.lock` | their own licences | no; installed by `uv sync --frozen` |

No credentials are needed or read by any step. The paper's Gemini 2.0 Flash labels and its hidden states are not released and are not used.

Third-party files shipped with the site are listed in `THIRD_PARTY_NOTICES.md`.
