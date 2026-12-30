# Sources

All accessed 2026-12-09.

## Paper

- Zhang, Chen, Pan, Zhao, Panda, Li, He. "Reasoning Models Know When They're Right: Probing Hidden States for Self-Verification." arXiv:2504.05419v1 (7 Apr 2025), https://arxiv.org/abs/2504.05419v1. PDF sha256 c32a216f1eb0d49db8a1c6873e465b0a52e3c67fb15dc3961361cc6edf700504 (18 pages). arXiv source bundle https://arxiv.org/e-print/2504.05419v1, sha256 12e630f3fef4f338e32e2c4a97ba79755ad729e6a49b619dde9f00e4a8a9dbaf. License: arXiv non-exclusive distribution license (no open content license stated). Used for: full reading; exact bar heights of Figure 2 were read from the vector figure file in the source bundle.
- COLM 2025 camera-ready, https://openreview.net/forum?id=O6I0Av7683. Not fetched (OpenReview bot challenge, HTTP 403). Differences from arXiv v1 are unknown.

## Code and released artifacts

- https://github.com/AngelaZZZ-611/reasoning_models_probing, commit 309d790fca62796c9149ec4a65fa295847d49954 (14 May 2026). No LICENSE file. Kept in private/ only. Used for: reading the chunking, labeling, hidden-state extraction, probe training and evaluation code; the released CoTs in initial_cot/.
- Released probes, https://drive.usercontent.google.com/download?id=140GPBMca27-hAL5P8phK_jl2O9mReqo8 (linked from the repository README). Gzip tar, 2,745,815 bytes, sha256 0d446821b0d8f2f1925bab747fe002dd3da09665bdd994f0c8c230df84a0ac31, 24 PyTorch .pt files. No license. Listed, not opened or loaded.
- Answer grader inside the repository (math_eval_tools/math_grader.py, math_normalize.py). The normalizer's docstring says it is "largely copied from the Hendrycks' MATH release". Provenance of math_grader.py was not traced.

## Model and data

- deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B, https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B, revision ad9f0ae0864d7fbcd1cd905e3c6c5b069cc8b562. MIT license. Used for: tokenizer settings (tokenizer_config.json read); weights not yet downloaded.
- MATH, Hendrycks et al. 2021, https://github.com/hendrycks/math, MIT license (LICENSE read); Hugging Face copy EleutherAI/hendrycks_math, revision 21a5633873b6a120296cce3e2df9d5550074f4a3, MIT. Used for: training problems behind the released math-train CoTs.
- MATH-500, https://huggingface.co/datasets/HuggingFaceH4/MATH-500, revision 6e4ed1a2a79af7d8630a6b768ec859cb5af4d3be. No license field on the card; subset of the MIT-licensed MATH test set. Used for: the paper's MATH test set.

## Professor pages

- https://hhexiy.ai/ (homepage), https://hhexiy.ai/advising/, https://hhexiy.ai/publications/, https://hhexiy.ai/teaching/. Used for: candidate list and research interests.
- NYU Computer Science faculty listing, https://cs.nyu.edu/dynamic/people/faculty/. Used for: title.

## Candidate papers (metadata only)

- arXiv API records for 2504.05419, 2510.01367, 2604.22167, 2506.10949, 2510.02721, 2506.12913, 2412.04703, 2605.16787 (https://export.arxiv.org/api/query). Used for: author lists and versions in SELECTION.md.
- https://github.com/nicholaslourie/opda (Apache License 2.0, LICENSE read), https://github.com/rangell/LMTailRisk, https://github.com/yuehhanchen/monitoring-decomposition-attack (no LICENSE file found), https://huggingface.co/datasets/YuehHanChen/DecomposedHarm (CC-BY-4.0, gated), https://github.com/yulinchen99/unlearnability-rlvr (license not checked).

## Related work to check later

- Bulut, "It's the Problem, Not the Path: Budget and Difficulty Confounds in LLM Reasoning Trajectories", arXiv:2609.03436v1 (3 Sep 2026), https://arxiv.org/abs/2609.03436v1. It reports a trace-blind difficulty proxy at AUROC 0.873 on 192K DeepSeek-R1 generations and a pooled 0.849 for a reconstruction of a published early-window probe. This entry first recorded the abstract only; the full text was read later for the parts that cite this paper (GAP.md, IDEAS.md), and it states the within-problem test on this paper as a prediction without running it. Quote checked verbatim on 11 Dec 2026 against the v1 PDF (https://arxiv.org/pdf/2609.03436v1, sha256 e94931773063550a3e2c312ed452a1c50f636f0a006ef9a4b1b35b5513315daf), whose reference [45] is this paper: "Zhang et al. [45] probe intermediate-answer positions and their data contain within-trace label variance; our claim there is a falsifiable prediction: adding a question-only baseline and a within-problem evaluation will substantially shrink the reported gaps."
