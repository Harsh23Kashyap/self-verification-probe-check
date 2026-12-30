# Paper selection: He He, New York University

Checked 2026-12-09. Candidates come from her official publication list (https://hhexiy.ai/publications/), 2023 and later. Author lists were checked against the arXiv API record of each paper. Her NYU affiliation was read from the first page of the chosen paper only; for the other candidates the affiliation is taken from her own publication list and was not read from each PDF.

Feasibility gate fields: authorship, access, artifact (code and its license), data (and its license), compute fit (CPU-only Apple laptop, free tools), scale (whether the effect can be shown at a size this laptop can run). Licenses were checked by fetching LICENSE, LICENSE.md and LICENSE.txt from the main and master branches through raw.githubusercontent.com, and from the cloned repository for the chosen paper.

Substance scores: scientific value (30), centrality to her current work (25), headroom for one new result (20), scale invariance (15), application and fit (10). Scores are my judgment from the abstracts and, for the chosen paper, the full text.

The paper for this study was fixed in advance. The gate below was still run on every candidate, so a failed gate on the fixed paper would have been visible.

## 1. Reasoning Models Know When They're Right: Probing Hidden States for Self-Verification

- Venue and year: COLM 2025 (arXiv:2504.05419v1, 7 Apr 2025).
- Authors: Anqi Zhang, Yulin Chen, Jane Pan, Chen Zhao, Aurojit Panda, Jinyang Li, He He. He He is last author; the PDF lists all authors at New York University (Yulin Chen and Chen Zhao also at NYU Shanghai).
- Open access: https://arxiv.org/abs/2504.05419v1 (the COLM camera-ready on OpenReview, https://openreview.net/forum?id=O6I0Av7683, could not be fetched by script: bot challenge, HTTP 403).
- Code: https://github.com/AngelaZZZ-611/reasoning_models_probing at commit 309d790fca62796c9149ec4a65fa295847d49954. No LICENSE file. Code may be read and run locally in private/ only and is never copied into public files.
- Released artifacts: model CoTs for 6 reasoning models (53 JSONL files in initial_cot/; the R1-Distill-Llama-8B MATH files are absent) and 24 trained probes on Google Drive (2,745,815-byte archive). Chunk correctness labels and hidden states are not released ("Data (Coming soon)" in the README).
- Data: MATH (Hendrycks et al., MIT license) and MATH-500 (HuggingFaceH4/MATH-500, no license field on the dataset card; it is a 500-problem subset of the MIT-licensed MATH test set). Model: deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B, MIT license, safetensors.
- Gate: authorship pass; access pass; artifact partial (unlicensed code, released CoTs and probes, no labels or hidden states); data pass; compute fit pass at 1.5B parameters (fp16 forward passes on MPS, no generation needed because the CoTs are released; re-labeling needs a local judge model in place of Gemini 2.0 Flash, a paid API); scale pass (the paper's own MATH-500 test set, 495 problems and 4,089 chunks per its Table 4, fits). Not under one hour: labeling about 4,000 test chunks with a local judge plus long-prefix forward passes will likely take longer. That is an estimate, not a measurement.
- Scores: scientific value 26, centrality 23, headroom 16, scale invariance 12, application and fit 10. Total 87.
- Headroom: every reported number is pooled over chunks from all traces. Whether the probe ranks a correct chunk above a wrong chunk from the same trace, as an early-exit verifier would need, is not reported.

## 2. Is It Thinking or Cheating? Detecting Implicit Reward Hacking by Measuring Reasoning Effort

- Venue and year: ICLR 2026, oral (arXiv:2510.01367v4).
- Authors: Xinpeng Wang, Nitish Joshi, Barbara Plank, Rico Angell, He He (co-last author).
- Code: no code link on her publication list or the arXiv abstract page. License: none found.
- Data: depends on models trained with RL to hack rewards; not checked further.
- Gate: authorship pass; access pass; artifact fail (no code found); compute fit doubtful (needs reward-hacking models and repeated truncated generations); scale unclear.
- Scores: 25, 22, 12, 6, 7. Total 72.

## 3. Estimating Tail Risks in Language Model Output Distributions

- Venue and year: ICML 2026, spotlight (arXiv:2604.22167v3).
- Authors: Rico Angell, Raghav Singhal, Zachary Horvitz, Zhou Yu, Rajesh Ranganath, Kathleen McKeown, He He.
- Code: https://github.com/rangell/LMTailRisk. No LICENSE file found.
- Data: not checked.
- Gate: authorship pass; access pass; artifact partial (unlicensed code); compute fit poor (tail probabilities need very many sampled outputs plus a harm classifier); scale doubtful (rare events need large samples to show).
- Scores: 26, 20, 12, 5, 6. Total 69.

## 4. Monitoring Decomposition Attacks in LLMs with Lightweight Sequential Monitors

- Venue and year: ICLR 2026 (arXiv:2506.10949v2).
- Authors: Chen Yueh-Han, Nitish Joshi, Yulin Chen, Maksym Andriushchenko, Rico Angell, He He (co-last author).
- Code: https://github.com/yuehhanchen/monitoring-decomposition-attack. No LICENSE file found.
- Data: https://huggingface.co/datasets/YuehHanChen/DecomposedHarm, CC-BY-4.0, gated (automatic approval, which needs an account login, so it is out of bounds here).
- Gate: authorship pass; access pass; artifact partial; data fail for this laptop (login required); compute fit unclear (the monitors studied are LLMs; whether a local model can stand in was not checked).
- Scores: 22, 18, 12, 8, 6. Total 66.

## 5. Hyperparameter Loss Surfaces Are Simple Near their Optima

- Venue and year: COLM 2025 (arXiv:2510.02721v1).
- Authors: Nicholas Lourie, He He, Kyunghyun Cho.
- Code: https://github.com/nicholaslourie/opda, Apache License 2.0 (LICENSE file read).
- Data: random-search results; not checked.
- Gate: authorship pass; access pass; artifact pass; compute fit pass (pip package, CPU); scale pass for the statistical method.
- Scores: 20, 12, 10, 14, 4. Total 60. Strong on feasibility, weak on fit to a study of verifying model outputs.

## 6. Jailbreak Transferability Emerges from Shared Representations

- Venue and year: ICLR 2026 (arXiv:2506.12913v2).
- Authors: Rico Angell, Jannik Brinkmann, He He.
- Code: no code link on her publication list or the arXiv abstract page.
- Gate: authorship pass; access pass; artifact fail (no code found); compute fit poor (20 open-weight models and 33 attacks); scale poor.
- Scores: 23, 18, 10, 5, 5. Total 61.

## 7. Transformers Struggle to Learn to Search

- Venue and year: ICLR 2025 (arXiv:2412.04703v2).
- Authors: Abulhair Saparov, Srushti Pawar, Shreyas Pimpalgaonkar, Nitish Joshi, Richard Yuanzhe Pang, Vishakh Padmakumar, Seyed Mehran Kazemi, Najoung Kim, He He (co-last author).
- Code: no code link on her publication list or the arXiv abstract page.
- Gate: authorship pass; access pass; artifact fail (no code found); compute fit partial (small transformers on synthetic graphs, but trained from scratch over many sizes).
- Scores: 24, 15, 10, 10, 4. Total 63.

## 8. The Unlearnability Phenomenon in RLVR for Language Models

- Venue and year: ICML 2026 (arXiv:2605.16787v1).
- Authors: Yulin Chen, He He, Chen Zhao.
- Code: https://github.com/yulinchen99/unlearnability-rlvr (linked from the arXiv abstract page). License not checked.
- Gate: authorship pass; access pass; artifact unknown (license unchecked); compute fit fail (RLVR training of language models needs GPUs).
- Scores: 22, 20, 10, 4, 5. Total 61.

## Chosen paper

Chosen: Reasoning Models Know When They're Right: Probing Hidden States for Self-Verification (COLM 2025). It passes the gate at R1-Distill-Qwen-1.5B with the released CoTs and the released MATH probe, and it has the highest substance score of the 8 candidates (87 of 100; next is 72). It is the only candidate whose released artifacts let the paper's own test set be scored on this laptop without generation. Its main weakness for this study is that the chunk labels are not released and were made with a paid API, so a local judge must re-make them and the reproduction can match the paper only within a tolerance.

If the chosen paper had failed the gate, the fallback among these candidates would be candidate 5 (Apache-2.0 code, CPU-only), though it fits a verification study poorly. The study brief names no backup paper.
